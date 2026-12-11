from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import require_patient, require_verified_doctor
from app.db.session import get_session
from app.models import (
    Appointment,
    ConsultationHistory,
    MedicalHistoryItem,
    PatientDocument,
    SoapAddendum,
    SoapReport,
    User,
)
from app.services.groq_client import GroqClient, LLMProviderError

router = APIRouter(prefix="/appointments", tags=["SOAP reports"])


class SoapData(BaseModel):
    subjective: str = ""
    objective: str = ""
    assessment: str = ""
    plan: str = ""
    source_references: list[dict] = Field(default_factory=list)


class Addendum(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


@router.get("/patient/signed-soap")
def patient_signed_reports(
    patient: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    reports = session.scalars(
        select(SoapReport).where(
            SoapReport.patient_id == patient.id, SoapReport.status == "signed"
        ).order_by(SoapReport.signed_at.desc())
    ).all()
    return [
        {
            "report": report,
            "addenda": session.scalars(
                select(SoapAddendum)
                .where(SoapAddendum.report_id == report.id)
                .order_by(SoapAddendum.created_at)
            ).all(),
        }
        for report in reports
    ]


def _appointment(session, appointment_id, doctor):
    item = session.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id, Appointment.doctor_id == doctor.id
        )
    )
    if not item:
        raise HTTPException(404, "Appointment not found")
    if str(getattr(item.status, "value", item.status)) != "completed":
        raise HTTPException(409, "SOAP requires completed appointment")
    return item


@router.post("/{appointment_id}/soap", status_code=201)
def create(
    appointment_id: UUID,
    data: SoapData,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    a = _appointment(session, appointment_id, doctor)
    if session.scalar(select(SoapReport).where(SoapReport.appointment_id == a.id)):
        raise HTTPException(409, "SOAP report already exists")
    r = SoapReport(
        appointment_id=a.id, patient_id=a.patient_id, doctor_id=doctor.id, **data.model_dump()
    )
    session.add(r)
    session.commit()
    session.refresh(r)
    return r


@router.post("/{appointment_id}/soap/generate-draft", status_code=201)
def generate_draft(
    appointment_id: UUID,
    request: Request,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    appointment = _appointment(session, appointment_id, doctor)
    existing = session.scalar(select(SoapReport).where(SoapReport.appointment_id == appointment.id))
    if existing:
        raise HTTPException(409, "SOAP report already exists; edit the existing draft")
    history = session.scalars(
        select(MedicalHistoryItem).where(
            MedicalHistoryItem.patient_id == appointment.patient_id,
            MedicalHistoryItem.archived_at.is_(None),
        )
    ).all()
    consultation = session.scalar(
        select(ConsultationHistory).where(ConsultationHistory.appointment_id == appointment.id)
    )
    documents = session.scalars(
        select(PatientDocument).where(
            PatientDocument.patient_id == appointment.patient_id,
            PatientDocument.archived_at.is_(None),
            PatientDocument.processing_status == "processed",
        )
    ).all()
    refs = [
        {"source_id": str(item.id), "source_type": "medical_history", "source_reference": item.name}
        for item in history
    ]
    refs.extend(
        {"source_id": str(item.id), "source_type": "document", "source_reference": item.title}
        for item in documents
    )
    if consultation:
        refs.append(
            {
                "source_id": str(consultation.id),
                "source_type": "consultation",
                "source_reference": consultation.reason_for_visit,
            }
        )
    subjective = consultation.reason_for_visit if consultation else "Not documented"
    objective = "Not documented"
    assessment = consultation.summary if consultation and consultation.summary else "Not documented"
    plan = "Not documented"
    narrative = None
    try:
        prompt = (
            "Draft SOAP narrative only from these records. Do not invent diagnoses, "
            "measurements, prescriptions, or plans. Mark absent data not documented.\n"
            + str(
                {
                    "history": [item.name for item in history],
                    "consultation": consultation.summary if consultation else None,
                    "documents": [item.title for item in documents],
                }
            )
        )
        narrative = (
            "".join(
                GroqClient(request.app.state.settings).stream(
                    [
                        {
                            "role": "system",
                            "content": "Grounded SOAP drafting assistant; plain text only.",
                        },
                        {"role": "user", "content": prompt},
                    ]
                )
            ).strip()
            or None
        )
    except LLMProviderError:
        narrative = None
    report = SoapReport(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_id=doctor.id,
        subjective=subjective,
        objective=objective,
        assessment=assessment,
        plan=plan,
        ai_generated=narrative is not None,
        source_references=refs,
    )
    session.add(report)
    session.commit()
    session.refresh(report)
    return {
        "report": report,
        "ai_narrative": narrative,
        "ai_summary_status": "available" if narrative else "unavailable",
    }


@router.get("/{appointment_id}/soap")
def get(
    appointment_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    r = session.scalar(
        select(SoapReport).where(
            SoapReport.appointment_id == appointment_id,
            SoapReport.patient_id == user.id,
            SoapReport.status == "signed",
        )
    )
    if not r:
        raise HTTPException(404, "Signed SOAP report not found")
    addenda = session.scalars(
        select(SoapAddendum).where(SoapAddendum.report_id == r.id).order_by(SoapAddendum.created_at)
    ).all()
    return {"report": r, "addenda": addenda}


@router.get("/{appointment_id}/soap/doctor")
def doctor_get(
    appointment_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    a = _appointment(session, appointment_id, doctor)
    report = session.scalar(
        select(SoapReport).where(
            SoapReport.appointment_id == a.id, SoapReport.doctor_id == doctor.id
        )
    )
    if not report:
        raise HTTPException(404, "SOAP report not found")
    addenda = session.scalars(
        select(SoapAddendum)
        .where(SoapAddendum.report_id == report.id)
        .order_by(SoapAddendum.created_at)
    ).all()
    return {"report": report, "addenda": addenda}


@router.patch("/{appointment_id}/soap")
def edit(
    appointment_id: UUID,
    data: SoapData,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    a = _appointment(session, appointment_id, doctor)
    r = session.scalar(
        select(SoapReport).where(
            SoapReport.appointment_id == a.id, SoapReport.doctor_id == doctor.id
        )
    )
    if not r:
        raise HTTPException(404, "SOAP report not found")
    if r.status != "draft":
        raise HTTPException(409, "Signed SOAP reports are immutable")
    for k, v in data.model_dump().items():
        setattr(r, k, v)
    session.commit()
    session.refresh(r)
    return r


@router.post("/{appointment_id}/soap/sign")
def sign(
    appointment_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    a = _appointment(session, appointment_id, doctor)
    r = session.scalar(
        select(SoapReport).where(
            SoapReport.appointment_id == a.id, SoapReport.doctor_id == doctor.id
        )
    )
    if not r:
        raise HTTPException(404, "SOAP report not found")
    if r.status != "draft":
        raise HTTPException(409, "SOAP report already signed")
    r.status = "signed"
    r.signed_at = datetime.now(UTC)
    session.commit()
    return r


@router.post("/{appointment_id}/soap/addenda", status_code=201)
def addendum(
    appointment_id: UUID,
    data: Addendum,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    a = _appointment(session, appointment_id, doctor)
    r = session.scalar(
        select(SoapReport).where(
            SoapReport.appointment_id == a.id,
            SoapReport.doctor_id == doctor.id,
            SoapReport.status == "signed",
        )
    )
    if not r:
        raise HTTPException(404, "Signed SOAP report not found")
    item = SoapAddendum(report_id=r.id, author_id=doctor.id, content=data.content)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
