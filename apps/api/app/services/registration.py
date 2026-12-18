"""Atomic account/profile creation; PostgreSQL arbitrates duplicate races."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.passwords import hash_password
from app.models import DoctorProfile, PatientProfile, User, UserRole, VerificationStatus
from app.schemas.registration import RegistrationRequest, RegistrationResponse
from app.services.specialties import specialty_for


class DuplicateEmailError(Exception):
    pass


def register_user(session: Session, data: RegistrationRequest) -> RegistrationResponse:
    encoded_hash = hash_password(data.password.get_secret_value())
    user = User(email=data.email, password_hash=encoded_hash, role=UserRole(data.role))
    if data.role == "patient":
        user.patient_profile = PatientProfile(**data.profile.model_dump())
    else:
        profile_data = data.profile.model_dump(exclude={"specialization_description"})
        if data.profile.specialization == "Other" and data.profile.specialization_description:
            profile_data["specialization"] = data.profile.specialization_description
        elif data.profile.specialization:
            profile_data["specialization"] = specialty_for(
                data.profile.specialization
            ).specialization
        user.doctor_profile = DoctorProfile(**profile_data, status=VerificationStatus.PENDING)
    try:
        with session.begin():
            session.add(user)
            session.flush()
            result = RegistrationResponse(
                id=user.id,
                email=user.email,
                role=data.role,
                is_active=user.is_active,
                created_at=user.created_at,
                verification_status="pending" if data.role == "doctor" else None,
            )
        return result
    except IntegrityError as exc:
        # Classify by SQLSTATE/constraint, never by a potentially sensitive error message.
        if (
            getattr(exc.orig, "sqlstate", None) == "23505"
            and getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            == "users_email_key"
        ):
            raise DuplicateEmailError from None
        raise
