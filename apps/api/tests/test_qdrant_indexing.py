from unittest.mock import Mock, patch

from app.services.qdrant_indexing import (
    deterministic_point_id,
    ensure_collection,
    index_chunks,
    remove_source,
    search_patient,
)
from app.services.text_embeddings import EmbeddedChunk, SourceMetadata, TextChunk


def chunk() -> TextChunk:
    return TextChunk(
        "No chest pain; takes 5 mg daily.", 0, SourceMetadata("p1", "s1", "condition", "history:s1")
    )


def test_deterministic_ids_and_collection_setup():
    client = Mock()
    client.get_collections.return_value.collections = []
    ensure_collection(client, "patient_records")
    assert deterministic_point_id(chunk().metadata, 0) == deterministic_point_id(
        chunk().metadata, 0
    )
    client.create_collection.assert_called_once()
    assert client.create_payload_index.call_count == 3


def test_index_update_and_source_removal_are_idempotent():
    client = Mock()
    embedded = EmbeddedChunk(chunk(), [0.0] * 384, {"indices": [1], "values": [1.0]})
    with patch("app.services.qdrant_indexing.embed_chunks", return_value=[embedded]):
        assert index_chunks(client, "patient_records", [chunk()]) == 1
    remove_source(client, "patient_records", "p1", "s1")
    client.upsert.assert_called_once()
    client.delete.assert_called_once()


def test_hybrid_search_is_patient_scoped_and_revalidates_sources():
    client = Mock()
    hit = Mock(
        id="point-1",
        payload={
            "patient_id": "p1",
            "source_id": "s1",
            "source_type": "condition",
            "source_reference": "history:s1",
            "text": "No chest pain",
        },
    )
    client.query_points.return_value.points = [hit]
    embedded = EmbeddedChunk(chunk(), [0.0] * 384, {"indices": [1], "values": [1.0]})
    with patch("app.services.qdrant_indexing.embed_chunks", return_value=[embedded]):
        result = search_patient(
            client,
            "patient_records",
            "chest pain",
            "p1",
            lambda patient: patient == "p1",
            lambda payload: True,
        )
    assert result[0].source_id == "s1"
    assert client.query_points.call_count == 2
    assert (
        search_patient(client, "patient_records", "x", "p2", lambda _: False, lambda _: True) == []
    )
