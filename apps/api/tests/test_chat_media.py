from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.routers.messaging import MEDIA_LIMIT, CallAction, transition, validate_media


def test_media_allowlist_and_limit():
    validate_media("image/jpeg", b"\xff\xd8\xfftest")
    validate_media("audio/webm", b"\x1aE\xdf\xa3test")
    for kind, body in [
        ("text/html", b"<script>"),
        ("image/png", b"fake"),
        ("application/pdf", b"%PDF-" + bytes(MEDIA_LIMIT)),
    ]:
        with pytest.raises(HTTPException):
            validate_media(kind, body)


def test_signaling():
    key = uuid4()
    offer = CallAction(id=key, action="offer", sdp="m=audio 9 RTP/AVP 0")
    answer = offer.model_copy(update={"action": "answer"})
    state = transition(None, offer, "alice", 100)
    for action, actor in [(offer, "bob"), (answer, "alice")]:
        with pytest.raises(HTTPException):
            transition(state, action, actor, 101)
    with pytest.raises(HTTPException):
        transition(state, answer, "bob", 146)
    active = transition(state, answer, "bob", 102)
    assert active["phase"] == "active"
    assert transition(active, CallAction(id=key, action="end"), "alice", 103) is None
    with pytest.raises(HTTPException):
        transition(active, CallAction(id=uuid4(), action="end"), "alice", 103)


def test_video_signaling_preserves_media_type_and_rejects_mismatch():
    key = uuid4()
    offer = CallAction(
        id=key,
        action="offer",
        kind="video",
        sdp="m=audio 9 RTP/AVP 0\nm=video 9 RTP/AVP 96",
    )
    state = transition(None, offer, "alice", 100)
    assert state["kind"] == "video"
    answer = CallAction(id=key, action="answer", kind="audio", sdp="m=audio 9 RTP/AVP 0")
    with pytest.raises(HTTPException) as error:
        transition(state, answer, "bob", 101)
    assert error.value.status_code == 409


def test_attachment_is_scoped_to_authorized_thread(monkeypatch):
    from types import SimpleNamespace

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.models import DirectConversation, DirectMessage
    from app.routers import messaging

    engine = create_engine("sqlite://")
    DirectConversation.__table__.create(engine)
    DirectMessage.__table__.create(engine)
    user = SimpleNamespace(id=uuid4(), role="patient")
    thread, other = uuid4(), uuid4()
    with Session(engine) as db:
        for key in (thread, other):
            db.add(DirectConversation(id=key, doctor_id=uuid4(), patient_id=user.id))
        item = DirectMessage(
            conversation_id=thread,
            sender_id=user.id,
            content="Voice note",
            client_message_id=str(uuid4()),
            media_type="audio/ogg",
            media=b"OggSsample",
        )
        db.add(item)
        db.commit()
        monkeypatch.setattr(messaging, "_conversation_for_user", lambda *_: True)
        response = messaging.download_media(thread, item.id, user, db)
        assert response.body == b"OggSsample"
        assert "no-store" in response.headers["cache-control"]
        with pytest.raises(HTTPException) as err:
            messaging.download_media(other, item.id, user, db)
        assert err.value.status_code == 404
