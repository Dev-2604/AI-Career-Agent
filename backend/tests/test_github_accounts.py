
import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from app.models.entities import GitHubAccount, User
from app.services import github_account_service as account_service
from app.services.github_account_service import (
    GitHubReauthorizationRequired,
    get_github_account,
    get_valid_github_access_token,
    save_github_account,
    disconnect_github_account,
)


def register_user(client, email="account@example.com"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "GitHub Candidate",
            "email": email,
            "password": "TestPassword123!",
        },
    )
    assert response.status_code == 201
    return email


def find_user_id(test_session_factory, email):
    with test_session_factory() as db:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        return user.id


@pytest.fixture
def fake_encryption(monkeypatch):
    monkeypatch.setattr(
        account_service,
        "encrypt_github_token",
        lambda token: f"encrypted:{token}",
    )
    monkeypatch.setattr(
        account_service,
        "decrypt_github_token",
        lambda token: token.removeprefix("encrypted:"),
    )


@pytest.fixture
def token_data():
    return {
        "access_token": "access-token-1",
        "refresh_token": "refresh-token-1",
        "expires_in": 3600,
        "refresh_token_expires_in": 86400,
    }


def test_save_github_account_creates_account(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        account = save_github_account(
            db=db,
            user_id=user_id,
            github_user_id=12345,
            github_username="candidate",
            token_data=token_data,
        )

        assert account.github_username == "candidate"
        assert account.github_user_id == 12345
        assert account.access_token_encrypted == "encrypted:access-token-1"
        assert account.refresh_token_encrypted == "encrypted:refresh-token-1"
        assert account.access_token_expires_at is not None
        assert account.refresh_token_expires_at is not None


def test_save_github_account_updates_existing_account(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        first = save_github_account(
            db,
            user_id,
            12345,
            "old-name",
            token_data,
        )
        first_id = first.id

        updated = save_github_account(
            db,
            user_id,
            67890,
            "new-name",
            {
                **token_data,
                "access_token": "new-access",
                "refresh_token": "new-refresh",
            },
        )

        assert updated.id == first_id
        assert updated.github_user_id == 67890
        assert updated.github_username == "new-name"
        assert updated.access_token_encrypted == "encrypted:new-access"
        assert updated.refresh_token_encrypted == "encrypted:new-refresh"

        accounts = (
            db.query(GitHubAccount)
            .filter(GitHubAccount.user_id == user_id)
            .all()
        )
        assert len(accounts) == 1


@pytest.mark.parametrize(
    "missing_value",
    [None, "", 0],
)
def test_save_github_account_rejects_incomplete_tokens(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
    missing_value,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    incomplete = {**token_data, "expires_in": missing_value}

    with test_session_factory() as db:
        with pytest.raises(ValueError, match="incomplete"):
            save_github_account(
                db,
                user_id,
                12345,
                "candidate",
                incomplete,
            )


def test_get_github_account_returns_none_when_not_connected(
    client,
    test_session_factory,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        assert get_github_account(db, user_id) is None


def test_get_valid_token_returns_existing_access_token(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        save_github_account(
            db,
            user_id,
            12345,
            "candidate",
            token_data,
        )

        token = asyncio.run(
            get_valid_github_access_token(db, user_id)
        )

    assert token == "access-token-1"


def test_get_valid_token_requires_connected_account(
    client,
    test_session_factory,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        with pytest.raises(
            GitHubReauthorizationRequired,
            match="not connected",
        ):
            asyncio.run(
                get_valid_github_access_token(db, user_id)
            )


def test_get_valid_token_refreshes_expired_access_token(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
    monkeypatch,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    async def fake_refresh(refresh_token):
        assert refresh_token == "refresh-token-1"
        return {
            "access_token": "access-token-2",
            "refresh_token": "refresh-token-2",
            "expires_in": 3600,
            "refresh_token_expires_in": 86400,
        }

    monkeypatch.setattr(
        account_service,
        "refresh_github_access_token",
        fake_refresh,
    )

    with test_session_factory() as db:
        account = save_github_account(
            db,
            user_id,
            12345,
            "candidate",
            token_data,
        )

        account.access_token_expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        db.commit()

        token = asyncio.run(
            get_valid_github_access_token(db, user_id)
        )

        db.refresh(account)

        assert token == "access-token-2"
        assert account.access_token_encrypted == "encrypted:access-token-2"
        assert account.refresh_token_encrypted == "encrypted:refresh-token-2"


def test_get_valid_token_rejects_expired_refresh_token(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        account = save_github_account(
            db,
            user_id,
            12345,
            "candidate",
            token_data,
        )

        account.access_token_expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        account.refresh_token_expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        db.commit()

        with pytest.raises(
            GitHubReauthorizationRequired,
            match="refresh token has expired",
        ):
            asyncio.run(
                get_valid_github_access_token(db, user_id)
            )


def test_disconnect_without_account_returns_false(
    client,
    test_session_factory,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    with test_session_factory() as db:
        result = asyncio.run(
            disconnect_github_account(db, user_id)
        )

    assert result == {
        "disconnected": False,
        "github_authorization_revoked": False,
    }


def test_disconnect_removes_local_account_when_revocation_fails(
    client,
    test_session_factory,
    fake_encryption,
    token_data,
    monkeypatch,
):
    email = register_user(client)
    user_id = find_user_id(test_session_factory, email)

    async def fail_revocation(access_token):
        raise RuntimeError("GitHub unavailable")

    monkeypatch.setattr(
        account_service,
        "revoke_github_authorization",
        fail_revocation,
    )

    with test_session_factory() as db:
        save_github_account(
            db,
            user_id,
            12345,
            "candidate",
            token_data,
        )

        result = asyncio.run(
            disconnect_github_account(db, user_id)
        )

        assert get_github_account(db, user_id) is None

    assert result == {
        "disconnected": True,
        "github_authorization_revoked": False,
    }
