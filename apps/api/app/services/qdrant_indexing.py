"""Idempotent patient-record indexing and authorization-first hybrid retrieval."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from qdrant_client import QdrantClient, models

from app.services.text_embeddings import EmbeddedChunk, SourceMetadata, TextChunk, embed_chunks


@dataclass(frozen=True)
class RetrievedSource:
    text: str
    score: float
    source_id: str
    source_type: str
    source_reference: str | None


def deterministic_point_id(metadata: SourceMetadata, chunk_index: int) -> str:
    value = f"{metadata.patient_id}:{metadata.source_type}:{metadata.source_id}:{chunk_index}"
    return str(uuid5(NAMESPACE_URL, value))


def ensure_collection(client: QdrantClient, collection: str) -> None:
    names = {item.name for item in client.get_collections().collections}
    if collection not in names:
        client.create_collection(
            collection_name=collection,
            vectors_config={
                "dense": models.VectorParams(size=384, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={
                "sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
            },
        )
    for field in ("patient_id", "source_id", "source_type"):
        try:
            client.create_payload_index(collection, field, models.PayloadSchemaType.KEYWORD)
        except Exception:
            # Existing indexes are idempotent; provider-specific duplicate errors are safe.
            pass


def _point(item: EmbeddedChunk) -> models.PointStruct:
    sparse = item.sparse
    if not isinstance(sparse, models.SparseVector):
        indices = (
            sparse.get("indices", [])
            if isinstance(sparse, dict)
            else getattr(sparse, "indices", [])
        )
        values = (
            sparse.get("values", []) if isinstance(sparse, dict) else getattr(sparse, "values", [])
        )
        sparse = models.SparseVector(indices=list(indices), values=list(values))
    return models.PointStruct(
        id=deterministic_point_id(item.chunk.metadata, item.chunk.chunk_index),
        vector={
            "dense": item.dense,
            "sparse": sparse,
        },
        payload={
            "text": item.chunk.text,
            "patient_id": item.chunk.metadata.patient_id,
            "source_id": item.chunk.metadata.source_id,
            "source_type": item.chunk.metadata.source_type,
            "source_reference": item.chunk.metadata.source_reference,
            "chunk_index": item.chunk.chunk_index,
        },
    )


def index_chunks(client: QdrantClient, collection: str, chunks: Iterable[TextChunk]) -> int:
    embedded = embed_chunks(list(chunks))
    if not embedded:
        return 0
    client.upsert(collection_name=collection, points=[_point(item) for item in embedded], wait=True)
    return len(embedded)


def remove_source(client: QdrantClient, collection: str, patient_id: str, source_id: str) -> None:
    client.delete(
        collection_name=collection,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="patient_id", match=models.MatchValue(value=patient_id)
                    ),
                    models.FieldCondition(
                        key="source_id", match=models.MatchValue(value=source_id)
                    ),
                ]
            )
        ),
        wait=True,
    )


def search_patient(
    client: QdrantClient,
    collection: str,
    query: str,
    patient_id: str | UUID,
    authorize: Callable[[str], bool],
    postgres_source_is_current: Callable[[dict[str, Any]], bool],
    limit: int = 8,
) -> list[RetrievedSource]:
    patient = str(patient_id)
    if not query.strip() or limit < 1 or limit > 50 or not authorize(patient):
        return []
    query_chunk = TextChunk(query.strip(), 0, SourceMetadata(patient, "query", "query"))
    embedded = embed_chunks([query_chunk])[0]
    sparse_query = embedded.sparse
    if not isinstance(sparse_query, models.SparseVector):
        indices = (
            sparse_query.get("indices", [])
            if isinstance(sparse_query, dict)
            else getattr(sparse_query, "indices", [])
        )
        values = (
            sparse_query.get("values", [])
            if isinstance(sparse_query, dict)
            else getattr(sparse_query, "values", [])
        )
        sparse_query = models.SparseVector(indices=list(indices), values=list(values))
    patient_filter = models.Filter(
        must=[models.FieldCondition(key="patient_id", match=models.MatchValue(value=patient))]
    )
    dense_hits = client.query_points(
        collection,
        query=embedded.dense,
        using="dense",
        query_filter=patient_filter,
        limit=limit,
        with_payload=True,
    ).points
    sparse_hits = client.query_points(
        collection,
        query=sparse_query,
        using="sparse",
        query_filter=patient_filter,
        limit=limit,
        with_payload=True,
    ).points
    ranked: dict[str, tuple[Any, float]] = {}
    for rank, hit in enumerate([*dense_hits, *sparse_hits]):
        ranked[str(hit.id)] = (hit, ranked.get(str(hit.id), (hit, 0))[1] + 1 / (60 + rank + 1))
    results: list[RetrievedSource] = []
    for hit, score in sorted(ranked.values(), key=lambda pair: pair[1], reverse=True):
        payload = hit.payload or {}
        if payload.get("patient_id") != patient or not postgres_source_is_current(payload):
            continue
        results.append(
            RetrievedSource(
                str(payload.get("text", "")),
                score,
                str(payload.get("source_id", "")),
                str(payload.get("source_type", "")),
                payload.get("source_reference"),
            )
        )
    return results[:limit]
