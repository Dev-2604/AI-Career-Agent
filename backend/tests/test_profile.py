
def register_and_login(client, email="profile_test@example.com"):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Profile Test User",
            "email": email,
            "password": "SecurePass123!",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePass123!",
        },
    )

    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_get_profile_success(client):
    headers = register_and_login(client)

    response = client.get("/api/v1/profile/me", headers=headers)

    assert response.status_code == 200
    assert response.json()["full_name"] == "Profile Test User"


def test_update_profile_success(client):
    headers = register_and_login(client)

    response = client.patch(
        "/api/v1/profile/me",
        headers=headers,
        json={
            "headline": "Entry-Level AI Engineer",
            "summary": "Interested in machine learning and Generative AI.",
            "skills": ["Python", "FastAPI", "Machine Learning"],
            "experience_level": "Fresher",
            "total_experience_months": 0,
            "preferred_roles": ["AI Engineer", "ML Engineer"],
        },
    )

    assert response.status_code == 200

    data = response.json()
    assert data["headline"] == "Entry-Level AI Engineer"
    assert "Python" in data["skills"]
    assert data["experience_level"] == "Fresher"


def test_update_profile_full_name(client):
    headers = register_and_login(client)

    response = client.patch(
        "/api/v1/profile/me",
        headers=headers,
        json={"full_name": "Updated Candidate"},
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Candidate"


def test_update_profile_invalid_short_name(client):
    headers = register_and_login(client)

    response = client.patch(
        "/api/v1/profile/me",
        headers=headers,
        json={"full_name": "A"},
    )

    assert response.status_code == 422


def test_update_profile_negative_experience(client):
    headers = register_and_login(client)

    response = client.patch(
        "/api/v1/profile/me",
        headers=headers,
        json={"total_experience_months": -1},
    )

    assert response.status_code == 422


def test_profile_requires_authentication(client):
    response = client.get("/api/v1/profile/me")

    assert response.status_code == 401
