import json
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import require_patient, require_verified_doctor
from app.db.session import get_session
from app.models import (
    ConsultationHistory,
    MedicalHistoryItem,
    PatientDocument,
    PatientProfile,
    SoapAddendum,
    SoapReport,
    User,
)
from app.services.clinical_access import require_patient_link
from app.services.groq_client import GroqClient, LLMProviderError
from app.services.qdrant_indexing import search_patient

router = APIRouter(prefix="/patients", tags=["Comprehensive reports"])


class ReportResponse(BaseModel):
    patient: dict
    recorded: dict
    signed_soap: list[dict] = Field(default_factory=list)
    sources: list[dict] = Field(default_factory=list)
    ai_narrative: str | None = None
    ai_summary_status: str = "unavailable"


def _build(patient_id: UUID, request: Request, session: Session) -> dict:
    profile = session.get(PatientProfile, patient_id)
    if not profile:
        raise HTTPException(404, "Patient not found")
    history = session.scalars(
        select(MedicalHistoryItem).where(
            MedicalHistoryItem.patient_id == patient_id, MedicalHistoryItem.archived_at.is_(None)
        )
    ).all()
    documents = session.scalars(
        select(PatientDocument).where(
            PatientDocument.patient_id == patient_id,
            PatientDocument.archived_at.is_(None),
            PatientDocument.processing_status == "processed",
        )
    ).all()
    consultations = session.scalars(
        select(ConsultationHistory)
        .where(ConsultationHistory.patient_id == patient_id)
        .order_by(ConsultationHistory.consulted_at.desc())
    ).all()
    soaps = session.scalars(
        select(SoapReport)
        .where(SoapReport.patient_id == patient_id, SoapReport.status == "signed")
        .order_by(SoapReport.signed_at.desc())
    ).all()
    soap_data = []
    for report in soaps:
        addenda = session.scalars(
            select(SoapAddendum)
            .where(SoapAddendum.report_id == report.id)
            .order_by(SoapAddendum.created_at)
        ).all()
        soap_data.append(
            {
                "id": str(report.id),
                "appointment_id": str(report.appointment_id),
                "subjective": report.subjective,
                "objective": report.objective,
                "assessment": report.assessment,
                "plan": report.plan,
                "signed_at": report.signed_at,
                "addenda": [{"content": a.content, "created_at": a.created_at} for a in addenda],
            }
        )
    recorded = {
        "history": [
            {
                "id": str(x.id),
                "kind": x.kind,
                "name": x.name,
                "details": x.details,
                "severity": x.severity,
                "reaction": x.reaction,
                "medication_status": x.medication_status,
                "dosage": x.dosage,
                "frequency": x.frequency,
            }
            for x in history
        ],
        "documents": [
            {"id": str(x.id), "title": x.title, "category": x.category} for x in documents
        ],
        "consultations": [
            {
                "id": str(x.id),
                "consulted_at": x.consulted_at,
                "reason_for_visit": x.reason_for_visit,
                "summary": x.summary,
            }
            for x in consultations
        ],
    }
    sources = [
        {"source_id": str(x.id), "source_type": "medical_history", "source_reference": x.name}
        for x in history
    ] + [
        {"source_id": str(x.id), "source_type": "document", "source_reference": x.title}
        for x in documents
    ]
    client = getattr(request.app.state, "qdrant_client", None)
    if client:
        settings = request.app.state.settings
        hits = search_patient(
            client,
            settings.qdrant_collection,
            "comprehensive medical report",
            patient_id,
            lambda value: value == str(patient_id),
            lambda payload: True,
            limit=8,
        )
        sources.extend(
            {
                "source_id": hit.source_id,
                "source_type": hit.source_type,
                "source_reference": hit.source_reference or hit.source_id,
            }
            for hit in hits
        )
    narrative = None
    try:
        narrative = (
            "".join(
                GroqClient(request.app.state.settings).stream(
                    [
                        {
                            "role": "system",
                            "content": (
                                "Summarize only recorded facts in plain text. "
                                "Do not diagnose or invent."
                            ),
                        },
                        {"role": "user", "content": json.dumps(recorded, default=str)},
                    ]
                )
            ).strip()
            or None
        )
    except LLMProviderError:
        pass
    return {
        "patient": {"id": str(profile.user_id), "full_name": profile.full_name},
        "recorded": recorded,
        "signed_soap": soap_data,
        "sources": sources,
        "ai_narrative": narrative,
        "ai_summary_status": "available" if narrative else "unavailable",
    }


@router.get("/me/comprehensive-report", response_model=ReportResponse)
def my_report(
    request: Request,
    patient: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    return _build(patient.id, request, session)


@router.get("/{patient_id}/comprehensive-report", response_model=ReportResponse)
def doctor_report(
    patient_id: UUID,
    request: Request,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    require_patient_link(session, doctor, patient_id)
    return _build(patient_id, request, session)


def _pdf(report: dict) -> bytes:
    lines = [
        "CareLink Comprehensive Medical Report",
        "Synthetic demonstration - doctor review required",
        f"Generated: {datetime.now(UTC).isoformat()}",
        f"Patient: {report['patient']['full_name']}",
        "RECORDED FACTS",
    ]
    for key, values in report["recorded"].items():
        lines.append(key.replace("_", " ").title())
        lines.extend(json.dumps(value, default=str)[:110] for value in values)
    lines.append("SIGNED SOAP REPORTS")
    lines.extend(json.dumps(value, default=str)[:110] for value in report["signed_soap"])
    lines.append("SOURCES")
    lines.extend(json.dumps(value, default=str)[:110] for value in report["sources"])
    if report.get("ai_narrative"):
        lines.extend(["AI-GENERATED NARRATIVE - VERIFY BEFORE USE", report["ai_narrative"]])
    lines = [line.replace("(", "\\(").replace(")", "\\)") for line in lines]
    content = (
        "BT /F1 9 Tf 50 760 Td " + " Tj 0 -14 Td ".join(f"({line})" for line in lines) + " Tj ET"
    )
    pdf = (
        "%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        "2 0 obj<< /Type /Pages /Kids [4 0 R] /Count 1 >>endobj\n"
        "3 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
        "4 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources<< /Font<< /F1 3 0 R >> >> /Contents 5 0 R >>endobj\n"
        f"5 0 obj<< /Length {len(content.encode())} >>stream\n{content}\n"
        "endstream endobj\ntrailer<< /Root 1 0 R >>\n%%EOF"
    )
    return pdf.encode()


@router.get("/me/comprehensive-report.pdf")
def my_report_pdf(
    request: Request,
    patient: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    return Response(
        _pdf(_build(patient.id, request, session)),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=carelink-report.pdf"},
    )


@router.get("/{patient_id}/comprehensive-report.pdf")
def doctor_report_pdf(
    patient_id: UUID,
    request: Request,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    require_patient_link(session, doctor, patient_id)
    return Response(
        _pdf(_build(patient_id, request, session)),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=carelink-report.pdf"},
    )
