
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.entities import GitHubAccount
from app.services.github_token_service import (
    encrypt_github_token,
    decrypt_github_token,
)
from app.services.github_oauth_service import (
    refresh_github_access_token,
    revoke_github_authorization,
)


class GitHubReauthorizationRequired(Exception):
    """Raised when a user must reconnect their GitHub account."""


def _expiry_time(seconds: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=int(seconds))


def save_github_account(
    db: Session,
    user_id,
    github_user_id: int,
    github_username: str,
    token_data: dict,
) -> GitHubAccount:
    account = db.scalar(
        select(GitHubAccount).where(
            GitHubAccount.user_id == user_id
        )
    )

    access_token = token_data.get("access_token")
    refresh_token = token_data.get("refresh_token")
    expires_in = token_data.get("expires_in")
    refresh_expires_in = token_data.get("refresh_token_expires_in")

    if not all([
        access_token,
        refresh_token,
        expires_in,
        refresh_expires_in,
    ]):
        raise ValueError("GitHub token response is incomplete.")

    values = {
        "github_user_id": int(github_user_id),
        "github_username": github_username,
        "access_token_encrypted": encrypt_github_token(access_token),
        "refresh_token_encrypted": encrypt_github_token(refresh_token),
        "access_token_expires_at": _expiry_time(expires_in),
        "refresh_token_expires_at": _expiry_time(refresh_expires_in),
    }

    if account is None:
        account = GitHubAccount(
            user_id=user_id,
            connected_at=datetime.now(timezone.utc),
            **values,
        )
        db.add(account)
    else:
        for field, value in values.items():
            setattr(account, field, value)

    try:
        db.commit()
        db.refresh(account)
        return account
    except IntegrityError as exc:
        db.rollback()
        raise ValueError(
            "Unable to save GitHub account connection."
        ) from exc


def get_github_account(
    db: Session,
    user_id,
) -> GitHubAccount | None:
    return db.scalar(
        select(GitHubAccount).where(
            GitHubAccount.user_id == user_id
        )
    )


async def get_valid_github_access_token(
    db: Session,
    user_id,
) -> str:
    account = get_github_account(db, user_id)

    if account is None:
        raise GitHubReauthorizationRequired(
            "GitHub account is not connected."
        )

    if not account.access_token_encrypted or not account.refresh_token_encrypted:
        raise GitHubReauthorizationRequired(
            "Reconnect GitHub to restore token access."
        )

    now = datetime.now(timezone.utc)
    expiry = account.access_token_expires_at

# SQLite may return naive datetimes even when timezone=True.
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry is not None and expiry > now + timedelta(minutes=5):
        return decrypt_github_token(account.access_token_encrypted)

    refresh_expiry = account.refresh_token_expires_at

    if refresh_expiry is not None and refresh_expiry.tzinfo is None:
        refresh_expiry = refresh_expiry.replace(tzinfo=timezone.utc)

    if refresh_expiry is not None and refresh_expiry <= now:
        raise GitHubReauthorizationRequired(
        "GitHub refresh token has expired. Reconnect your account."
    )
    refresh_token = decrypt_github_token(
        account.refresh_token_encrypted
    )

    try:
        token_data = await refresh_github_access_token(refresh_token)
    except Exception as exc:
        raise GitHubReauthorizationRequired(
            "Unable to refresh GitHub authorization. Reconnect your account."
        ) from exc

    account.access_token_encrypted = encrypt_github_token(
        token_data["access_token"]
    )
    account.refresh_token_encrypted = encrypt_github_token(
        token_data["refresh_token"]
    )
    account.access_token_expires_at = _expiry_time(
        token_data["expires_in"]
    )
    account.refresh_token_expires_at = _expiry_time(
        token_data["refresh_token_expires_in"]
    )

    try:
        db.commit()
        db.refresh(account)
    except Exception:
        db.rollback()
        raise

    return token_data["access_token"]


async def disconnect_github_account(
    db: Session,
    user_id,
) -> dict:
    account = get_github_account(db, user_id)

    if account is None:
        return {
            "disconnected": False,
            "github_authorization_revoked": False,
        }

    revoked = False

    try:
        access_token = await get_valid_github_access_token(db, user_id)
        await revoke_github_authorization(access_token)
        revoked = True
    except Exception:
        # Local disconnection must still be possible if GitHub
        # cannot be reached or the authorization has expired.
        revoked = False

    db.delete(account)
    db.commit()

    return {
        "disconnected": True,
        "github_authorization_revoked": revoked,
    }
