"""Hosted detector for synthetic orthopedics exercises only."""

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.image_lab import Busy, Offline

MODEL = "bone-fracture-tn84w/1"


class Size(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    width: int = Field(gt=0, le=1024)
    height: int = Field(gt=0, le=1024)


class Box(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    x: float = Field(ge=0)
    y: float = Field(ge=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    confidence: float = Field(ge=0, le=1)
    label: str = Field(validation_alias="class", min_length=1, max_length=100)


class Detection(BaseModel):
    image: Size
    predictions: list[Box] = Field(max_length=100)


def enabled(settings, field, modality):
    return (
        field == "orthopedics"
        and modality == "bone_xray"
        and settings.roboflow_free_plan_confirmed
        and bool(settings.roboflow_api_key.get_secret_value().strip())
    )


def detect(encoded, key, *, transport=None):
    try:
        with httpx.Client(
            timeout=httpx.Timeout(18, connect=4),
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            response = client.post(
                "https://serverless.roboflow.com/" + MODEL,
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                content=encoded,
            )
            if response.status_code == 429:
                raise Busy
            response.raise_for_status()
            result = Detection.model_validate_json(response.content)
            for box in result.predictions:
                if (
                    max(box.x, box.width) > result.image.width
                    or max(box.y, box.height) > result.image.height
                ):
                    raise Offline
            return result
    except (httpx.HTTPError, ValidationError):
        raise Offline from None
