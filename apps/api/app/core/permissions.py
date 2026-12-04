"""Role-based authorization dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException

from app.models import User, UserRole, VerificationStatus
from app.routers.auth import get_current_user


def require_roles(*allowed_roles: UserRole):
    def check_role(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions",
            )

        return user

    return check_role


require_patient = require_roles(UserRole.PATIENT)
require_doctor = require_roles(UserRole.DOCTOR)
require_admin = require_roles(UserRole.ADMIN)


def require_verified_doctor(
    user: Annotated[User, Depends(require_doctor)],
) -> User:
    profile = user.doctor_profile

    if profile is None or profile.status != VerificationStatus.VERIFIED:
        raise HTTPException(
            status_code=403,
            detail="Doctor verification required",
        )

    return user
