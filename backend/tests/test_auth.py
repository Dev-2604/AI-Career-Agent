
import pytest


@pytest.fixture
def user_payload():
    return {
        "full_name": "Test Candidate",
        "email": "candidate@example.com",
        "password": "TestPassword123!",
    }


def register_user(client, payload):
    return client.post("/api/v1/auth/register", json=payload)


def test_register_user_success(client, user_payload):
    response = register_user(client, user_payload)

    assert response.status_code == 201

    data = response.json()
    assert data["email"] == user_payload["email"]
    assert data["full_name"] == user_payload["full_name"]
    assert data["is_active"] is True
    assert "password" not in data
    assert "password_hash" not in data


def test_register_duplicate_email(client, user_payload):
    first_response = register_user(client, user_payload)
    second_response = register_user(client, user_payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_login_success(client, user_payload):
    register_response = register_user(client, user_payload)
    assert register_response.status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": user_payload["email"],
            "password": user_payload["password"],
        },
    )

    assert response.status_code == 200

    data = response.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == user_payload["email"]


def test_login_wrong_password(client, user_payload):
    register_response = register_user(client, user_payload)
    assert register_response.status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": user_payload["email"],
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_get_current_user_success(client, user_payload):
    register_response = register_user(client, user_payload)
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": user_payload["email"],
            "password": user_payload["password"],
        },
    )

    token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == user_payload["email"]
    assert response.json()["full_name"] == user_payload["full_name"]


def test_get_current_user_invalid_token(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_register_invalid_email(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Candidate",
            "email": "not-an-email",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 422


def test_register_short_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Candidate",
            "email": "shortpass@example.com",
            "password": "123",
        },
    )

    assert response.status_code == 422
