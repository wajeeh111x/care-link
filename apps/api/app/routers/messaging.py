"""Secure doctor/patient messaging, delivered over JSON and bounded SSE polling."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import (
    Appointment,
    CallHistory,
    ConversationPreference,
    DirectConversation,
    DirectMessage,
    DoctorProfile,
    MessageReaction,
    NotificationEvent,
    PatientProfile,
    User,
    UserPresence,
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
    reply_to_id: UUID | None = None


class TypingUpdate(BaseModel):
    is_typing: bool = False


class ReactionUpdate(BaseModel):
    reaction: Literal["❤️", "😂", "😮", "😢", "👍", "👏", "🙏"]


class MessageEdit(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class PresenceUpdate(BaseModel):
    state: Literal["online", "away", "offline"] = "online"
    hide_last_seen: bool | None = None


class PreferenceUpdate(BaseModel):
    pinned: bool | None = None
    muted: bool | None = None
    archived: bool | None = None


def _verified(doctor_id):
    return (
        select(DoctorProfile.user_id)
        .where(DoctorProfile.user_id == doctor_id, DoctorProfile.status == "verified")
        .correlate_except(DoctorProfile)
        .exists()
    )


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
            _verified(Appointment.doctor_id),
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
                _verified(Appointment.doctor_id),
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
        "reply_to_id": message.reply_to_id,
        "edited_at": message.edited_at,
        "deleted_at": message.deleted_at,
        "file_name": message.file_name,
        "file_size": message.file_size,
        "media_type": message.media_type,
        "created_at": message.created_at,
        "read_at": message.read_at,
    }


def _other_participant(conversation: DirectConversation, user_id: UUID) -> UUID:
    return conversation.patient_id if user_id == conversation.doctor_id else conversation.doctor_id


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
        .where(
            own == user.id,
            Appointment.status.in_(ACTIVE_LINK_STATUSES),
            _verified(Appointment.doctor_id),
        )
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
    _record_missed_calls(session, user.id)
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
        select(DirectConversation, name_column, unread, ConversationPreference)
        .join(profile, join_column)
        .outerjoin(
            ConversationPreference,
            (ConversationPreference.conversation_id == DirectConversation.id)
            & (ConversationPreference.user_id == user.id),
        )
        .where(
            predicate,
            _verified(DirectConversation.doctor_id),
            select(Appointment.id)
            .where(
                Appointment.doctor_id == DirectConversation.doctor_id,
                Appointment.patient_id == DirectConversation.patient_id,
                Appointment.status.in_(ACTIVE_LINK_STATUSES),
            )
            .exists(),
        )
        .order_by(DirectConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": item.id,
            "participant_id": item.doctor_id if role == UserRole.PATIENT.value else item.patient_id,
            "participant_name": name,
            "updated_at": item.updated_at,
            "unread_count": count,
            "call": call_summary(item.call_state),
            "typing": bool(
                item.typing_user_id != user.id
                and item.typing_until
                and item.typing_until > datetime.now(UTC)
            ),
            "pinned": bool(preference.pinned) if preference else False,
            "muted": bool(preference.muted) if preference else False,
            "archived": bool(preference.archived) if preference else False,
        }
        for item, name, count, preference in rows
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


@router.get("/conversations/{conversation_id}/search")
def search_messages(
    conversation_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=50, ge=1, le=100),
):
    conversation = _conversation_for_user(session, user, conversation_id)
    rows = session.scalars(
        select(DirectMessage)
        .where(
            DirectMessage.conversation_id == conversation.id,
            DirectMessage.deleted_at.is_(None),
            DirectMessage.content.ilike(f"%{q}%"),
        )
        .order_by(DirectMessage.created_at.desc())
        .limit(limit)
    ).all()
    return [_message_payload(row) for row in rows]


@router.put("/conversations/{conversation_id}/messages/{message_id}")
def edit_message(
    conversation_id: UUID,
    message_id: UUID,
    data: MessageEdit,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    message = session.scalar(
        select(DirectMessage).where(
            DirectMessage.id == message_id,
            DirectMessage.conversation_id == conversation.id,
            DirectMessage.sender_id == user.id,
            DirectMessage.deleted_at.is_(None),
        )
    )
    if message is None:
        raise HTTPException(404, "Message not found")
    message.content = data.content.strip()
    message.edited_at = datetime.now(UTC)
    session.commit()
    return _message_payload(message)


@router.delete("/conversations/{conversation_id}/messages/{message_id}")
def delete_message(
    conversation_id: UUID,
    message_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    message = session.scalar(
        select(DirectMessage).where(
            DirectMessage.id == message_id,
            DirectMessage.conversation_id == conversation.id,
            DirectMessage.sender_id == user.id,
            DirectMessage.deleted_at.is_(None),
        )
    )
    if message is None:
        raise HTTPException(404, "Message not found")
    message.deleted_at = datetime.now(UTC)
    message.content = "Message deleted"
    message.media = None
    session.commit()
    return {"deleted": True}


@router.put("/conversations/{conversation_id}/messages/{message_id}/reaction")
def react_message(
    conversation_id: UUID,
    message_id: UUID,
    data: ReactionUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    message = session.scalar(
        select(DirectMessage).where(
            DirectMessage.id == message_id, DirectMessage.conversation_id == conversation.id
        )
    )
    if message is None:
        raise HTTPException(404, "Message not found")
    reaction = session.scalar(
        select(MessageReaction).where(
            MessageReaction.message_id == message.id, MessageReaction.user_id == user.id
        )
    )
    if reaction is None:
        reaction = MessageReaction(message_id=message.id, user_id=user.id, reaction=data.reaction)
        session.add(reaction)
    elif reaction.reaction == data.reaction:
        session.delete(reaction)
    else:
        reaction.reaction = data.reaction
    session.commit()
    rows = session.scalars(
        select(MessageReaction).where(MessageReaction.message_id == message.id)
    ).all()
    return {"reactions": [{"reaction": row.reaction, "user_id": row.user_id} for row in rows]}


@router.post("/conversations/{conversation_id}/presence")
def update_presence(
    conversation_id: UUID,
    data: PresenceUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    presence = session.get(UserPresence, user.id)
    if presence is None:
        presence = UserPresence(user_id=user.id)
        session.add(presence)
    presence.state = data.state
    presence.last_seen = datetime.now(UTC)
    if data.hide_last_seen is not None:
        presence.hide_last_seen = data.hide_last_seen
    session.commit()
    other = session.get(UserPresence, _other_participant(conversation, user.id))
    if other is None or other.hide_last_seen:
        return {"state": "offline", "last_seen": None}
    return {"state": other.state, "last_seen": other.last_seen}


@router.get("/notifications")
def list_notifications(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    limit: int = Query(default=50, ge=1, le=100),
):
    rows = session.execute(
        select(NotificationEvent, ConversationPreference.muted)
        .outerjoin(
            ConversationPreference,
            (ConversationPreference.conversation_id == NotificationEvent.conversation_id)
            & (ConversationPreference.user_id == user.id),
        )
        .where(NotificationEvent.user_id == user.id)
        .order_by(NotificationEvent.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "conversation_id": row.conversation_id,
            "message_id": row.message_id,
            "created_at": row.created_at,
            "read_at": row.read_at,
            "muted": bool(muted),
        }
        for row, muted in rows
    ]


@router.post("/notifications/read")
def mark_notifications_read(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    changed = (
        session.query(NotificationEvent)
        .filter(NotificationEvent.user_id == user.id, NotificationEvent.read_at.is_(None))
        .update({NotificationEvent.read_at: datetime.now(UTC)}, synchronize_session=False)
    )
    session.commit()
    return {"marked_read": changed}


@router.put("/conversations/{conversation_id}/preferences")
def update_conversation_preferences(
    conversation_id: UUID,
    data: PreferenceUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    preference = session.scalar(
        select(ConversationPreference).where(
            ConversationPreference.conversation_id == conversation.id,
            ConversationPreference.user_id == user.id,
        )
    )
    if preference is None:
        preference = ConversationPreference(conversation_id=conversation.id, user_id=user.id)
        session.add(preference)
    for field in ("pinned", "muted", "archived"):
        value = getattr(data, field)
        if value is not None:
            setattr(preference, field, value)
    session.commit()
    return {"pinned": preference.pinned, "muted": preference.muted, "archived": preference.archived}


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
        if existing.sender_id != user.id:
            raise HTTPException(409, "Message identifier already in use")
        return _message_payload(existing)
    if data.reply_to_id is not None and session.scalar(
        select(DirectMessage.id).where(
            DirectMessage.id == data.reply_to_id,
            DirectMessage.conversation_id == conversation.id,
        )
    ) is None:
        raise HTTPException(400, "Reply target is not in this conversation")
    message = DirectMessage(
        conversation_id=conversation.id,
        sender_id=user.id,
        client_message_id=data.client_message_id,
        content=data.content.strip(),
        reply_to_id=data.reply_to_id,
    )
    session.add(message)
    conversation.updated_at = datetime.now(UTC)
    session.add(
        NotificationEvent(
            user_id=_other_participant(conversation, user.id),
            kind="new_message",
            conversation_id=conversation.id,
            message_id=message.id,
        )
    )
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
        if existing.sender_id != user.id:
            raise HTTPException(409, "Message identifier already in use") from None
        message = existing
    except OperationalError:
        # Keep the additive notification rollout backward-compatible while an
        # older deployment is awaiting migration; the message remains durable.
        session.rollback()
        message = DirectMessage(
            conversation_id=conversation.id,
            sender_id=user.id,
            client_message_id=data.client_message_id,
            content=data.content.strip(),
        )
        session.add(message)
        session.commit()
        session.refresh(message)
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


MEDIA_LIMIT = 3 * 1024 * 1024
MEDIA = {
    "image/png": (b"\x89PNG\r\n\x1a\n", "png"),
    "image/jpeg": (b"\xff\xd8\xff", "jpg"),
    "application/pdf": (b"%PDF-", "pdf"),
    "audio/webm": (b"\x1aE\xdf\xa3", "webm"),
    "audio/ogg": (b"OggS", "ogg"),
    "audio/mp4": (b"ftyp", "m4a"),
}


def validate_media(kind, data):
    if len(data) > MEDIA_LIMIT:
        raise HTTPException(413, "Maximum file size is 3 MB")
    offset = 4 if kind == "audio/mp4" else 0
    if kind not in MEDIA or not data[offset:].startswith(MEDIA[kind][0]):
        raise HTTPException(415, "Unsupported or invalid file")


@router.post("/conversations/{conversation_id}/media", status_code=201)
async def upload_media(
    conversation_id: UUID,
    client_id: UUID,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    conversation = _conversation_for_user(session, user, conversation_id)
    kind = request.headers.get("content-type", "").split(";")[0].lower()
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MEDIA_LIMIT:
            raise HTTPException(413, "Maximum file size is 3 MB")
        data.extend(chunk)
    validate_media(kind, data)
    query = select(DirectMessage).where(
        DirectMessage.conversation_id == conversation_id,
        DirectMessage.client_message_id == str(client_id),
        DirectMessage.sender_id == user.id,
    )
    existing = session.scalar(query)
    if existing:
        return _message_payload(existing)
    message = DirectMessage(
        conversation_id=conversation_id,
        sender_id=user.id,
        client_message_id=str(client_id),
        media=bytes(data),
        media_type=kind,
        file_name=request.headers.get("x-file-name")[:255]
        if request.headers.get("x-file-name")
        else ("voice-note." + MEDIA[kind][1] if kind.startswith("audio/") else None),
        file_size=len(data),
        content="Voice note" if kind.startswith("audio/") else "Attachment." + MEDIA[kind][1],
    )
    conversation.updated_at = datetime.now(UTC)
    session.add(message)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        message = session.scalar(query)
        if not message:
            raise HTTPException(409, "Attachment conflict") from None
    return _message_payload(message)


@router.get("/conversations/{conversation_id}/media/{message_id}")
def download_media(
    conversation_id: UUID,
    message_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    _conversation_for_user(session, user, conversation_id)
    message = session.scalar(
        select(DirectMessage).where(
            DirectMessage.conversation_id == conversation_id, DirectMessage.id == message_id
        )
    )
    if not message or message.media_type not in MEDIA or not message.media:
        raise HTTPException(404, "Attachment unavailable")
    return Response(
        message.media,
        media_type=message.media_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment; filename=carelink." + MEDIA[message.media_type][1],
        },
    )


class CallAction(BaseModel):
    action: Literal["offer", "answer", "end", "heartbeat"]
    id: UUID
    kind: Literal["audio", "video"] = "audio"
    sdp: str = Field(default="", max_length=32000)


def call_summary(state):
    if state and state["expires"] > time.time():
        return {
            "id": state["id"],
            "caller": state["caller"],
            "kind": state.get("kind", "audio"),
            "phase": state["phase"],
        }
    return None


def transition(state, action, actor, now):
    if state and state["expires"] <= now:
        state = None
    if action.action in ("offer", "answer"):
        tracks = [line for line in action.sdp.splitlines() if line.startswith("m=")]
        expected = ["m=audio "] if action.kind == "audio" else ["m=audio ", "m=video "]
        if len(tracks) != len(expected) or any(
            not track.startswith(prefix) for track, prefix in zip(tracks, expected, strict=True)
        ):
            raise HTTPException(422, "Invalid call media tracks")
    if action.action == "offer":
        if state:
            raise HTTPException(409, "Call already in progress")
        return dict(
            id=str(action.id),
            caller=actor,
            kind=action.kind,
            phase="ringing",
            offer=action.sdp,
            expires=now + 45,
        )
    if not state or state["id"] != str(action.id):
        raise HTTPException(409, "Call ended")
    if action.action == "answer" and state.get("kind", "audio") != action.kind:
        raise HTTPException(409, "Call media type changed")
    if action.action == "end":
        return None
    if action.action == "answer":
        if actor == state["caller"] or state["phase"] != "ringing":
            raise HTTPException(409, "Cannot answer this call")
        return dict(
            state,
            phase="active",
            answer=action.sdp,
            caller_seen=now,
            recipient_seen=now,
            expires=now + 40,
        )
    if state["phase"] != "active":
        raise HTTPException(409, "Call is not active")
    state = dict(state)
    state["caller_seen" if actor == state["caller"] else "recipient_seen"] = now
    state["expires"] = min(state["caller_seen"], state["recipient_seen"]) + 40
    return state


@router.post("/conversations/{conversation_id}/call")
def signal_call(
    conversation_id: UUID,
    data: CallAction,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    _conversation_for_user(session, user, conversation_id)
    conversation = session.scalar(
        select(DirectConversation)
        .where(DirectConversation.id == conversation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not conversation:
        raise HTTPException(404, "Conversation unavailable")
    now = time.time()
    previous = conversation.call_state
    state = transition(previous, data, str(user.id), now)
    if data.action == "offer":
        receiver = (
            conversation.patient_id if user.id == conversation.doctor_id else conversation.doctor_id
        )
        history = CallHistory(
            conversation_id=conversation.id,
            caller_id=user.id,
            receiver_id=receiver,
            kind=data.kind,
            status="ringing",
        )
        session.add(history)
        session.flush()
        state["history_id"] = str(history.id)
    elif previous and previous.get("history_id"):
        history = session.get(CallHistory, UUID(previous["history_id"]))
        if history:
            if data.action == "answer":
                history.status = "completed"
                history.answered_at = datetime.now(UTC)
            elif data.action == "end":
                history.ended_at = datetime.now(UTC)
                history.status = (
                    "completed" if history.answered_at
                    else "declined" if user.id == history.receiver_id
                    else "cancelled"
                )
                if history.answered_at:
                    history.duration_seconds = max(
                        0, int((history.ended_at - history.answered_at).total_seconds())
                    )
    conversation.call_state = state
    session.commit()
    return call_summary(state)


def _record_missed_calls(session: Session, user_id: UUID):
    now = datetime.now(UTC)
    missed = session.execute(
        update(CallHistory)
        .where(
            CallHistory.receiver_id == user_id,
            CallHistory.status == "ringing",
            CallHistory.started_at <= now - timedelta(seconds=45),
        )
        .values(status="missed", ended_at=now)
        .returning(CallHistory.conversation_id)
    ).scalars().all()
    for conversation_id in missed:
        session.add(NotificationEvent(
            user_id=user_id, kind="missed_call", conversation_id=conversation_id
        ))
    if missed:
        session.commit()


@router.get("/conversations/{conversation_id}/call")
def get_call(
    conversation_id: UUID,
    response: Response,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    state = _conversation_for_user(session, user, conversation_id).call_state
    response.headers["Cache-Control"] = "no-store"
    return state if call_summary(state) else None


@router.get("/conversations/{conversation_id}/calls")
def call_history(
    conversation_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    limit: int = Query(default=50, ge=1, le=100),
):
    conversation = _conversation_for_user(session, user, conversation_id)
    rows = session.scalars(
        select(CallHistory)
        .where(CallHistory.conversation_id == conversation.id)
        .order_by(CallHistory.started_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": item.id,
            "caller_id": item.caller_id,
            "receiver_id": item.receiver_id,
            "kind": item.kind,
            "status": item.status,
            "started_at": item.started_at,
            "answered_at": item.answered_at,
            "ended_at": item.ended_at,
            "duration_seconds": item.duration_seconds,
        }
        for item in rows
    ]


@router.get("/conversations/{conversation_id}/ice")
def call_ice(
    conversation_id: UUID,
    response: Response,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    """Issue time-limited credentials for a TURN REST compatible relay."""
    _conversation_for_user(session, user, conversation_id)
    response.headers["Cache-Control"] = "private, no-store"
    urls = [
        u.strip()
        for u in os.getenv("TURN_URLS", "").split(",")
        if u.strip().startswith(("turn:", "turns:"))
    ]
    secret = os.getenv("TURN_SHARED_SECRET")
    if not urls or not secret:
        return []
    username = f"{int(time.time()) + 3600}:{secrets.token_hex(12)}"
    token = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return [
        {
            "urls": urls,
            "username": username,
            "credential": base64.b64encode(token).decode("ascii"),
        }
    ]
