"""Account settings and authorization-gated profile pictures."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db.session import get_session
from app.models import Appointment, DoctorProfile, User
from app.models.users import CommunicationSettings
from app.routers.auth import get_current_user
from app.routers.messaging import _authorized_pair
from app.services.private_storage import private_storage

router = APIRouter(prefix="/communication", tags=["Communication settings"])
Account = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_session)]
MAX_UPLOAD = 2 * 1024 * 1024
STORAGE_ERRORS = (httpx.HTTPError, OSError, ValueError)


class NotificationPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_sounds: bool = True
    call_ringtone: bool = True
    browser_alerts: bool = False
    appointment_reminders: bool = True
    do_not_disturb: bool = False


@router.get("/preferences")
def preferences(user: Account, session: Database):
    row = session.get(CommunicationSettings, user.id)
    saved = row.notification_preferences if row else None
    return NotificationPreferences.model_validate(saved or {})


def lock_settings(session: Session, user_id: UUID):
    session.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()
    row = session.get(CommunicationSettings, user_id)
    if row is None:
        row = CommunicationSettings(user_id=user_id)
        session.add(row)
    return row


@router.put("/preferences")
def save_preferences(data: NotificationPreferences, user: Account, session: Database):
    lock_settings(session, user.id).notification_preferences = data.model_dump()
    session.commit()
    return data


@router.get("/reminders")
def reminders(user: Account, session: Database):
    if not preferences(user, session).appointment_reminders:
        return []
    now = datetime.now(UTC)
    return [
        {"id": row.id, "start_at": row.start_at}
        for row in session.scalars(
            select(Appointment)
            .where(
                or_(Appointment.patient_id == user.id, Appointment.doctor_id == user.id),
                Appointment.status == "confirmed",
                Appointment.start_at.between(now, now + timedelta(minutes=30)),
            )
            .order_by(Appointment.start_at)
            .limit(10)
        )
    ]


def compress_avatar(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise ValueError("Unsupported dimensions")
            image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (320, 320))
            output = BytesIO()
            image.save(output, "JPEG", quality=83, optimize=True)
            return output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Choose a valid JPEG, PNG or WebP image") from None


def avatar_owner(user: Account):
    if user.role not in ("patient", "doctor"):
        raise HTTPException(403, "Profile pictures are for patients and doctors")
    return user


def persist_avatar(request: Request, user: User, session: Session, data: bytes | None):
    owner = lock_settings(session, user.id)
    old_key = owner.avatar_key
    try:
        storage = private_storage(request.app.state.settings)
        new_key = storage.new_key("jpg") if data is not None else None
        if new_key:
            storage.store(new_key, data)
        elif old_key:
            storage.delete(old_key)
    except STORAGE_ERRORS:
        raise HTTPException(503, "Profile picture storage unavailable") from None
    owner.avatar_key = new_key
    try:
        session.commit()
    except Exception:
        if new_key:
            try:
                storage.delete(new_key)
            except STORAGE_ERRORS:
                pass
        raise
    if new_key and old_key:
        try:
            storage.delete(old_key)
        except STORAGE_ERRORS:
            # The old object is no longer reachable through the application.
            pass


@router.put("/avatar", status_code=204)
async def upload_avatar(
    request: Request, user: Annotated[User, Depends(avatar_owner)], session: Database
):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_UPLOAD:
            raise HTTPException(413, "Profile pictures must be under 2 MB")
        body.extend(chunk)
    data = await run_in_threadpool(compress_avatar, bytes(body))
    await run_in_threadpool(persist_avatar, request, user, session, data)


@router.delete("/avatar", status_code=204)
def remove_avatar(
    request: Request, user: Annotated[User, Depends(avatar_owner)], session: Database
):
    persist_avatar(request, user, session, None)


@router.get("/avatars/{user_id}")
def read_avatar(user_id: UUID, request: Request, user: Account, session: Database):
    target = session.get(User, user_id)
    if target is None or not target.is_active:
        raise HTTPException(404, "Profile picture unavailable")
    if user_id != user.id:
        public_doctor = target.role == "doctor" and session.scalar(
            select(DoctorProfile.user_id).where(
                DoctorProfile.user_id == target.id, DoctorProfile.status == "verified"
            )
        )
        if not public_doctor:
            _authorized_pair(session, user, user_id)
    settings = session.get(CommunicationSettings, user_id)
    if settings is None or not settings.avatar_key:
        raise HTTPException(404, "Profile picture unavailable")
    try:
        image = private_storage(request.app.state.settings).read(settings.avatar_key)
    except STORAGE_ERRORS:
        raise HTTPException(503, "Profile picture storage unavailable") from None
    if not image:
        raise HTTPException(404, "Profile picture unavailable")
    return Response(
        image, media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
