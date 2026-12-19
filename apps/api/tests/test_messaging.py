"""Focused messaging authorization and idempotency tests."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import DirectConversation, DirectMessage, NotificationEvent
from app.routers import messaging


def test_patient_pair_requires_an_assigned_appointment():
    patient_id, doctor_id = uuid4(), uuid4()
    user = SimpleNamespace(id=patient_id, role="patient")

    class SessionStub:
        def scalar(self, _query):
            return None

    with pytest.raises(Exception) as error:
        messaging._authorized_pair(SessionStub(), user, doctor_id)
    assert getattr(error.value, "status_code", None) == 404


def test_verified_doctor_pair_is_allowed_but_unverified_is_denied():
    doctor_id, patient_id = uuid4(), uuid4()
    user = SimpleNamespace(id=doctor_id, role="doctor")

    class SessionStub:
        def __init__(self, verified: bool):
            self.values = [
                SimpleNamespace(status="verified" if verified else "pending"),
                uuid4(),
            ]

        def scalar(self, _query):
            return self.values.pop(0)

    assert messaging._authorized_pair(SessionStub(True), user, patient_id) == (
        doctor_id,
        patient_id,
    )
    with pytest.raises(Exception) as error:
        messaging._authorized_pair(SessionStub(False), user, patient_id)
    assert getattr(error.value, "status_code", None) == 403


def test_contacts_allow_patient_and_verified_doctor_but_deny_admin():
    patient_id, doctor_id = uuid4(), uuid4()
    row = SimpleNamespace(participant_id=doctor_id, name="Synthetic Doctor", status="confirmed")

    class SessionStub:
        def __init__(self, profile=None):
            self.profile = profile

        def scalar(self, _query):
            return self.profile

        def execute(self, _query):
            return SimpleNamespace(all=lambda: [(row.participant_id, row.name, row.status)])

    patient = SimpleNamespace(id=patient_id, role="patient")
    assert messaging.list_message_contacts(patient, SessionStub()) == [
        {"participant_id": doctor_id, "name": "Synthetic Doctor", "statuses": ["confirmed"]}
    ]
    doctor = SimpleNamespace(id=doctor_id, role="doctor")
    profile = SimpleNamespace(status="verified")
    assert messaging.list_message_contacts(doctor, SessionStub(profile))
    with pytest.raises(Exception) as error:
        messaging.list_message_contacts(SimpleNamespace(id=uuid4(), role="admin"), SessionStub())
    assert getattr(error.value, "status_code", None) == 403


def test_message_retry_is_idempotent(monkeypatch):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    DirectConversation.__table__.create(engine)
    DirectMessage.__table__.create(engine)
    NotificationEvent.__table__.create(engine)
    conversation_id, patient_id = uuid4(), uuid4()
    with Session(engine) as session:
        conversation = DirectConversation(
            id=conversation_id, doctor_id=uuid4(), patient_id=patient_id
        )
        session.add(conversation)
        session.commit()
        monkeypatch.setattr(messaging, "_conversation_for_user", lambda *_: conversation)
        user = SimpleNamespace(id=patient_id, role="patient")
        first = messaging.send_message(
            conversation_id,
            messaging.MessageCreate(client_message_id="client-1234", content="Hello"),
            user,
            session,
        )
        second = messaging.send_message(
            conversation_id,
            messaging.MessageCreate(client_message_id="client-1234", content="Hello"),
            user,
            session,
        )
        assert first["id"] == second["id"]
        assert session.query(DirectMessage).count() == 1
