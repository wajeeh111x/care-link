from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from app.services.indexing_jobs import process_qdrant_job


def test_worker_removes_archived_source():
    job = SimpleNamespace(
        patient_id=uuid4(), source_id=uuid4(), source_type="medical_history", operation="upsert"
    )
    source = SimpleNamespace(archived_at=object(), name="Latex", kind="allergy", details={})
    session = Mock()
    session.get.return_value = source
    client = Mock()
    with patch("app.services.indexing_jobs.remove_source") as remove:
        process_qdrant_job(session, job, client, "patient_records")
    remove.assert_called_once()


def test_worker_indexes_active_history():
    job = SimpleNamespace(
        patient_id=uuid4(), source_id=uuid4(), source_type="medical_history", operation="upsert"
    )
    source = SimpleNamespace(archived_at=None, name="Latex", kind="allergy", details={})
    session = Mock()
    session.get.return_value = source
    client = Mock()
    with (
        patch("app.services.indexing_jobs.remove_source"),
        patch("app.services.indexing_jobs.index_chunks") as index,
    ):
        process_qdrant_job(session, job, client, "patient_records")
    assert index.call_count == 1
    assert index.call_args.args[1] == "patient_records"
