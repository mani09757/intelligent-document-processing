from datetime import timedelta

import pytest
from jose import jwt
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import create_access_token
from tests.conftest import make_user


async def test_register_login_and_me(client):
    r = await client.post("/api/v1/auth/register", json={"email": "Bob@Example.com", "password": "Sup3rSecret!"})
    assert r.status_code == 201
    assert r.json()["email"] == "bob@example.com"
    assert "hashed_password" not in r.json()

    r = await client.post("/api/v1/auth/token", data={"username": "BOB@example.com", "password": "Sup3rSecret!"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "bob@example.com"


async def test_duplicate_email_rejected(client, user):
    r = await client.post("/api/v1/auth/register", json={"email": user.email.upper(), "password": "Sup3rSecret!"})
    assert r.status_code == 409
    assert r.json()["error_code"] == "USER_ALREADY_EXISTS"


async def test_short_password_rejected(client):
    r = await client.post("/api/v1/auth/register", json={"email": "c@example.com", "password": "short"})
    assert r.status_code == 422


async def test_wrong_password_rejected(client, user):
    r = await client.post("/api/v1/auth/token", data={"username": user.email, "password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["error_code"] == "INVALID_CREDENTIALS"


async def test_inactive_user_cannot_login_or_use_token(client, db):
    user = await make_user(db, "inactive@example.com")
    user.is_active = False
    await db.commit()
    r = await client.post("/api/v1/auth/token", data={"username": user.email, "password": "CorrectHorse9!"})
    assert r.status_code == 401
    r = await client.get("/api/v1/documents", headers={"Authorization": f"Bearer {create_access_token(str(user.id))}"})
    assert r.status_code == 401


@pytest.mark.parametrize("token", [
    "not-a-jwt",
    jwt.encode({"sub": "00000000-0000-0000-0000-000000000000"}, "some-other-secret-0123456789abcdefghij", algorithm="HS256"),
    jwt.encode({"exp": 9999999999}, "test-secret-key-for-unit-tests-0123456789", algorithm="HS256"),  # no subject
    create_access_token("00000000-0000-0000-0000-000000000000", timedelta(seconds=-5)),  # expired
])
async def test_bad_tokens_rejected(client, token):
    r = await client.get("/api/v1/documents", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


async def test_protected_endpoints_require_token(client):
    for method, url in [("get", "/api/v1/documents"), ("get", "/api/v1/system/stats"),
                        ("get", "/api/v1/system/pipeline-config"), ("post", "/api/v1/query/ask")]:
        r = await getattr(client, method)(url)
        assert r.status_code == 401, url


@pytest.mark.parametrize("secret", ["", "short", "replace_with_a_secure_cryptographic_random_key_minimum_32_characters"])
def test_weak_secret_keys_rejected(secret):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY=secret)


def test_cors_wildcard_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY="x" * 40, CORS_ORIGINS="*")


async def test_cors_allows_only_configured_origin(client):
    ok = await client.options("/api/v1/documents", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = await client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


async def test_login_rate_limit(client, user):
    for _ in range(10):
        r = await client.post("/api/v1/auth/token", data={"username": user.email, "password": "nope-nope"})
        assert r.status_code == 401
    r = await client.post("/api/v1/auth/token", data={"username": user.email, "password": "nope-nope"})
    assert r.status_code == 429
    assert r.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
    assert r.headers["retry-after"] == "60"


async def test_register_rate_limit(client):
    for i in range(5):
        r = await client.post("/api/v1/auth/register", json={"email": f"u{i}@example.com", "password": "Sup3rSecret!"})
        assert r.status_code == 201
    r = await client.post("/api/v1/auth/register", json={"email": "u9@example.com", "password": "Sup3rSecret!"})
    assert r.status_code == 429


async def test_health(client):
    assert (await client.get("/health")).json()["status"] == "healthy"
    assert (await client.get("/health/db")).json()["database"] == "connected"
