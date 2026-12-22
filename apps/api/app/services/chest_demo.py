"""Synthetic chest X-ray research only. Preserve publisher labels verbatim."""

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.image_lab import Busy, Offline

MODEL = "pneumonia-3pr8g/3"
LABELS = frozenset(
    ("NORMAL", "PNEUMONIA_BACTERIA", "PNEUMONIA_BACTERIAL", "PNEUMONIA_VIRAL")
)


class Score(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    confidence: float = Field(ge=0, le=1)


class Classification(BaseModel):
    predictions: dict[str, Score] = Field(min_length=1, max_length=4)


def enabled(settings, field, modality):
    return (
        field == "pulmonology"
        and modality == "chest_xray"
        and getattr(settings, "roboflow_chest_enabled", False)
        and settings.roboflow_free_plan_confirmed
        and bool(settings.roboflow_api_key.get_secret_value().strip())
    )


class InvalidResponse(Offline):
    """Expose only fixed validation reasons."""


def parse(data):
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    raw = data.get("predictions") if isinstance(data, dict) else None
    if not isinstance(raw, (dict, list)):
        raise InvalidResponse("missing_predictions")
    if not raw:
        raise InvalidResponse("empty_predictions")
    if len(raw) > len(LABELS):
        raise InvalidResponse("extra_classes")
    if isinstance(raw, list):
        if not all(isinstance(row, dict) for row in raw):
            raise InvalidResponse("invalid_rows")
        pairs = [(row.get("class"), row) for row in raw]
    else:
        pairs = raw.items()
    scores = {}
    for label, value in pairs:
        if not isinstance(label, str) or not label.isascii():
            raise InvalidResponse("invalid_label")
        label = label.strip().upper()
        if label not in LABELS:
            raise InvalidResponse("unknown_label")
        if label in scores:
            raise InvalidResponse("duplicate_label")
        confidence = value.get("confidence") if isinstance(value, dict) else value
        try:
            scores[label] = Score(confidence=confidence)
        except ValidationError:
            raise InvalidResponse("invalid_score") from None
    return Classification(predictions=scores)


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
            return parse(response.json())
    except ValueError:
        raise InvalidResponse("invalid_payload") from None
    except httpx.HTTPError:
        raise Offline from None
