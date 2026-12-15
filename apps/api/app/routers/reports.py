import io
import json
import os
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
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
    buffer = io.BytesIO()
    font = "Helvetica"
    for path in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("CareLinkUnicode", path))
                font = "CareLinkUnicode"
                break
            except (OSError, ValueError):
                pass
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName=font,
            textColor=colors.HexColor("#12345b"),
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading2"],
            fontName=font,
            textColor=colors.HexColor("#1769aa"),
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    body = ParagraphStyle(
        name="BodyCare", parent=styles["BodyText"], fontName=font, leading=14, spaceAfter=4
    )

    def safe(value):
        return (
            str(value if value not in (None, "") else "Not documented")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    def value_text(value):
        if isinstance(value, dict):
            hidden = {"id", "patient_id", "doctor_id", "appointment_id", "source_id"}
            return (
                " · ".join(
                    f"{k.replace('_', ' ').title()}: {value_text(v)}"
                    for k, v in value.items()
                    if k not in hidden and v not in (None, "")
                )
                or "Not documented"
            )
        if isinstance(value, list):
            return "; ".join(value_text(v) for v in value) or "Not documented"
        return safe(value)

    story = [
        Paragraph("CareLink Comprehensive Medical Report", styles["ReportTitle"]),
        Paragraph("Synthetic demonstration · Doctor review required", body),
        Paragraph(f"Generated: {datetime.now(UTC).isoformat()}", body),
        Paragraph(f"Patient: {safe(report['patient']['full_name'])}", body),
    ]
    for key, values in report["recorded"].items():
        story.append(Paragraph(key.replace("_", " ").title(), styles["Section"]))
        rows = [[Paragraph(value_text(v), body)] for v in values] or [
            [Paragraph("No documented information.", body)]
        ]
        table = Table(rows, colWidths=[170 * mm])
        table.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#d7e2ef")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e7eef5")),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7faff")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(table)
    story.append(Paragraph("Signed SOAP Reports", styles["Section"]))
    for soap in report["signed_soap"]:
        for key in ("subjective", "objective", "assessment", "plan"):
            story.append(Paragraph(f"{key.title()}: {value_text(soap.get(key))}", body))
        for addendum in soap.get("addenda", []):
            addendum_text = value_text(addendum.get("content"))
            addendum_date = value_text(addendum.get("created_at"))
            story.append(
                Paragraph(
                    f"Addendum ({addendum_date}): {addendum_text}",
                    body,
                )
            )
    story.append(Paragraph("Sources", styles["Section"]))
    for source in report["sources"]:
        source_type = safe(source.get("source_type", "Source").title())
        source_reference = safe(source.get("source_reference") or "Authorized record")
        story.append(
            Paragraph(
                f"{source_type}: {source_reference}",
                body,
            )
        )
    if report.get("ai_narrative"):
        story.extend(
            [
                Paragraph("AI-generated summary · Verify before use", styles["Section"]),
                Paragraph(safe(report["ai_narrative"]).replace("\n", "<br/>"), body),
            ]
        )

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.HexColor("#63758b"))
        canvas.drawString(20 * mm, 12 * mm, "CareLink · Synthetic data demonstration")
        canvas.drawRightString(190 * mm, 12 * mm, f"Page {doc.page}")
        canvas.restoreState()

    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title="CareLink Comprehensive Medical Report",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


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
