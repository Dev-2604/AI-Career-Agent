
from urllib.parse import parse_qs, urlparse

import pytest

from app.core.config import settings
from app.models.entities import GitHubOAuthState, User
from app.services.github_oauth_service import (
    build_github_authorization_url,
    consume_github_oauth_state,
    create_github_oauth_state,
)


def create_test_user(client, email="oauth@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "OAuth Candidate",
            "email": email,
            "password": "TestPassword123!",
        },
    )
    assert response.status_code == 201
    return email


def get_user_id(test_session_factory, email):
    with test_session_factory() as db:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        return user.id


def test_create_oauth_state_persists_hashed_nonce(
    client,
    test_session_factory,
):
    email = create_test_user(client)
    user_id = get_user_id(test_session_factory, email)

    with test_session_factory() as db:
        state = create_github_oauth_state(str(user_id), db)

    assert state

    with test_session_factory() as db:
        record = db.query(GitHubOAuthState).filter(
            GitHubOAuthState.user_id == user_id
        ).first()

        assert record is not None
        assert record.nonce_hash
        assert len(record.nonce_hash) == 64
        assert state not in record.nonce_hash
        assert record.consumed_at is None


def test_consume_oauth_state_succeeds_once(
    client,
    test_session_factory,
):
    email = create_test_user(client)
    user_id = get_user_id(test_session_factory, email)

    with test_session_factory() as db:
        state = create_github_oauth_state(str(user_id), db)

    with test_session_factory() as db:
        consumed_user_id = consume_github_oauth_state(state, db)

    assert consumed_user_id == str(user_id)

    with test_session_factory() as db:
        replay_result = consume_github_oauth_state(state, db)

    assert replay_result is None


def test_consume_invalid_oauth_state_returns_none(
    test_session_factory,
):
    with test_session_factory() as db:
        result = consume_github_oauth_state(
            "not-a-valid-jwt",
            db,
        )

    assert result is None


def test_build_github_authorization_url(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "GITHUB_CLIENT_ID",
        "test-client-id",
    )
    monkeypatch.setattr(
        settings,
        "GITHUB_REDIRECT_URI",
        "http://localhost:8000/api/v1/github/callback",
    )

    url = build_github_authorization_url("test-state")

    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    assert parsed.scheme == "https"
    assert parsed.netloc == "github.com"
    assert parsed.path == "/login/oauth/authorize"
    assert params["client_id"] == ["test-client-id"]
    assert params["redirect_uri"] == [
        "http://localhost:8000/api/v1/github/callback"
    ]
    assert params["state"] == ["test-state"]
    assert params["scope"] == ["offline_access"]


def test_build_authorization_url_requires_client_id(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "GITHUB_CLIENT_ID",
        "",
    )

    with pytest.raises(RuntimeError, match="Client ID"):
        build_github_authorization_url("test-state")
