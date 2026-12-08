from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from secrets import token_urlsafe
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.cookies import REFRESH_COOKIE_MAX_AGE, REFRESH_COOKIE_NAME, set_refresh_cookie
from app.core.login_limits import LoginLimiter
from app.core.tokens import AuthConfigurationError, create_access_token, decode_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import User

PASSWORD = "Synthetic login passphrase 123!"


@pytest.fixture
def auth_settings():
    return Settings(
        _env_file=None,
        app_env="test",
        jwt_secret_key=token_urlsafe(48),
        cors_origins=["http://localhost:4321"],
    )


def test_token_roundtrip_and_claims(auth_settings):
    user_id = uuid4()
    token = create_access_token(user_id, auth_settings)
    assert decode_access_token(token, auth_settings) == user_id
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == 900
    assert claims["nbf"] == claims["iat"]
    assert set(claims) == {"sub", "exp", "iat", "nbf", "iss", "aud", "jti", "token_type"}


@pytest.mark.parametrize(
    "case",
    [
        "expired",
        "future_iat",
        "future_nbf",
        "issuer",
        "audience",
        "subject",
        "type",
        "lifetime",
        "missing_exp",
        "missing_sub",
        "missing_jti",
        "missing_iat",
        "missing_nbf",
        "missing_iss",
        "missing_aud",
        "missing_token_type",
        "wrong_key",
        "algorithm",
        "unsigned",
        "malformed",
        "large",
        "date_type",
        "bad_jti",
        "audience_list",
    ],
)
def test_invalid_tokens(auth_settings, case):
    token = create_access_token(uuid4(), auth_settings)
    claims = jwt.decode(token, options={"verify_signature": False})
    now = int(datetime.now(UTC).timestamp())
    changes = {
        "expired": {"iat": now - 1000, "nbf": now - 1000, "exp": now - 100},
        "future_iat": {"iat": now + 60},
        "future_nbf": {"nbf": now + 60},
        "issuer": {"iss": "wrong"},
        "audience": {"aud": "wrong"},
        "subject": {"sub": "not-a-uuid"},
        "type": {"token_type": "refresh"},
        "lifetime": {"exp": now + 901},
        "date_type": {"iat": str(now)},
        "bad_jti": {"jti": "bad"},
        "audience_list": {"aud": [auth_settings.jwt_audience]},
    }
    claims.update(changes.get(case, {}))
    if case.startswith("missing_"):
        claims.pop(case.removeprefix("missing_"))
    key = (
        token_urlsafe(48)
        if case == "wrong_key"
        else auth_settings.jwt_secret_key.get_secret_value()
    )
    algorithm = "HS384" if case == "algorithm" else "HS256"
    token = jwt.encode(claims, key, algorithm=algorithm)
    if case == "unsigned":
        token = jwt.encode(claims, "", algorithm="none")
    elif case == "malformed":
        token = "invalid-token"
    elif case == "large":
        token = "x" * 4097
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token, auth_settings)


def test_secret_configuration(monkeypatch):
    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None, jwt_secret_key="synthetic-short-key")
    assert "synthetic-short-key" not in str(exc.value)
    with pytest.raises(AuthConfigurationError):
        create_access_token(uuid4(), Settings(_env_file=None, jwt_secret_key=""))
    secret = token_urlsafe(48)
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    assert Settings(_env_file=None).jwt_secret_key.get_secret_value() == secret


def test_rate_limit_expiry_capacity_and_concurrency(monkeypatch):
    import app.core.login_limits as limits

    monkeypatch.setattr(limits, "monotonic", lambda: 100)
    limiter = LoginLimiter(window=300, capacity=1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: limiter.check("account", "synthetic", 5), range(12)))
    assert results.count(0) == 5
    assert limiter.check("account", "different", 5) == 300
    monkeypatch.setattr(limits, "monotonic", lambda: 401)
    assert limiter.check("account", "different", 5) == 0


@pytest.fixture
def auth_client(auth_settings, registration_engine):
    app = create_app(auth_settings)

    def test_session():
        with Session(registration_engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Origin": "http://localhost:4321"},
    ) as client:
        yield client


def register(client, role="patient"):
    email = f"synthetic-{uuid4().hex}@example.com"
    profile = {"full_name": "Synthetic Login"}
    if role == "doctor":
        profile["license_no"] = "SYNTH-LOGIN"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "role": role,
            "profile": profile,
        },
    )
    assert response.status_code == 201
    return email, UUID(response.json()["id"])


