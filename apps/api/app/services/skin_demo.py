"""Raw research labels only. No clinical mapping or combined probability."""

import logging

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.image_lab import Busy, Offline

MODEL = "dermatology-prediction/7"
LABELS = {"Akne", "Alopecia", "Basal", "Black", "Seborrheic"}


class Score(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    confidence: float = Field(ge=0, le=1)


class Classification(BaseModel):
    omitted_count: int = Field(default=0, ge=0, le=32)
    predictions: dict[str, Score] = Field(min_length=1, max_length=5)


class InvalidPayload(Offline):
    """Only fixed reason codes may leave the adapter."""


def _classification(data) -> Classification:
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    raw = data.get("predictions") if isinstance(data, dict) else None
    if not isinstance(raw, (dict, list)):
        raise InvalidPayload("missing_predictions")
    if not raw:
        raise InvalidPayload("empty_predictions")
    if len(raw) > 32:
        raise InvalidPayload("extra_classes")
    if isinstance(raw, list):
        if not all(isinstance(item, dict) and "class" in item for item in raw):
            raise InvalidPayload("invalid_rows")
        pairs = [(item["class"], item) for item in raw]
    else:
        pairs = list(raw.items())
    allowed = {label.casefold(): label for label in LABELS}
    normalized = {}
    seen = set()
    omitted = 0
    for label, value in pairs:
        if not isinstance(label, str) or not label.strip():
            raise InvalidPayload("invalid_label")
        key = label.strip().casefold()
        if key in seen:
            raise InvalidPayload("duplicate_label")
        seen.add(key)
        canonical = allowed.get(key)
        confidence = value.get("confidence") if isinstance(value, dict) else value
        try:
            score = Score.model_validate({"confidence": confidence})
        except ValidationError:
            raise InvalidPayload("invalid_score") from None
        if canonical is None:
            omitted += 1
        else:
            normalized[canonical] = score
    # Only accept extra rows alongside the entire approved independent score set.
    if omitted and normalized.keys() != LABELS:
        raise InvalidPayload("unknown_label")
    return Classification(predictions=normalized, omitted_count=omitted)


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
            try:
                data = response.json()
            except ValueError:
                raise InvalidPayload("invalid_json") from None
            result = _classification(data)
            logging.getLogger(__name__).info("Skin classifier response validated")
            return result
    except InvalidPayload as exc:
        logging.getLogger(__name__).warning(
            "Skin classifier rejected response: %s", exc
        )
        raise
    except httpx.HTTPStatusError as exc:
        logging.getLogger(__name__).warning(
            "Skin provider HTTP %d", exc.response.status_code
        )
        raise Offline from None
    except (httpx.HTTPError, ValidationError, TypeError, ValueError, KeyError):
        raise Offline from None
