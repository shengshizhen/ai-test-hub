"""Authenticated profile Git token API tests."""
import logging

import pytest

from app.db.models import UserGitCredential

pytestmark = pytest.mark.asyncio


async def _register_and_login(client, username: str):
    password = "secret123"
    register = await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )
    assert register.status_code == 201, register.text
    login = await client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert login.status_code == 200, login.text
    return register.json()["id"]


async def test_git_token_get_requires_authentication(client):
    response = await client.get("/api/profile/git-token")

    assert response.status_code == 401, response.text


async def test_git_token_get_reports_unconfigured_without_sensitive_fields(client):
    await _register_and_login(client, "profile_empty")

    response = await client.get("/api/profile/git-token")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "configured": False,
        "masked_token": None,
        "updated_at": None,
    }


async def test_git_token_put_returns_only_masked_token_and_get_never_leaks_secret(client):
    await _register_and_login(client, "profile_token")
    token = "  github_pat_example_9876  "

    put_response = await client.put("/api/profile/git-token", json={"token": token})
    get_response = await client.get("/api/profile/git-token")

    assert put_response.status_code == 200, put_response.text
    assert get_response.status_code == 200, get_response.text
    for response in (put_response, get_response):
        body = response.json()
        assert body["configured"] is True
        assert body["masked_token"] == "*******************9876"
        assert set(body) == {"configured", "masked_token", "updated_at"}
        assert token.strip() not in response.text
        assert "encrypted_token" not in response.text


@pytest.mark.parametrize(
    ("token", "expected_mask"),
    [
        ("x", "*"),
        ("abcd", "****"),
        ("abcde", "*bcde"),
    ],
)
async def test_git_token_get_and_put_never_reveal_an_entire_short_token(
    client, token: str, expected_mask: str,
):
    await _register_and_login(client, f"profile_short_{len(token)}")

    put_response = await client.put("/api/profile/git-token", json={"token": token})
    get_response = await client.get("/api/profile/git-token")

    assert put_response.status_code == 200, put_response.text
    assert get_response.status_code == 200, get_response.text
    for response in (put_response, get_response):
        assert response.json()["masked_token"] == expected_mask
        assert response.json()["masked_token"] != token
        assert token not in response.text


@pytest.mark.parametrize("token", ["", "   ", "x" * 2049])
async def test_git_token_put_rejects_blank_or_overlong_values(client, token: str):
    await _register_and_login(client, f"profile_invalid_{len(token)}")

    response = await client.put("/api/profile/git-token", json={"token": token})

    assert response.status_code == 422, response.text


async def test_git_token_overlong_validation_does_not_echo_plaintext(client):
    await _register_and_login(client, "profile_validation")
    marker = "profile-token-plaintext-must-not-echo"
    token = marker + ("x" * 2048)

    response = await client.put("/api/profile/git-token", json={"token": token})

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail[0]["loc"] == ["body", "token"]
    assert detail[0]["type"] == "string_too_long"
    assert marker not in response.text

    unrelated = await client.post(
        "/api/auth/register",
        json={"username": "normal_validation", "password": "short"},
    )
    assert unrelated.status_code == 422, unrelated.text
    assert unrelated.json()["detail"][0]["input"] == "short"


async def test_git_token_request_cannot_target_another_users_credential(client):
    target_client = client
    target_id = await _register_and_login(target_client, "profile_target")
    target_token = "target-token-1111"
    target_response = await target_client.put(
        "/api/profile/git-token", json={"token": target_token}
    )
    assert target_response.status_code == 200, target_response.text

    from httpx import ASGITransport, AsyncClient
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as actor_client:
        actor_id = await _register_and_login(actor_client, "profile_actor")
        response = await actor_client.put(
            "/api/profile/git-token",
            json={"token": "actor-token-2222", "user_id": target_id},
        )

    assert response.status_code == 422, response.text

    from app.db.session import SessionLocal
    async with SessionLocal() as db:
        target = await db.get(UserGitCredential, target_id)
        actor = await db.get(UserGitCredential, actor_id)

    assert target is not None
    assert actor is None
    assert target.encrypted_token != target_token


async def test_git_token_logs_omit_query_values_on_success_and_error(client, caplog):
    await _register_and_login(client, "profile_logging")
    caplog.set_level(logging.INFO, logger="aitesthub")

    success_secret = "success-query-secret"
    success = await client.get(f"/api/profile/git-token?token={success_secret}")

    assert success.status_code == 200, success.text
    success_messages = [
        record.getMessage()
        for record in caplog.records
        if "/api/profile/git-token" in record.getMessage()
    ]
    assert success_messages
    assert all(success_secret not in message for message in success_messages)
    assert all("?" not in message for message in success_messages)

    caplog.clear()
    error_secret = "error-query-secret"
    error = await client.put(
        f"/api/profile/git-token?token={error_secret}", json={"token": ""}
    )

    assert error.status_code == 422, error.text
    error_messages = [
        record.getMessage()
        for record in caplog.records
        if "/api/profile/git-token" in record.getMessage()
    ]
    assert error_messages
    assert all(error_secret not in message for message in error_messages)
    assert all("?" not in message for message in error_messages)

    caplog.clear()
    normal = await client.get("/api/health?visible=normal-query-value")

    assert normal.status_code == 200, normal.text
    assert any(
        "?visible=normal-query-value" in record.getMessage()
        for record in caplog.records
        if "/api/health" in record.getMessage()
    )