@pytest.mark.integration
@pytest.mark.parametrize("role", ["patient", "doctor"])
def test_login_me_and_deactivation(auth_client, registration_engine, role, caplog):
    email, user_id = register(auth_client, role)
    response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": " " + email.upper() + " ",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    result = response.json()
    assert set(result) == {"access_token", "token_type", "expires_in"}
    assert result["expires_in"] == 900 and result["token_type"] == "bearer"
    token = result["access_token"]
    headers = {"Authorization": "Bearer " + token}
    response = auth_client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "id": str(user_id),
        "email": email,
        "role": role,
        "is_active": True,
        "created_at": response.json()["created_at"],
    }
    assert PASSWORD not in response.text + caplog.text and token not in caplog.text
    assert "$argon2" not in response.text + caplog.text
    with registration_engine.begin() as connection:
        connection.execute(update(User).where(User.id == user_id).values(is_active=False))
    assert auth_client.get("/api/v1/auth/me", headers=headers).status_code == 401
    response = auth_client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication failed"}


@pytest.mark.integration
def test_generic_failures_and_account_limit(auth_client):
    email, _ = register(auth_client)
    for data in (
        {"email": email, "password": "Incorrect synthetic passphrase"},
        {"email": "missing@example.com", "password": PASSWORD},
        {"email": "invalid", "password": PASSWORD},
        {"email": email, "password": PASSWORD, "role": "admin"},
    ):
        response = auth_client.post("/api/v1/auth/login", json=data)
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication failed"}
        assert response.headers["www-authenticate"] == "Bearer"
    # Same normalized account despite case/whitespace and forwarding-header spoofing.
    for _ in range(4):
        response = auth_client.post(
            "/api/v1/auth/login",
            json={
                "email": " " + email.upper() + " ",
                "password": "Incorrect synthetic passphrase",
            },
            headers={"X-Forwarded-For": str(uuid4())},
        )
        assert response.status_code == 401
    response = auth_client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 429
    assert 1 <= int(response.headers["retry-after"]) <= 300


@pytest.mark.integration
def test_me_invalid_missing_and_deleted_user(auth_client, auth_settings, registration_engine):
    for headers in ({}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer invalid"}):
        response = auth_client.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication failed"}
    _, user_id = register(auth_client)
    token = create_access_token(user_id, auth_settings)
    with registration_engine.begin() as connection:
        connection.execute(delete(User).where(User.id == user_id))
    assert (
        auth_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + token}).status_code
        == 401
    )


def test_ip_limiter_cors_and_private_invalid_json(auth_settings):
    app = create_app(auth_settings)
    app.dependency_overrides[get_session] = lambda: None
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Origin": "http://localhost:4321"},
    ) as client:
        for i in range(20):
            response = client.post(
                "/api/v1/auth/login",
                content='{"password":"' + PASSWORD,
                headers={"Content-Type": "application/json", "X-Forwarded-For": str(i)},
            )
            assert response.status_code == 401 and PASSWORD not in response.text
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 429
        for origin, expected in (("http://localhost:4321", 200), ("https://evil.example", 400)):
            response = client.options(
                "/api/v1/auth/me",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                    "Access-Control-Request-Headers": "Authorization",
                },
            )
            assert response.status_code == expected


@pytest.mark.integration
def test_login_refresh_logout_api_contract(auth_client):
    email, _ = register(auth_client)
    login_response = auth_client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert login_response.status_code == 200
    cookie = login_response.cookies.get(REFRESH_COOKIE_NAME)
    assert cookie
    set_cookie = login_response.headers["set-cookie"]
    assert f"Max-Age={REFRESH_COOKIE_MAX_AGE}" in set_cookie
    assert "HttpOnly" in set_cookie and "SameSite=none" in set_cookie and "Secure" in set_cookie

    refresh_response = auth_client.post("/api/v1/auth/refresh")
    assert refresh_response.status_code == 200
    assert refresh_response.json()["expires_in"] == 900
    assert refresh_response.cookies.get(REFRESH_COOKIE_NAME) != cookie

    logout_response = auth_client.post("/api/v1/auth/logout")
    assert logout_response.status_code == 204
    assert "Max-Age=0" in logout_response.headers["set-cookie"]
    assert auth_client.post("/api/v1/auth/refresh").status_code == 401


def test_auth_post_requires_trusted_origin(auth_settings):
    app = create_app(auth_settings)
    with TestClient(app, base_url="https://testserver") as client:
        for path in ("/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/auth/logout"):
            response = client.post(path, json={})
            assert response.status_code == 403
            assert response.json() == {"detail": "Untrusted request origin"}


def test_development_refresh_cookie_is_host_only_and_sent_on_local_http():
    from fastapi import Response

    response = Response()
    set_refresh_cookie(response, "synthetic-refresh-cookie", secure=False)

    cookie = response.headers["set-cookie"]
    assert "Path=/api/v1/auth" in cookie
    assert f"Max-Age={REFRESH_COOKIE_MAX_AGE}" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Secure" not in cookie
    assert "Domain=" not in cookie
