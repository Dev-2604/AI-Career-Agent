
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import User
from app.services.github_account_service import (
    GitHubReauthorizationRequired,
)
from app.services.github_repository_service import GitHubAPIError
from app.api.routes import github as github_routes
from app.api.routes import github_repositories as repository_routes


def register_and_login(client, email="routes@example.com"):
    payload = {
        "full_name": "Route Candidate",
        "email": email,
        "password": "TestPassword123!",
    }

    register_response = client.post(
        "/api/v1/auth/register",
        json=payload,
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": payload["password"],
        },
    )
    assert login_response.status_code == 200

    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def find_user_id(test_session_factory, email):
    with test_session_factory() as db:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        return user.id


def test_github_connect_requires_authentication(client):
    response = client.get("/api/v1/github/connect")
    assert response.status_code == 401


def test_github_connect_returns_authorization_url(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    monkeypatch.setattr(
        github_routes,
        "create_github_oauth_state",
        lambda user_id, db: "generated-state",
    )
    monkeypatch.setattr(
        github_routes,
        "build_github_authorization_url",
        lambda state: f"https://github.com/login/oauth/authorize?state={state}",
    )

    response = client.get(
        "/api/v1/github/connect",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["authorization_url"].startswith(
        "https://github.com/login/oauth/authorize"
    )
    assert "generated-state" in response.json()["authorization_url"]


def test_github_callback_denied_redirects_to_frontend(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        github_routes.settings,
        "FRONTEND_URL",
        "http://localhost:3000",
    )

    response = client.get(
        "/api/v1/github/callback",
        params={"error": "access_denied"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].endswith(
        "/settings/integrations?github=denied"
    )


def test_github_callback_requires_code_and_state(client):
    response = client.get("/api/v1/github/callback")

    assert response.status_code == 400
    assert "Missing GitHub" in response.json()["detail"]


def test_github_callback_rejects_invalid_state(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        github_routes,
        "consume_github_oauth_state",
        lambda state, db: None,
    )

    response = client.get(
        "/api/v1/github/callback",
        params={"code": "test-code", "state": "invalid-state"},
    )

    assert response.status_code == 400
    assert "Invalid" in response.json()["detail"]


def test_github_callback_completes_connection(
    client,
    test_session_factory,
    monkeypatch,
):
    email = "callback@example.com"
    headers = register_and_login(client, email)
    user_id = find_user_id(test_session_factory, email)

    monkeypatch.setattr(
        github_routes,
        "consume_github_oauth_state",
        lambda state, db: str(user_id),
    )
    monkeypatch.setattr(
        github_routes,
        "exchange_github_code",
        _async_value({
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "expires_in": 3600,
            "refresh_token_expires_in": 86400,
        }),
    )
    monkeypatch.setattr(
        github_routes,
        "get_github_user",
        _async_value({"id": 12345, "login": "test-candidate"}),
    )

    saved = {}

    def fake_save(**kwargs):
        saved.update(kwargs)

    monkeypatch.setattr(
        github_routes,
        "save_github_account",
        fake_save,
    )
    monkeypatch.setattr(
        github_routes.settings,
        "FRONTEND_URL",
        "http://localhost:3000",
    )

    response = client.get(
        "/api/v1/github/callback",
        params={"code": "test-code", "state": "valid-state"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].endswith(
        "/settings/integrations?github=connected"
    )
    assert saved["user_id"] == user_id
    assert saved["github_user_id"] == 12345
    assert saved["github_username"] == "test-candidate"


def _async_value(value):
    async def result(*args, **kwargs):
        return value

    return result


def test_github_callback_handles_exchange_failure(
    client,
    test_session_factory,
    monkeypatch,
):
    email = "callback-failure@example.com"
    register_and_login(client, email)
    user_id = find_user_id(test_session_factory, email)

    monkeypatch.setattr(
        github_routes,
        "consume_github_oauth_state",
        lambda state, db: str(user_id),
    )

    async def fail_exchange(code):
        raise RuntimeError("OAuth provider unavailable")

    monkeypatch.setattr(
        github_routes,
        "exchange_github_code",
        fail_exchange,
    )

    response = client.get(
        "/api/v1/github/callback",
        params={"code": "test-code", "state": "valid-state"},
    )

    assert response.status_code == 502
    assert "Unable to complete GitHub" in response.json()["detail"]


def test_github_status_requires_authentication(client):
    response = client.get("/api/v1/github/status")
    assert response.status_code == 401


def test_github_status_when_not_connected(client):
    headers = register_and_login(client)

    response = client.get(
        "/api/v1/github/status",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["connected"] is False


def test_github_status_when_connected(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    monkeypatch.setattr(
        github_routes,
        "get_github_account",
        lambda db, user_id: SimpleNamespace(
            github_username="candidate",
            github_user_id=12345,
        ),
    )

    response = client.get(
        "/api/v1/github/status",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "connected": True,
        "github_username": "candidate",
        "github_user_id": 12345,
    }


def test_github_disconnect_requires_authentication(client):
    response = client.delete("/api/v1/github/disconnect")
    assert response.status_code == 401


def test_github_disconnect_calls_account_service(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    async def fake_disconnect(db, user_id):
        return {
            "disconnected": True,
            "github_authorization_revoked": True,
        }

    monkeypatch.setattr(
        github_routes,
        "disconnect_github_account",
        fake_disconnect,
    )

    response = client.delete(
        "/api/v1/github/disconnect",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["disconnected"] is True
    assert response.json()["github_authorization_revoked"] is True


def test_repository_sync_requires_authentication(client):
    response = client.post("/api/v1/github/repositories/sync")
    assert response.status_code == 401


def test_repository_sync_success(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    async def fake_sync(db, user_id):
        return {
            "total_repositories": 5,
            "analyzed_repositories": 5,
            "failed_repositories": 0,
            "warnings": [],
            "message": "Repositories synchronized successfully.",
        }

    monkeypatch.setattr(
        repository_routes,
        "sync_github_repositories",
        fake_sync,
    )

    response = client.post(
        "/api/v1/github/repositories/sync",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["total_repositories"] == 5
    assert response.json()["analyzed_repositories"] == 5
    assert response.json()["failed_repositories"] == 0


def test_repository_sync_requires_reauthorization(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    async def fail_sync(db, user_id):
        raise GitHubReauthorizationRequired(
            "Reconnect GitHub."
        )

    monkeypatch.setattr(
        repository_routes,
        "sync_github_repositories",
        fail_sync,
    )

    response = client.post(
        "/api/v1/github/repositories/sync",
        headers=headers,
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Reconnect GitHub."


def test_repository_sync_handles_unexpected_error(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    async def fail_sync(db, user_id):
        raise RuntimeError("Unexpected failure")

    monkeypatch.setattr(
        repository_routes,
        "sync_github_repositories",
        fail_sync,
    )

    response = client.post(
        "/api/v1/github/repositories/sync",
        headers=headers,
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to synchronize GitHub repositories."
    )


def test_repository_list_requires_authentication(client):
    response = client.get("/api/v1/github/repositories")
    assert response.status_code == 401


def test_repository_list_returns_empty_list(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    monkeypatch.setattr(
        repository_routes,
        "list_github_repositories",
        lambda db, user_id: [],
    )

    response = client.get(
        "/api/v1/github/repositories",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "repositories": [],
    }


def test_repository_list_serializes_repository(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    repository = SimpleNamespace(
        id=uuid4(),
        repository_name="sample-project",
        repository_url="https://github.com/example/sample-project",
        description="A sample project",
        technologies=["Python", "FastAPI"],
        analysis={"summary": "Sample analysis"},
        analyzed_at=None,
    )

    monkeypatch.setattr(
        repository_routes,
        "list_github_repositories",
        lambda db, user_id: [repository],
    )

    response = client.get(
        "/api/v1/github/repositories",
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()

    assert data["total"] == 1
    assert data["repositories"][0]["repository_name"] == "sample-project"
    assert data["repositories"][0]["technologies"] == [
        "Python",
        "FastAPI",
    ]
    assert data["repositories"][0]["analysis"]["summary"] == (
        "Sample analysis"
    )


def test_repository_sync_handles_github_api_error(
    client,
    monkeypatch,
):
    headers = register_and_login(client)

    async def fail_sync(db, user_id):
        raise GitHubAPIError("GitHub API unavailable")

    monkeypatch.setattr(
        repository_routes,
        "sync_github_repositories",
        fail_sync,
    )

    response = client.post(
        "/api/v1/github/repositories/sync",
        headers=headers,
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "GitHub API unavailable"
