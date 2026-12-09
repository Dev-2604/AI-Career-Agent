
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from urllib.parse import urlencode
import uuid
import httpx
import jwt
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import GitHubOAuthState


OAUTH_STATE_EXPIRE_MINUTES = 10

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"


def create_github_oauth_state(user_id: str, db: Session) -> str:
    now = datetime.now(timezone.utc)
    nonce = secrets.token_urlsafe(32)
    nonce_hash = hashlib.sha256(nonce.encode()).hexdigest()
    expires_at = now + timedelta(minutes=OAUTH_STATE_EXPIRE_MINUTES)

    try:
        db.add(
            GitHubOAuthState(
                user_id=uuid.UUID(user_id),
                nonce_hash=nonce_hash,
                expires_at=expires_at,
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    payload = {
        "sub": user_id,
        "purpose": "github_oauth",
        "nonce": nonce,
        "iat": now,
        "exp": expires_at,
    }

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm="HS256",
    )


def consume_github_oauth_state(
    state: str,
    db: Session,
) -> str | None:
    try:
        payload = jwt.decode(
            state,
            settings.SECRET_KEY,
            algorithms=["HS256"],
        )

        if payload.get("purpose") != "github_oauth":
            return None

        user_id = payload.get("sub")
        nonce = payload.get("nonce")
        parsed_user_id = uuid.UUID(user_id)

        if not user_id or not nonce:
            return None

        nonce_hash = hashlib.sha256(nonce.encode()).hexdigest()
        now = datetime.now(timezone.utc)

        result = db.execute(
            update(GitHubOAuthState)
            .where(
                GitHubOAuthState.user_id == parsed_user_id,
                GitHubOAuthState.nonce_hash == nonce_hash,
                GitHubOAuthState.consumed_at.is_(None),
                GitHubOAuthState.expires_at > now,
            )
            .values(consumed_at=now)
        )

        if result.rowcount != 1:
            db.rollback()
            return None

        db.commit()
        return user_id

    except jwt.InvalidTokenError:
        db.rollback()
        return None
    except Exception:
        db.rollback()
        raise


def build_github_authorization_url(state: str) -> str:
    if not settings.GITHUB_CLIENT_ID:
        raise RuntimeError("GitHub Client ID is not configured.")

    params = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "redirect_uri": settings.GITHUB_REDIRECT_URI,
        "state": state,
        "scope": "offline_access",
    }

    return f"{GITHUB_AUTHORIZE_URL}?{urlencode(params)}"


async def _request_token(payload: dict) -> dict:
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise RuntimeError("GitHub OAuth credentials are not configured.")

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            GITHUB_TOKEN_URL,
            params=payload,
            headers={"Accept": "application/json"},
        )

    response.raise_for_status()
    data = response.json()

    if data.get("error"):
        raise RuntimeError(
            data.get("error_description", "GitHub token request failed.")
        )

    if not data.get("access_token"):
        raise RuntimeError("GitHub did not return an access token.")

    return data


async def exchange_github_code(code: str) -> dict:
    data = await _request_token({
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "code": code,
        "redirect_uri": settings.GITHUB_REDIRECT_URI,
    })

    if not data.get("refresh_token"):
        raise RuntimeError("GitHub did not return a refresh token.")

    if not data.get("expires_in") or not data.get("refresh_token_expires_in"):
        raise RuntimeError("GitHub returned incomplete token expiry data.")

    return data


async def refresh_github_access_token(refresh_token: str) -> dict:
    if not refresh_token:
        raise ValueError("GitHub refresh token is missing.")

    data = await _request_token({
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    })

    if not data.get("refresh_token"):
        raise RuntimeError("GitHub did not return a replacement refresh token.")

    if not data.get("expires_in") or not data.get("refresh_token_expires_in"):
        raise RuntimeError("GitHub returned incomplete refreshed token data.")

    return data


async def get_github_user(access_token: str) -> dict:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            GITHUB_USER_URL,
            headers=headers,
        )

    response.raise_for_status()
    user_data = response.json()

    if not user_data.get("id") or not user_data.get("login"):
        raise RuntimeError("GitHub returned an incomplete user profile.")

    return user_data


async def revoke_github_authorization(access_token: str) -> None:
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise RuntimeError("GitHub OAuth credentials are not configured.")

    url = (
        "https://api.github.com/applications/"
        f"{settings.GITHUB_CLIENT_ID}/grant"
    )

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.delete(
            url,
            auth=(
                settings.GITHUB_CLIENT_ID,
                settings.GITHUB_CLIENT_SECRET,
            ),
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json={"access_token": access_token},
        )

    if response.status_code != 204:
        response.raise_for_status()
        raise RuntimeError("GitHub authorization revocation failed.")
