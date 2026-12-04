"""Trusted-origin checks for authentication requests."""

from fastapi import HTTPException, Request


def require_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed_origins = request.app.state.settings.cors_origins

    if not origin or origin not in allowed_origins:
        raise HTTPException(
            status_code=403,
            detail="Untrusted request origin",
        )
