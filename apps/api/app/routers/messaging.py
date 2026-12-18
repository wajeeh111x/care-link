"""Secure doctor/patient messaging, delivered over JSON and bounded SSE polling."""

import json
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import (
    Appointment,
    DirectConversation,
    DirectMessage,
    DoctorProfile,
    PatientProfile,
    User,
    UserRole,
)
from app.routers.auth import get_current_user

router = APIRouter(prefix="/messages", tags=["Doctor-patient messaging"])
ACTIVE_LINK_STATUSES = ("requested", "confirmed", "in_progress", "completed")


class ConversationCreate(BaseModel):
    participant_id: UUID


class MessageCreate(BaseModel):
    client_message_id: str = Field(min_length=8, max_length=80)
    content: str = Field(min_length=1, max_length=4000)


class TypingUpdate(BaseModel):
    is_typing: bool = False


def _role(user: User) -> str:
    return str(getattr(user.role, "value", user.role))


def _authorized_pair(session: Session, user: User, participant_id: UUID) -> tuple[UUID, UUID]:
    role = _role(user)
    if role == UserRole.PATIENT.value:
        patient_id, doctor_id = user.id, participant_id
    elif role == UserRole.DOCTOR.value:
        profile = session.scalar(select(DoctorProfile).where(DoctorProfile.user_id == user.id))
        if profile is None or str(getattr(profile.status, "value", profile.status)) != "verified":
            raise HTTPException(403, "Doctor verification required")
        doctor_id, patient_id = user.id, participant_id
    else:
        raise HTTPException(403, "Messaging is limited to patients and doctors")
    linked = session.scalar(
        select(Appointment.id)
        .where(
            Appointment.doctor_id == doctor_id,
            Appointment.patient_id == patient_id,
            Appointment.status.in_(ACTIVE_LINK_STATUSES),
        )
        .limit(1)
    )
    if linked is None:
        raise HTTPException(404, "Messaging is available only for assigned patients")
    return doctor_id, patient_id


def _conversation_for_user(
    session: Session, user: User, conversation_id: UUID
) -> DirectConversation:
    role = _role(user)
    if role not in {UserRole.PATIENT.value, UserRole.DOCTOR.value}:
        raise HTTPException(403, "Messaging is limited to patients and doctors")
    predicate = (
        DirectConversation.patient_id == user.id
        if role == UserRole.PATIENT.value
        else DirectConversation.doctor_id == user.id
    )
    conversation = session.scalar(
        select(DirectConversation).where(DirectConversation.id == conversation_id, predicate)
    )
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    # Re-check the appointment link on every operation, so access is revoked when
    # all qualifying appointments are cancelled or removed.
    if (
        session.scalar(
            select(Appointment.id)
            .where(
                Appointment.doctor_id == conversation.doctor_id,
                Appointment.patient_id == conversation.patient_id,
                Appointment.status.in_(ACTIVE_LINK_STATUSES),
            )
            .limit(1)
        )
        is None
    ):
        raise HTTPException(404, "Conversation not found")
    return conversation


def _message_payload(message: DirectMessage) -> dict:
    return {
        "id": str(message.id),
        "conversation_id": str(message.conversation_id),
        "sender_id": str(message.sender_id),
        "client_message_id": message.client_message_id,
        "content": message.content,
        "created_at": message.created_at,
        "read_at": message.read_at,
    }


