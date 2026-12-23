import logging
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_verified_doctor
from app.db.session import get_session
from app.models import User
from app.services import (
    brain_demo,
    chest_demo,
    fracture_demo,
    image_lab,
    retina_demo,
    skin_demo,
    specialists,
)
from app.services.medical_models import Unavailable, adapter_for, resolve, routes
from app.services.specialties import specialty_for

router = APIRouter(prefix="/medical-models", tags=["Medical models"])
Doctor = Annotated[User, Depends(require_verified_doctor)]
Database = Annotated[Session, Depends(get_session)]


class Capability(BaseModel):
    name: str
    modality: str
    task: str
    available: bool
    retina_enabled: bool = False
    brain_enabled: bool = False
    chest_enabled: bool = False
    skin_enabled: bool = False
    detector_enabled: bool = False
    research_model: str | None = None
    research_configured: bool = False


def specialty(doctor: User):
    profile = doctor.doctor_profile
    if not profile or not profile.specialization:
        raise HTTPException(403, "Doctor specialty required")
    return specialty_for(profile.specialization).slug


@router.get("", response_model=list[Capability])
def capabilities(doctor: Doctor, session: Database, request: Request):
    try:
        return [
            Capability(
                retina_enabled=retina_demo.enabled(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                brain_enabled=brain_demo.enabled(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                chest_enabled=chest_demo.enabled(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                skin_enabled=skin_demo.enabled(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                detector_enabled=fracture_demo.enabled(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                research_model=spec[1]
                if (spec := specialists.MODELS.get(r["modality"]))
                else None,
                research_configured=specialists.configured(
                    request.app.state.settings, specialty(doctor), r["modality"]
                ),
                name=r["name"],
                modality=r["modality"],
                task=r["task"],
                available=adapter_for(r) is not None,
            )
            for r in routes(session, specialty(doctor))
        ]
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Model registry unavailable") from exc


@router.get("/availability", response_model=dict[str, bool])
def availability(
    doctor: Doctor,
    session: Database,
    modality: Annotated[str, Query(min_length=1, max_length=80)],
    task: Annotated[str, Query(min_length=1, max_length=80)],
):
    try:
        resolve(session, specialty(doctor), modality, task)
    except ValueError as exc:
        raise HTTPException(422, "Unsupported task or input") from exc
    except (SQLAlchemyError, Unavailable) as exc:
        raise HTTPException(503, "No verified provider available") from exc
    return {"available": True}


@router.post("/appearance", response_model=image_lab.Appearance)
def appearance(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-only"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    key = settings.groq_api_key.get_secret_value()
    if not settings.vision_free_plan_confirmed or not key:
        raise HTTPException(503, "Cloud preview is disabled")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic appearance request actor=%s", actor)
    try:
        return image_lab.analyze(encoded, key)
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/specialist", response_model=specialists.Result)
def specialist(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-research"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if not specialists.configured(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic specialist request actor=%s", actor)
    try:
        return specialists.classify(settings, field, modality, encoded)
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/fracture-demo", response_model=fracture_demo.Detection)
def fracture_detection(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-roboflow"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if not fracture_demo.enabled(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic fracture demo request actor=%s", actor)
    try:
        return fracture_demo.detect(
            encoded, settings.roboflow_api_key.get_secret_value()
        )
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/retina-demo", response_model=retina_demo.Classification)
def retina_classification(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-roboflow-retina"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if field != "ophthalmology" or modality != "fundus_photo":
        raise HTTPException(403, "Ophthalmology study required")
    if not retina_demo.enabled(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    try:
        return retina_demo.classify(encoded, settings.roboflow_api_key.get_secret_value())
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except retina_demo.InvalidResponse as exc:
        raise HTTPException(502, f"Retina response rejected: {exc}") from None
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/brain-demo", response_model=brain_demo.Classification)
def brain_classification(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-roboflow-brain"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if field != "neurology" or modality != "brain_mri_with_prompt":
        raise HTTPException(403, "Neurology study required")
    if not brain_demo.enabled(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic brain demo request actor=%s", actor)
    try:
        return brain_demo.classify(encoded, settings.roboflow_api_key.get_secret_value())
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except brain_demo.InvalidResponse as exc:
        raise HTTPException(502, f"Brain response rejected: {exc}") from None
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/chest-demo", response_model=chest_demo.Classification)
def chest_classification(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-roboflow-chest"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if field != "pulmonology" or modality != "chest_xray":
        raise HTTPException(403, "Pulmonology study required")
    if not chest_demo.enabled(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic chest demo request actor=%s", actor)
    try:
        return chest_demo.classify(encoded, settings.roboflow_api_key.get_secret_value())
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except chest_demo.InvalidResponse as exc:
        raise HTTPException(502, f"Chest response rejected: {exc}") from None
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc


@router.post("/skin-demo", response_model=skin_demo.Classification)
def skin_classification(
    request: Request,
    response: Response,
    doctor: Doctor,
    session: Database,
    image: UploadFile,
    modality: Annotated[str, Form(max_length=80)],
    consent: Annotated[Literal["synthetic-roboflow-skin"], Form()],
):
    response.headers["Cache-Control"] = "no-store"
    settings = request.app.state.settings
    field = specialty(doctor)
    if field != "dermatology" or modality != "skin_photo":
        raise HTTPException(403, "Dermatology study required")
    if not skin_demo.enabled(settings, field, modality):
        raise HTTPException(503, "Research model unavailable")
    try:
        if modality not in image_lab.MODALITIES or not any(
            row["modality"] == modality for row in routes(session, specialty(doctor))
        ):
            raise HTTPException(403, "Study unavailable for this specialty")
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Study registry unavailable") from exc
    actor = str(doctor.id)
    session.close()
    try:
        encoded = image_lab.clean_image(
            image.file.read(2000001), image.content_type or ""
        )
    except ValueError as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    if not image_lab.reserve(actor):
        raise HTTPException(429, "Try again later")
    logging.getLogger(__name__).info("Synthetic skin demo request actor=%s", actor)
    try:
        return skin_demo.classify(encoded, settings.roboflow_api_key.get_secret_value())
    except image_lab.Busy as exc:
        raise HTTPException(429, "Free plan limit reached") from exc
    except skin_demo.InvalidPayload as exc:
        raise HTTPException(502, f"Skin response rejected: {exc}") from None
    except image_lab.Offline as exc:
        raise HTTPException(502, "Vision provider unavailable") from exc
