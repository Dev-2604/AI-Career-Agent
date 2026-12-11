
def register_and_login(client, email):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Preference Test User",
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


def create_preference(client, headers, target_role="AI Engineer"):
    return client.post(
        "/api/v1/job-preferences/",
        headers=headers,
        json={
            "target_role": target_role,
            "country": "United Arab Emirates",
            "city": "Dubai",
            "remote_type": "onsite",
            "employment_type": "full-time",
            "experience_level": "entry-level",
            "min_salary": 3000,
            "max_salary": 6000,
            "salary_currency": "AED",
        },
    )


def test_create_job_preference(client):
    headers = register_and_login(client, "pref_create@example.com")

    response = create_preference(client, headers)

    assert response.status_code == 201
    assert response.json()["target_role"] == "AI Engineer"
    assert response.json()["country"] == "United Arab Emirates"
    assert response.json()["min_salary"] == 3000


def test_list_job_preferences(client):
    headers = register_and_login(client, "pref_list@example.com")

    create_preference(client, headers, "AI Engineer")
    create_preference(client, headers, "Data Scientist")

    response = client.get(
        "/api/v1/job-preferences/",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_update_job_preference(client):
    headers = register_and_login(client, "pref_update@example.com")

    created = create_preference(client, headers)
    preference_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/job-preferences/{preference_id}",
        headers=headers,
        json={
            "target_role": "Generative AI Engineer",
            "max_salary": 8000,
        },
    )

    assert response.status_code == 200
    assert response.json()["target_role"] == "Generative AI Engineer"
    assert response.json()["max_salary"] == 8000


def test_delete_job_preference(client):
    headers = register_and_login(client, "pref_delete@example.com")

    created = create_preference(client, headers)
    preference_id = created.json()["id"]

    response = client.delete(
        f"/api/v1/job-preferences/{preference_id}",
        headers=headers,
    )

    assert response.status_code == 204

    listing = client.get(
        "/api/v1/job-preferences/",
        headers=headers,
    )

    assert listing.status_code == 200
    assert listing.json() == []


def test_reject_invalid_salary_range(client):
    headers = register_and_login(client, "pref_salary@example.com")

    response = client.post(
        "/api/v1/job-preferences/",
        headers=headers,
        json={
            "target_role": "AI Engineer",
            "min_salary": 9000,
            "max_salary": 3000,
        },
    )

    assert response.status_code == 422


def test_reject_negative_salary(client):
    headers = register_and_login(client, "pref_negative@example.com")

    response = client.post(
        "/api/v1/job-preferences/",
        headers=headers,
        json={
            "target_role": "AI Engineer",
            "min_salary": -100,
        },
    )

    assert response.status_code == 422


def test_reject_short_target_role(client):
    headers = register_and_login(client, "pref_role@example.com")

    response = client.post(
        "/api/v1/job-preferences/",
        headers=headers,
        json={"target_role": "A"},
    )

    assert response.status_code == 422


def test_update_rejects_invalid_resulting_salary_range(client):
    headers = register_and_login(client, "pref_update_salary@example.com")

    created = create_preference(client, headers)
    preference_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/job-preferences/{preference_id}",
        headers=headers,
        json={"min_salary": 7000},
    )

    assert response.status_code == 422


def test_user_cannot_update_another_users_preference(client):
    user_a = register_and_login(client, "owner_a@example.com")
    user_b = register_and_login(client, "owner_b@example.com")

    created = create_preference(client, user_a)
    preference_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/job-preferences/{preference_id}",
        headers=user_b,
        json={"target_role": "Unauthorized Update"},
    )

    assert response.status_code == 404

    original = client.get(
        "/api/v1/job-preferences/",
        headers=user_a,
    )

    assert original.json()[0]["target_role"] == "AI Engineer"


def test_user_cannot_delete_another_users_preference(client):
    user_a = register_and_login(client, "owner_c@example.com")
    user_b = register_and_login(client, "owner_d@example.com")

    created = create_preference(client, user_a)
    preference_id = created.json()["id"]

    response = client.delete(
        f"/api/v1/job-preferences/{preference_id}",
        headers=user_b,
    )

    assert response.status_code == 404

    original = client.get(
        "/api/v1/job-preferences/",
        headers=user_a,
    )

    assert len(original.json()) == 1


def test_job_preferences_require_authentication(client):
    response = client.get("/api/v1/job-preferences/")

    assert response.status_code == 401
