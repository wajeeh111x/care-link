"""Live patient evidence for chat when indexing is delayed or unavailable."""

import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ConsultationHistory,
    MedicalHistoryItem,
    PatientDocument,
    SoapAddendum,
    SoapReport,
)
from app.services.qdrant_indexing import RetrievedSource


def current_records(
    session: Session, patient_id: UUID, question: str
) -> list[RetrievedSource]:
    records = []
    terms = {word[:5] for word in re.findall(r"\w{4,}", question.lower())}

    def add(row, kind, title, body):
        if not body.strip():
            return
        windows = [body[i : i + 1600] for i in range(0, len(body), 1400)]

        def relevance(text):
            return sum(term in text.lower() for term in terms)

        excerpt = max(windows, key=relevance)
        text = f"{title}: {excerpt}"
        records.append(
            RetrievedSource(text, relevance(text), str(row.id), kind, title[:100])
        )

    h = MedicalHistoryItem
    for row in session.scalars(
        select(h)
        .where(h.patient_id == patient_id, h.archived_at.is_(None))
        .order_by(h.updated_at.desc())
        .limit(50)
    ):
        fields = (
            "reaction",
            "severity",
            "medication_status",
            "dosage",
            "frequency",
            "start_date",
            "end_date",
            "details",
        )
        add(
            row,
            "medical_history",
            f"{row.kind} - {row.name}",
            " ".join(
                f"{key}={getattr(row, key)}"
                for key in ("provenance", *fields)
                if getattr(row, key)
            ),
        )
    s = SoapReport
    reports = session.scalars(
        select(s)
        .where(
            s.patient_id == patient_id, s.status == "signed", s.signed_at.is_not(None)
        )
        .order_by(s.signed_at.desc())
        .limit(12)
    ).all()
    if reports:
        a = SoapAddendum
        for row in session.scalars(
            select(a)
            .where(a.report_id.in_([report.id for report in reports]))
            .order_by(a.created_at.desc())
            .limit(24)
        ):
            add(
                row,
                "soap_addendum",
                f"SOAP addendum {row.created_at.date()}",
                row.content,
            )
    for row in reports:
        add(
            row,
            "soap_report",
            f"Signed SOAP {row.signed_at.date()}",
            f"Subjective: {row.subjective}\nObjective: {row.objective}\n"
            f"Assessment: {row.assessment}\nPlan: {row.plan}",
        )
    d = PatientDocument
    for row in session.scalars(
        select(d)
        .where(
            d.patient_id == patient_id,
            d.archived_at.is_(None),
            d.processing_status == "processed",
        )
        .order_by(d.uploaded_at.desc())
        .limit(12)
    ):
        add(row, "document", row.title, row.extracted_text or "")
    c = ConsultationHistory
    for row in session.scalars(
        select(c)
        .where(c.patient_id == patient_id)
        .order_by(c.consulted_at.desc())
        .limit(12)
    ):
        add(
            row,
            "consultation",
            f"Consultation {row.consulted_at.date()}",
            f"{row.reason_for_visit} {row.summary or ''}",
        )
    return sorted(records, key=lambda item: item.score, reverse=True)
