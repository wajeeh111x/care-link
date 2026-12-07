"""Secure authentication cookie management."""

from fastapi import Response

from app.services.refresh_tokens import REFRESH_TOKEN_SECONDS

REFRESH_COOKIE_NAME = "carelink_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"
REFRESH_COOKIE_MAX_AGE = REFRESH_TOKEN_SECONDS


def set_refresh_cookie(
    response: Response,
    token: str,
    secure: bool = True,
    max_age: int = REFRESH_COOKIE_MAX_AGE,
) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=secure,
        # Vercel and Render are different sites; CSRF is enforced by Origin checks.
        samesite="none" if secure else "lax",
        max_age=max_age,
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(
    response: Response,
    secure: bool = True,
) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="none" if secure else "lax",
    )
