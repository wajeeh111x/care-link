import pytest

from app.services.text_embeddings import (
    EmbeddingUnavailable,
    SourceMetadata,
    chunk_medical_text,
    embed_chunks,
    normalize_medical_text,
)


def test_normalization_preserves_negation_dosage_units_and_dates():
    value = normalize_medical_text("No fever.  Take  5 mg\r\n daily on 2026-12-11.")
    assert value == "No fever. Take 5 mg\n daily on 2026-12-11."


def test_chunking_preserves_metadata_and_overlap():
    metadata = SourceMetadata("patient-1", "record-1", "condition", "history:record-1")
    chunks = chunk_medical_text(
        " ".join(f"term{i}" for i in range(7)), metadata, chunk_tokens=5, overlap_tokens=2
    )
    assert [chunk.chunk_index for chunk in chunks] == [0, 1, 2]
    assert chunks[0].metadata == metadata
    assert chunks[0].text.split()[-2:] == chunks[1].text.split()[:2]


def test_empty_text_and_invalid_overlap():
    metadata = SourceMetadata("p", "s", "pdf")
    assert chunk_medical_text(" \n", metadata) == []
    with pytest.raises(ValueError):
        chunk_medical_text("text", metadata, chunk_tokens=3, overlap_tokens=3)


def test_embedding_generation_reports_missing_local_dependency_or_models():
    metadata = SourceMetadata("p", "s", "consultation")
    chunks = chunk_medical_text("No chest pain. Synthetic patient takes 5 mg daily.", metadata)
    try:
        vectors = embed_chunks(chunks, cache_dir=".test-model-cache")
    except EmbeddingUnavailable:
        pytest.skip("FastEmbed package/models unavailable in this offline environment")
    assert len(vectors) == 1
    assert len(vectors[0].dense) == 384
    assert vectors[0].chunk.metadata.patient_id == "p"