@router.get("/contacts")
def list_message_contacts(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    """List appointment-linked contacts eligible for messaging."""
    role = _role(user)
    if role == UserRole.PATIENT.value:
        own = Appointment.patient_id
        other = Appointment.doctor_id
        profile = DoctorProfile
    elif role == UserRole.DOCTOR.value:
        doctor = session.scalar(select(DoctorProfile).where(DoctorProfile.user_id == user.id))
        if doctor is None or str(getattr(doctor.status, "value", doctor.status)) != "verified":
            raise HTTPException(403, "Doctor verification required")
        own = Appointment.doctor_id
        other = Appointment.patient_id
        profile = PatientProfile
    else:
        raise HTTPException(403, "Messaging is limited to patients and doctors")

    rows = session.execute(
        select(profile.user_id, profile.full_name, Appointment.status)
        .join(Appointment, other == profile.user_id)
        .where(own == user.id, Appointment.status.in_(ACTIVE_LINK_STATUSES))
        .distinct()
        .order_by(profile.full_name)
    ).all()
    contacts = {}
    for participant_id, name, status in rows:
        contact = contacts.setdefault(
            participant_id, {"participant_id": participant_id, "name": name, "statuses": []}
        )
        contact["statuses"].append(str(getattr(status, "value", status)))
    return list(contacts.values())


@router.post("/conversations", status_code=201)
def create_conversation(
    data: ConversationCreate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    doctor_id, patient_id = _authorized_pair(session, user, data.participant_id)
    conversation = session.scalar(
        select(DirectConversation).where(
            DirectConversation.doctor_id == doctor_id,
            DirectConversation.patient_id == patient_id,
        )
    )
    if conversation is None:
        conversation = DirectConversation(doctor_id=doctor_id, patient_id=patient_id)
        session.add(conversation)
        try:
            session.commit()
            session.refresh(conversation)
        except IntegrityError:
            session.rollback()
            conversation = session.scalar(
                select(DirectConversation).where(
                    DirectConversation.doctor_id == doctor_id,
                    DirectConversation.patient_id == patient_id,
                )
            )
            if conversation is None:
                raise HTTPException(409, "Unable to create conversation") from None
    return {"id": conversation.id, "doctor_id": doctor_id, "patient_id": patient_id}


@router.get("/conversations")
def list_conversations(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    role = _role(user)
    if role == UserRole.PATIENT.value:
        predicate = DirectConversation.patient_id == user.id
        name_column = DoctorProfile.full_name
        join_column = DirectConversation.doctor_id == DoctorProfile.user_id
    elif role == UserRole.DOCTOR.value:
        predicate = DirectConversation.doctor_id == user.id
        name_column = PatientProfile.full_name
        join_column = DirectConversation.patient_id == PatientProfile.user_id
    else:
        raise HTTPException(403, "Messaging is limited to patients and doctors")
    unread = (
        select(func.count(DirectMessage.id))
        .where(
            DirectMessage.conversation_id == DirectConversation.id,
            DirectMessage.sender_id != user.id,
            DirectMessage.read_at.is_(None),
        )
        .correlate(DirectConversation)
        .scalar_subquery()
    )
    profile = DoctorProfile if role == UserRole.PATIENT.value else PatientProfile
    rows = session.execute(
        select(DirectConversation, name_column, unread)
        .join(profile, join_column)
        .where(predicate)
        .order_by(DirectConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": item.id,
            "participant_id": item.doctor_id if role == UserRole.PATIENT.value else item.patient_id,
            "participant_name": name,
            "updated_at": item.updated_at,
            "unread_count": count,
        }
        for item, name, count in rows
    ]


@router.get("/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
):
    conversation = _conversation_for_user(session, user, conversation_id)
    query = (
        select(DirectMessage)
        .where(DirectMessage.conversation_id == conversation.id)
        .order_by(DirectMessage.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(reversed(session.scalars(query).all()))
    total = (
        session.scalar(
            select(func.count(DirectMessage.id)).where(
                DirectMessage.conversation_id == conversation.id
            )
        )
        or 0
    )
    return {
        "items": [_message_payload(item) for item in items],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def send_message(
    conversation_id: UUID,
    data: MessageCreate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    existing = session.scalar(
        select(DirectMessage).where(
            DirectMessage.conversation_id == conversation.id,
            DirectMessage.client_message_id == data.client_message_id,
        )
    )
    if existing is not None:
        return _message_payload(existing)
    message = DirectMessage(
        conversation_id=conversation.id,
        sender_id=user.id,
        client_message_id=data.client_message_id,
        content=data.content.strip(),
    )
    session.add(message)
    conversation.updated_at = datetime.now(UTC)
    try:
        session.commit()
        session.refresh(message)
    except IntegrityError:
        session.rollback()
        existing = session.scalar(
            select(DirectMessage).where(
                DirectMessage.conversation_id == conversation.id,
                DirectMessage.client_message_id == data.client_message_id,
            )
        )
        if existing is None:
            raise HTTPException(409, "Unable to save message") from None
        message = existing
    return _message_payload(message)


@router.post("/conversations/{conversation_id}/read")
def mark_read(
    conversation_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    changed = (
        session.query(DirectMessage)
        .filter(
            DirectMessage.conversation_id == conversation.id,
            DirectMessage.sender_id != user.id,
            DirectMessage.read_at.is_(None),
        )
        .update({DirectMessage.read_at: datetime.now(UTC)}, synchronize_session=False)
    )
    session.commit()
    return {"marked_read": changed}


@router.post("/conversations/{conversation_id}/typing")
def update_typing(
    conversation_id: UUID,
    data: TypingUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    conversation.typing_user_id = user.id if data.is_typing else None
    conversation.typing_until = datetime.now(UTC) + timedelta(seconds=5) if data.is_typing else None
    session.commit()
    return {"is_typing": data.is_typing}


@router.get("/conversations/{conversation_id}/events")
def events(
    conversation_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    last_seen = session.scalar(
        select(func.max(DirectMessage.created_at)).where(
            DirectMessage.conversation_id == conversation.id
        )
    )

    def stream():
        nonlocal last_seen
        for _ in range(5):
            if await_disconnect(request):
                return
            session.expire_all()
            latest = session.scalar(
                select(func.max(DirectMessage.created_at)).where(
                    DirectMessage.conversation_id == conversation.id
                )
            )
            typing = bool(
                conversation.typing_user_id
                and conversation.typing_user_id != user.id
                and conversation.typing_until
                and conversation.typing_until > datetime.now(UTC)
            )
            if latest != last_seen:
                last_seen = latest
                payload = json.dumps({"updated_at": latest.isoformat() if latest else None})
                yield f"event: message\ndata: {payload}\n\n"
            else:
                yield ": heartbeat\n\n"
            yield f"event: typing\ndata: {json.dumps({'is_typing': typing})}\n\n"
            time.sleep(2)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def await_disconnect(request: Request) -> bool:
    # Vercel-compatible bounded SSE; disconnect detection is intentionally best effort.
    return False
