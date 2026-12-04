from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.permissions import (
    require_admin,
    require_doctor,
    require_patient,
    require_verified_doctor,
)
from app.models import UserRole, VerificationStatus


@pytest.mark.parametrize(
    "dependency,allowed_role",
    [
        (require_patient, UserRole.PATIENT),
        (require_doctor, UserRole.DOCTOR),
        (require_admin, UserRole.ADMIN),
    ],
)
@pytest.mark.parametrize("role", list(UserRole))
def test_role_permissions(dependency, allowed_role, role):
    user = SimpleNamespace(role=role)

    if role == allowed_role:
        assert dependency(user) is user
    else:
        with pytest.raises(HTTPException) as exc:
            dependency(user)

        assert exc.value.status_code == 403


@pytest.mark.parametrize(
    "status",
    list(VerificationStatus),
)
def test_doctor_verification(status):
    user = SimpleNamespace(
        role=UserRole.DOCTOR,
        doctor_profile=SimpleNamespace(status=status),
    )

    if status == VerificationStatus.VERIFIED:
        assert require_verified_doctor(user) is user
    else:
        with pytest.raises(HTTPException) as exc:
            require_verified_doctor(user)

        assert exc.value.status_code == 403


def test_missing_doctor_profile():
    user = SimpleNamespace(
        role=UserRole.DOCTOR,
        doctor_profile=None,
    )

    with pytest.raises(HTTPException) as exc:
        require_verified_doctor(user)

    assert exc.value.status_code == 403
