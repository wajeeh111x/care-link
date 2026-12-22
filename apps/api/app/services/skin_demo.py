"""Raw research labels only. No clinical mapping or combined probability."""

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.image_lab import Busy, Offline

MODEL = "dermatology-prediction/7"
LABELS = {"Akne", "Alopecia", "Basal", "Black", "Seborrheic"}


class Score(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    confidence: float = Field(ge=0, le=1)


class Classification(BaseModel):
    predictions: dict[str, Score] = Field(min_length=1, max_length=5)


def enabled(settings, field, modality):
    return (
        field == "dermatology"
        and modality == "skin_photo"
        and getattr(settings, "roboflow_skin_enabled", False)
        and settings.roboflow_free_plan_confirmed
        and bool(settings.roboflow_api_key.get_secret_value().strip())
    )


def classify(encoded, key, *, transport=None):
    try:
        with httpx.Client(
            timeout=httpx.Timeout(18, connect=4),
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            response = client.post(
                "https://classify.roboflow.com/" + MODEL,
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                content=encoded,
            )
            if response.status_code == 429:
                raise Busy
            response.raise_for_status()
            result = Classification.model_validate_json(response.content)
            if not result.predictions.keys() <= LABELS:
                raise Offline
            return result
    except (httpx.HTTPError, ValidationError):
        raise Offline from None
