"""Fixed-algorithm access tokens. Claims never supply authorization roles."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import jwt

from app.core.config import Settings

ACCESS_TOKEN_SECONDS = 900


class AuthConfigurationError(Exception):
    pass


def signing_key(settings: Settings) -> str:
    key = settings.jwt_secret_key.get_secret_value()
    if not key:
        raise AuthConfigurationError
    return key


def create_access_token(user_id: UUID, settings: Settings) -> str:
    now = int(datetime.now(UTC).timestamp())
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "nbf": now,
            "exp": now + ACCESS_TOKEN_SECONDS,
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "token_type": "access",
            "jti": str(uuid4()),
        },
        signing_key(settings),
        algorithm="HS256",
    )


def decode_access_token(token: str, settings: Settings) -> UUID:
    if len(token) > 4096:
        raise jwt.InvalidTokenError
    claims = jwt.decode(
        token,
        signing_key(settings),
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={
            "require": ["sub", "exp", "iat", "nbf", "iss", "aud", "jti", "token_type"],
            "strict_aud": True,
        },
    )
    if (
        claims["token_type"] != "access"
        or any(type(claims[name]) is not int for name in ("iat", "nbf", "exp"))
        or not 0 < claims["exp"] - claims["iat"] <= ACCESS_TOKEN_SECONDS
        or claims["nbf"] != claims["iat"]
    ):
        raise jwt.InvalidTokenError
    try:
        UUID(claims["jti"])
        return UUID(claims["sub"])
    except (ValueError, TypeError, AttributeError):
        raise jwt.InvalidTokenError from None
