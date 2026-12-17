"""Local medical text normalization, chunking and FastEmbed generation."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

DEFAULT_DENSE_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_SPARSE_MODEL = "Qdrant/bm25"
DEFAULT_CHUNK_TOKENS = 300
DEFAULT_OVERLAP_TOKENS = 50


@dataclass(frozen=True)
class SourceMetadata:
    patient_id: str
    source_id: str
    source_type: str
    source_reference: str | None = None


@dataclass(frozen=True)
class TextChunk:
    text: str
    chunk_index: int
    metadata: SourceMetadata


@dataclass(frozen=True)
class EmbeddedChunk:
    chunk: TextChunk
    dense: list[float]
    sparse: Any


def normalize_medical_text(text: str) -> str:
    """Normalize whitespace while preserving clinical symbols, units and negation."""
    text = text.replace("\u00a0", " ").replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_medical_text(
    text: str,
    metadata: SourceMetadata,
    chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> list[TextChunk]:
    if chunk_tokens < 1 or overlap_tokens < 0 or overlap_tokens >= chunk_tokens:
        raise ValueError("overlap_tokens must be non-negative and smaller than chunk_tokens")
    words = normalize_medical_text(text).split()
    if not words:
        return []
    step = chunk_tokens - overlap_tokens
    return [
        TextChunk(" ".join(words[start : start + chunk_tokens]), index, metadata)
        for index, start in enumerate(range(0, len(words), step))
        if words[start : start + chunk_tokens]
    ]


class EmbeddingUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=4)
def _models(cache_dir: str, dense_model: str, sparse_model: str):
    try:
        from fastembed import SparseTextEmbedding, TextEmbedding

        return TextEmbedding(model_name=dense_model, cache_dir=cache_dir), SparseTextEmbedding(
            model_name=sparse_model, cache_dir=cache_dir
        )
    except Exception as exc:
        raise EmbeddingUnavailable("FastEmbed models are unavailable locally") from exc


def embed_chunks(
    chunks: list[TextChunk],
    cache_dir: str | Path | None = None,
    dense_model: str = DEFAULT_DENSE_MODEL,
    sparse_model: str = DEFAULT_SPARSE_MODEL,
) -> list[EmbeddedChunk]:
    if not chunks:
        return []
    if cache_dir is None:
        cache_dir = "/tmp/carelink/models" if os.getenv("VERCEL") == "1" else "storage/models"
    dense, sparse = _models(str(Path(cache_dir)), dense_model, sparse_model)
    dense_vectors = list(dense.embed([chunk.text for chunk in chunks]))
    sparse_vectors = list(sparse.embed([chunk.text for chunk in chunks]))
    return [
        EmbeddedChunk(
            chunk, vector.tolist() if hasattr(vector, "tolist") else list(vector), sparse_vector
        )
        for chunk, vector, sparse_vector in zip(chunks, dense_vectors, sparse_vectors, strict=True)
    ]
