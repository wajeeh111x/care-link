from unittest.mock import Mock

import pytest

from app.services.qdrant_indexing import RetrievedSource
from app.services.rag import grounded_stream


def test_live_evidence_without_vector_index():
    llm = Mock()
    row = RetrievedSource("Synthetic note", 1, "1", "soap_report", "Signed SOAP")
    _, sources = grounded_stream(
        None, "test", llm, "summary", "p", lambda p: p == "p", bool, records=[row]
    )
    assert sources == [row]
    assert "[1] soap_report: Synthetic note" in llm.stream.call_args.args[0][-1]["content"]


def test_empty_and_denied_records_never_call_provider():
    llm = Mock()
    stream, sources = grounded_stream(
        None, "test", llm, "summary", "p", bool, bool, records=[]
    )
    assert not sources
    assert "Insufficient" in next(stream)
    with pytest.raises(PermissionError):
        grounded_stream(None, "test", llm, "summary", "p", lambda _: False, bool, records=[])
    llm.stream.assert_not_called()


def test_follow_up_preserves_dialogue_separately_from_evidence():
    llm = Mock()
    row = RetrievedSource("Synthetic note", 1, "1", "soap_report", "Signed SOAP")
    grounded_stream(
        None, "test", llm, "Explain that", "p", bool, bool,
        records=[row], previous=("What changed?", "Previous response"),
    )
    messages = llm.stream.call_args.args[0]
    assert messages[1:3] == [
        {"role": "user", "content": "What changed?"},
        {"role": "assistant", "content": "Previous response"},
    ]
    assert "Previous response" not in messages[-1]["content"]
    assert "[1] soap_report: Synthetic note" in messages[-1]["content"]


def test_same_sources_keep_numbers_when_relevance_changes():
    llm = Mock()
    rows = [
        RetrievedSource("Older file", 1, "a", "document", "File"),
        RetrievedSource("Follow-up", 1, "b", "soap_addendum", "Addendum"),
    ]
    for records in (rows, rows[::-1]):
        _, sources = grounded_stream(
            None, "test", llm, "sources", "p", bool, bool, records=records
        )
        assert [s.source_id for s in sources] == ["b", "a"]
        prompt = llm.stream.call_args.args[0][-1]["content"]
        assert "[1] soap_addendum: Follow-up" in prompt
        assert "[2] document: Older file" in prompt
