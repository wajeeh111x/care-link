"""Only reviewed, version-pinned adapters may perform synthetic cloud inference."""

from dataclasses import dataclass
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session


class Unavailable(Exception):
    pass


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str = Field(min_length=1, max_length=100)
    score: float = Field(ge=0, le=1, allow_inf_nan=False)


class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str
    findings: list[Finding] = Field(min_length=1, max_length=50)
    review_required: Literal[True] = True


@dataclass(frozen=True)
class Adapter:
    provider: str
    endpoint: str
    version: str
    modality: str
    labels: frozenset[str]

    def classify_fixture(self, png: bytes, *, transport=None) -> Classification:
        """Reference multipart contract for approved synthetic PNG fixtures only."""
        if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png) > 2_000_000:
            raise ValueError("Invalid fixture")
        try:
            with httpx.Client(
                transport=transport,
                timeout=httpx.Timeout(12, connect=3),
                follow_redirects=False,
                trust_env=False,
            ) as client:
                response = client.post(
                    self.endpoint, files={"file": ("sample.png", png, "image/png")}
                )
                response.raise_for_status()
                result = Classification.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as exc:
            raise Unavailable("Inference unavailable") from exc
        if result.version != self.version or any(
            x.label not in self.labels for x in result.findings
        ):
            raise Unavailable("Unexpected model response")
        return result


# Populate only after license, zero-cost quota, model identity and API checks.
APPROVED: dict[str, Adapter] = {}


def adapter_for(row):
    pin = APPROVED.get(row["slug"])
    if (
        pin
        and row["status"] == "verified_free"
        and pin.endpoint.startswith("https://")
        and row["task"] == "classification"
        and pin.modality == row["modality"]
        and (pin.provider, pin.endpoint, pin.version)
        == (row["provider"], row["endpoint"], row["version"])
    ):
        return pin
    return None


def routes(session: Session, specialty: str):
    return (
        session.execute(
            text("SELECT * FROM medical_models WHERE specialty=:specialty ORDER BY slug"),
            {"specialty": specialty.strip().casefold()},
        )
        .mappings()
        .all()
    )


def resolve(session: Session, specialty: str, modality: str, task: str):
    for row in routes(session, specialty):
        if (row["modality"], row["task"]) == (modality, task):
            adapter = adapter_for(row)
            if adapter:
                return adapter
            raise Unavailable("No verified free provider")
    raise ValueError("Unsupported task or input")
