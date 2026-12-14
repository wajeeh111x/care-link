import logging
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.cookies import (
    REFRESH_COOKIE_NAME,
    clear_refresh_cookie,
    set_refresh_cookie,
)
from app.core.csrf import require_trusted_origin
from app.core.tokens import (
    AuthConfigurationError,
    create_access_token,
    decode_access_token,
    signing_key,
)
from app.db.session import get_session
from app.models import User
from app.schemas.auth import CurrentUserResponse, LoginRequest, TokenResponse
from app.services.auth import authenticate_user
from app.services.refresh_tokens import (
    InvalidRefreshToken,
    create_refresh_session,
    revoke_refresh_token,
    rotate_refresh_token,
)

AUTH_ERROR = "Authentication failed"
logger = logging.getLogger(__name__)
NO_CACHE = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}


def secure_cookie(request: Request) -> bool:
    # Base cookie security on the actual transport. This keeps local HTTP
    # development usable even when APP_ENV is inherited as production, while
    # every HTTPS deployment still receives Secure/SameSite=None cookies.
    return request.url.scheme == "https"


def unauthorized() -> HTTPException:
    return HTTPException(
        401,
        AUTH_ERROR,
        headers={
            "WWW-Authenticate": "Bearer",
            **NO_CACHE,
        },
    )


def enforce_limit(
    request: Request,
    category: str,
    identity: str,
    limit: int,
) -> None:
    retry = request.app.state.login_limiter.check(category, identity, limit)

    if retry:
        raise HTTPException(
            429,
            "Too many authentication attempts",
            headers={"Retry-After": str(retry)},
        )


class AuthRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe_handler(request: Request):
            try:
                if request.method == "POST":
                    require_trusted_origin(request)

                    peer = request.client.host if request.client else "unknown"

                    endpoint = request.url.path.rsplit("/", 1)[-1]

                    if endpoint == "login":
                        enforce_limit(request, "ip", peer, 20)

                    elif endpoint == "refresh":
                        enforce_limit(request, "refresh_ip", peer, 30)

                response = await handler(request)

            except RequestValidationError:
                response = JSONResponse(
                    content={"detail": AUTH_ERROR},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )

            except HTTPException as exc:
                response = JSONResponse(
                    content={"detail": exc.detail},
                    status_code=exc.status_code,
                    headers=exc.headers,
                )

            except (SQLAlchemyError, AuthConfigurationError):
                response = JSONResponse(
                    {"detail": "Authentication unavailable"},
                    status_code=503,
                )

            response.headers.update(NO_CACHE)
            return response

        return safe_handler


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    route_class=AuthRoute,
)

bearer = HTTPBearer(auto_error=False)


# Authenticated user dependency
def get_current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),
    ],
    session: Annotated[Session, Depends(get_session)],
) -> User:

    if credentials is None:
        raise unauthorized()

    try:
        user_id = decode_access_token(
            credentials.credentials,
            request.app.state.settings,
        )

    except jwt.InvalidTokenError:
        raise unauthorized() from None

    user = session.get(User, user_id)

    if user is None or not user.is_active:
        raise unauthorized()

    return user


# Login endpoint
@router.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> TokenResponse:

    enforce_limit(request, "account", data.email, 5)

    settings = request.app.state.settings
    signing_key(settings)

    user = authenticate_user(
        session,
        data.email,
        data.password.get_secret_value(),
    )

    if user is None:
        raise unauthorized()

    access_token = create_access_token(user.id, settings)

    refresh_token = create_refresh_session(
        session,
        user.id,
    )

    session.commit()

    set_refresh_cookie(
        response,
        refresh_token,
        secure=secure_cookie(request),
    )

    return TokenResponse(access_token=access_token)


# Current authenticated user
@router.get("/me", response_model=CurrentUserResponse)
def me(
    user: Annotated[User, Depends(get_current_user)],
) -> CurrentUserResponse:

    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


# Refresh access token
@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> TokenResponse:

    settings = request.app.state.settings
    signing_key(settings)

    token = request.cookies.get(REFRESH_COOKIE_NAME)

    if not token:
        logger.info("refresh rejected: missing refresh cookie")
        raise unauthorized()

    try:
        user_id, new_token = rotate_refresh_token(
            session,
            token,
        )

    except InvalidRefreshToken as exc:
        # Keep diagnostics categorical; never log the token or database row.
        logger.info("refresh rejected: %s", exc.reason)
        raise unauthorized() from None

    access_token = create_access_token(
        user_id,
        settings,
    )

    set_refresh_cookie(
        response,
        new_token,
        secure=secure_cookie(request),
    )

    return TokenResponse(access_token=access_token)


# Logout endpoint
@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> Response:

    token = request.cookies.get(REFRESH_COOKIE_NAME)

    if token:
        revoke_refresh_token(session, token)

    response.status_code = 204

    clear_refresh_cookie(
        response,
        secure=secure_cookie(request),
    )

    return response
