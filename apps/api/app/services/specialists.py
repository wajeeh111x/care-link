"""Synthetic research only. Each remote model must match its configured revision."""

import hashlib
import hmac
import json
import re
import time

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.services.image_lab import Busy, Offline

MODELS = {
    "bone_xray": (
        "orthopedics",
        "prithivMLmods/Bone-Fracture-Detection",
        "fracture_revision",
        2,
    ),
    "skin_photo": (
        "dermatology",
        "Anwarkh1/Skin_Cancer-Image_Classification",
        "lesion_revision",
        7,
    ),
}


class Result(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    model: str
    revision: str
    scores: dict[str, float] = Field(min_length=2, max_length=7)


def configured(settings, specialty, modality):
    spec = MODELS.get(modality)
    return bool(
        spec
        and spec[0] == specialty
        and re.fullmatch(
            r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", settings.specialist_free_space
        )
        and len(settings.specialist_secret.get_secret_value()) >= 32
        and re.fullmatch("[0-9a-f]{40}", getattr(settings, spec[2]))
    )


def validate(data, model, revision, count):
    result = Result.model_validate(data)
    if (
        result.model != model
        or result.revision != revision
        or len(result.scores) != count
        or abs(sum(result.scores.values()) - 1) > 0.001
        or any(
            not 0 <= v <= 1
            or not re.fullmatch(r"[\w .(),/+:-]{1,100}", k)
            or re.fullmatch(r"(?i)(label[_ ]?)?\d+", k)
            for k, v in result.scores.items()
        )
    ):
        raise Offline
    return result


def classify(settings, specialty, modality, encoded, *, transport=None):
    if not configured(settings, specialty, modality):
        raise Offline
    _, model, attr, count = MODELS[modality]
    revision = getattr(settings, attr)
    payload = json.dumps(
        [int(time.time()), modality, revision, encoded], separators=(",", ":")
    )
    secret = settings.specialist_secret.get_secret_value().encode()
    signature = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
    url = f"https://{settings.specialist_free_space}.hf.space/gradio_api/call/classify"
    deadline = time.monotonic() + 36
    try:
        with httpx.Client(transport=transport, trust_env=False, timeout=18) as client:
            response = client.post(url, json={"data": [payload, signature]})
            if response.status_code == 429:
                raise Busy
            response.raise_for_status()
            event = response.json()["event_id"]
            if not re.fullmatch("[a-zA-Z0-9_-]{1,80}", event):
                raise Offline
            with client.stream("GET", url + "/" + event) as stream:
                if stream.status_code == 429:
                    raise Busy
                stream.raise_for_status()
                kind = ""
                for line in stream.iter_lines():
                    if time.monotonic() > deadline or len(line) > 8192:
                        raise Offline
                    if line.startswith("event:"):
                        kind = line[6:].strip()
                        if kind == "error":
                            raise Offline
                    if kind == "complete" and line.startswith("data:"):
                        data = json.loads(line[5:])
                        return validate(data[0], model, revision, count)
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise Offline from exc
    raise Offline
