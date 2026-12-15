
def register_and_login(client, email="candidate_intelligence@example.com"):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Candidate Intelligence Test User",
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


def test_candidate_intelligence_requires_authentication(client):
    response = client.get("/api/v1/candidate-intelligence/")

    assert response.status_code == 401


def test_candidate_intelligence_returns_expected_structure(client):
    headers = register_and_login(client)

    response = client.get(
        "/api/v1/candidate-intelligence/",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert "profile" in data
    assert "active_preferences" in data
    assert "resume" in data
    assert "github" in data
    assert "completeness" in data
    assert "generated_at" in data

    assert isinstance(data["active_preferences"], list)
    assert isinstance(data["github"]["repositories"], list)
    assert isinstance(data["completeness"], dict)



def test_candidate_intelligence_handles_new_candidate(client):
    headers = register_and_login(
        client,
        email="candidate_empty@example.com",
    )

    response = client.get(
        "/api/v1/candidate-intelligence/",
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    # Registration automatically creates a basic candidate profile.
    assert data["profile"] is not None
    assert data["profile"]["full_name"] == "Candidate Intelligence Test User"
    assert data["profile"]["skills"] == []

    # A new candidate has no uploaded resume or connected GitHub account.
    assert data["resume"] is None
    assert data["github"]["connected"] is False
    assert data["github"]["repository_count"] == 0

    assert data["completeness"]["profile_exists"] is True
    assert data["completeness"]["has_resume"] is False



def test_candidate_intelligence_is_isolated_between_users(client):
    headers_a = register_and_login(
        client,
        email="candidate_a@example.com",
    )

    headers_b = register_and_login(
        client,
        email="candidate_b@example.com",
    )

    # Add private candidate information to User A.
    update_response = client.patch(
        "/api/v1/profile/me",
        headers=headers_a,
        json={
            "headline": "Private AI Engineer Profile",
            "skills": ["PrivateSkillA", "PrivateSkillB"],
        },
    )

    assert update_response.status_code == 200

    # User A must receive their own information.
    response_a = client.get(
        "/api/v1/candidate-intelligence/",
        headers=headers_a,
    )

    assert response_a.status_code == 200
    assert response_a.json()["profile"]["headline"] == "Private AI Engineer Profile"

    # User B must not receive User A's information.
    response_b = client.get(
        "/api/v1/candidate-intelligence/",
        headers=headers_b,
    )

    assert response_b.status_code == 200

    profile_b = response_b.json()["profile"]

    assert profile_b["full_name"] == "Candidate Intelligence Test User"
    assert profile_b["headline"] is None
    assert "PrivateSkillA" not in profile_b["skills"]
    assert "PrivateSkillB" not in profile_b["skills"]
