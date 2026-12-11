from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import ConsultationHistory, IndexingJob, MedicalHistoryItem, PatientDocument
from app.services.qdrant_indexing import index_chunks, remove_source
from app.services.text_embeddings import SourceMetadata, chunk_medical_text


def enqueue_indexing(
    session: Session,
    patient_id: UUID,
    source_id: UUID,
    source_type: str,
    operation: str,
    payload: dict | None = None,
) -> None:
    session.add(
        IndexingJob(
            patient_id=patient_id,
            source_id=source_id,
            source_type=source_type,
            operation=operation,
            payload=payload or {},
        )
    )


def mark_failed(session: Session, job: IndexingJob, error: str) -> None:
    job.status = "failed"
    job.error = error[:1000]
    job.attempts += 1


def retry_failed(session: Session, max_attempts: int = 3) -> int:
    """Make failed jobs eligible for bounded retry without touching source records."""
    jobs = session.query(IndexingJob).filter(
        IndexingJob.status == "failed", IndexingJob.attempts < max_attempts
    ).all()
    for job in jobs:
        job.status = "pending"
        job.error = None
    session.commit()
    return len(jobs)


def process_pending_jobs(
    session: Session,
    processor: Callable[[IndexingJob], None],
    limit: int = 25,
) -> tuple[int, int]:
    """Process jobs with row locks; source writes remain independent transactions.

    The processor performs idempotent Qdrant upsert/removal. A failure marks only the
    job failed and never rolls back or mutates the clinical source record.
    """
    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100")
    jobs = session.query(IndexingJob).filter(IndexingJob.status == "pending").order_by(
        IndexingJob.created_at
    ).with_for_update(skip_locked=True).limit(limit).all()
    processed = failed = 0
    for job in jobs:
        try:
            processor(job)
            job.status = "processed"
            job.processed_at = datetime.now(UTC)
            job.error = None
            processed += 1
        except Exception as exc:  # worker must continue and retain retry state
            mark_failed(session, job, str(exc))
            failed += 1
        session.commit()
    return processed, failed


def process_qdrant_job(session: Session, job: IndexingJob, client, collection: str) -> None:
    """Synchronize one source from PostgreSQL to Qdrant; PostgreSQL remains authoritative."""
    if job.operation == "remove":
        remove_source(client, collection, str(job.patient_id), str(job.source_id))
        return
    source = None
    text = ""
    reference = None
    if job.source_type == "medical_history":
        source = session.get(MedicalHistoryItem, job.source_id)
        if source and source.archived_at is None:
            text = f"{source.kind}: {source.name}. {source.details or {}}"
            reference = source.name
    elif job.source_type == "document":
        source = session.get(PatientDocument, job.source_id)
        if source and source.archived_at is None and source.processing_status == "processed":
            text = source.extracted_text or ""
            reference = source.title
    elif job.source_type == "consultation":
        source = session.get(ConsultationHistory, job.source_id)
        if source:
            text = f"Reason for visit: {source.reason_for_visit}. {source.summary or ''}"
            reference = source.reason_for_visit
    if not text.strip():
        remove_source(client, collection, str(job.patient_id), str(job.source_id))
        return
    chunks = chunk_medical_text(
        text,
        SourceMetadata(str(job.patient_id), str(job.source_id), job.source_type, reference),
    )
    remove_source(client, collection, str(job.patient_id), str(job.source_id))
    index_chunks(client, collection, chunks)
