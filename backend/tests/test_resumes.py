
import io

import pytest
from docx import Document

from app.core.config import settings


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def register_and_login(client, email):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Resume Test User",
            "email": email,
            "password": "SecurePass123!",
        },
    )
    assert registration.status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePass123!",
        },
    )
    assert response.status_code == 200

    return {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


def create_docx(readable=True):
    """Generate a real DOCX file in memory."""

    document = Document()

    if readable:
        document.add_heading("Resume", level=1)
        document.add_paragraph("Python Developer")
        document.add_paragraph("Skills: Python, FastAPI, Machine Learning")

        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Education"
        table.rows[0].cells[1].text = "B.Tech AIML"

    buffer = io.BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def upload_docx(client, headers, filename="resume.docx", readable=True):
    return client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={
            "file": (
                filename,
                create_docx(readable),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )


# --------------------------------------------------
# Test storage isolation
# --------------------------------------------------

@pytest.fixture(autouse=True)
def temporary_resume_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "RESUME_STORAGE_DIR",
        str(tmp_path),
    )


# --------------------------------------------------
# Upload tests
# --------------------------------------------------

def test_upload_docx_success(client, tmp_path):
    headers = register_and_login(
        client,
        "resume_upload@example.com",
    )

    response = upload_docx(client, headers)

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "resume.docx"
    assert data["file_type"] == "docx"
    assert data["is_default"] is False
    assert data["version"] == 1
    assert "id" in data

    stored_files = list(tmp_path.rglob("*.docx"))
    assert len(stored_files) == 1
    assert stored_files[0].exists()


def test_upload_unsupported_file_type(client):
    headers = register_and_login(
        client,
        "resume_unsupported@example.com",
    )

    response = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={
            "file": (
                "resume.txt",
                b"This is a text file",
                "text/plain",
            )
        },
    )

    assert response.status_code == 415


def test_upload_empty_file(client):
    headers = register_and_login(
        client,
        "resume_empty@example.com",
    )

    response = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={
            "file": (
                "resume.docx",
                b"",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 400


def test_upload_corrupted_docx(client):
    headers = register_and_login(
        client,
        "resume_corrupt@example.com",
    )

    response = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={
            "file": (
                "corrupted.docx",
                b"Not a valid DOCX archive",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 400


def test_upload_invalid_pdf_signature(client):
    headers = register_and_login(
        client,
        "resume_invalid_pdf@example.com",
    )

    response = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={
            "file": (
                "resume.pdf",
                b"This is not a PDF document",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_upload_docx_without_readable_text(client, tmp_path):
    headers = register_and_login(
        client,
        "resume_no_text@example.com",
    )

    response = upload_docx(
        client,
        headers,
        readable=False,
    )

    assert response.status_code == 422

    # Failed uploads should not leave stored files behind.
    stored_files = [
        path for path in tmp_path.rglob("*")
        if path.is_file()
    ]

    assert stored_files == []


def test_upload_file_exceeding_size_limit(client, monkeypatch):
    headers = register_and_login(
        client,
        "resume_large@example.com",
    )

    monkeypatch.setattr(
        settings,
        "MAX_RESUME_SIZE_MB",
        0,
    )

    response = upload_docx(client, headers)

    assert response.status_code == 413


# --------------------------------------------------
# Resume listing tests
# --------------------------------------------------

def test_list_resumes_empty(client):
    headers = register_and_login(
        client,
        "resume_list_empty@example.com",
    )

    response = client.get(
        "/api/v1/resumes/",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_list_user_resumes(client):
    headers = register_and_login(
        client,
        "resume_list@example.com",
    )

    first = upload_docx(
        client,
        headers,
        "resume_one.docx",
    )
    second = upload_docx(
        client,
        headers,
        "resume_two.docx",
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(
        "/api/v1/resumes/",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


# --------------------------------------------------
# Default resume tests
# --------------------------------------------------

def test_set_default_resume(client):
    headers = register_and_login(
        client,
        "resume_default@example.com",
    )

    uploaded = upload_docx(client, headers)
    assert uploaded.status_code == 201

    resume_id = uploaded.json()["id"]

    response = client.patch(
        f"/api/v1/resumes/{resume_id}/default",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_switch_default_resume(client):
    headers = register_and_login(
        client,
        "resume_switch_default@example.com",
    )

    first = upload_docx(
        client,
        headers,
        "first.docx",
    )
    second = upload_docx(
        client,
        headers,
        "second.docx",
    )

    first_id = first.json()["id"]
    second_id = second.json()["id"]

    first_default = client.patch(
        f"/api/v1/resumes/{first_id}/default",
        headers=headers,
    )
    assert first_default.status_code == 200

    second_default = client.patch(
        f"/api/v1/resumes/{second_id}/default",
        headers=headers,
    )
    assert second_default.status_code == 200

    listing = client.get(
        "/api/v1/resumes/",
        headers=headers,
    )

    resumes = listing.json()

    assert len(resumes) == 2

    defaults = [
        resume for resume in resumes
        if resume["is_default"]
    ]

    assert len(defaults) == 1
    assert defaults[0]["id"] == second_id


def test_set_default_nonexistent_resume(client):
    from uuid import uuid4

    headers = register_and_login(
        client,
        "resume_missing_default@example.com",
    )

    response = client.patch(
        f"/api/v1/resumes/{uuid4()}/default",
        headers=headers,
    )

    assert response.status_code == 404


# --------------------------------------------------
# Delete tests
# --------------------------------------------------

def test_delete_resume_success(client, tmp_path):
    headers = register_and_login(
        client,
        "resume_delete@example.com",
    )

    uploaded = upload_docx(client, headers)
    assert uploaded.status_code == 201

    resume_id = uploaded.json()["id"]

    stored_files_before = list(tmp_path.rglob("*.docx"))
    assert len(stored_files_before) == 1

    response = client.delete(
        f"/api/v1/resumes/{resume_id}",
        headers=headers,
    )

    assert response.status_code == 204

    listing = client.get(
        "/api/v1/resumes/",
        headers=headers,
    )

    assert listing.status_code == 200
    assert listing.json() == []

    stored_files_after = list(tmp_path.rglob("*.docx"))
    assert stored_files_after == []


def test_delete_nonexistent_resume(client):
    from uuid import uuid4

    headers = register_and_login(
        client,
        "resume_delete_missing@example.com",
    )

    response = client.delete(
        f"/api/v1/resumes/{uuid4()}",
        headers=headers,
    )

    assert response.status_code == 404


# --------------------------------------------------
# Multi-user isolation tests
# --------------------------------------------------

def test_user_cannot_set_another_users_resume_as_default(client):
    user_a = register_and_login(
        client,
        "resume_owner_a@example.com",
    )

    user_b = register_and_login(
        client,
        "resume_owner_b@example.com",
    )

    uploaded = upload_docx(client, user_a)
    resume_id = uploaded.json()["id"]

    response = client.patch(
        f"/api/v1/resumes/{resume_id}/default",
        headers=user_b,
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_resume(client):
    user_a = register_and_login(
        client,
        "resume_owner_c@example.com",
    )

    user_b = register_and_login(
        client,
        "resume_owner_d@example.com",
    )

    uploaded = upload_docx(client, user_a)
    resume_id = uploaded.json()["id"]

    response = client.delete(
        f"/api/v1/resumes/{resume_id}",
        headers=user_b,
    )

    assert response.status_code == 404

    original = client.get(
        "/api/v1/resumes/",
        headers=user_a,
    )

    assert len(original.json()) == 1


def test_users_only_see_their_own_resumes(client):
    user_a = register_and_login(
        client,
        "resume_visibility_a@example.com",
    )

    user_b = register_and_login(
        client,
        "resume_visibility_b@example.com",
    )

    upload_docx(client, user_a)
    upload_docx(client, user_b)

    response_a = client.get(
        "/api/v1/resumes/",
        headers=user_a,
    )

    response_b = client.get(
        "/api/v1/resumes/",
        headers=user_b,
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    assert len(response_a.json()) == 1
    assert len(response_b.json()) == 1

    assert (
        response_a.json()[0]["id"]
        != response_b.json()[0]["id"]
    )


# --------------------------------------------------
# Authentication tests
# --------------------------------------------------

def test_list_resumes_requires_authentication(client):
    response = client.get("/api/v1/resumes/")
    assert response.status_code == 401


def test_upload_resume_requires_authentication(client):
    response = client.post(
        "/api/v1/resumes/upload",
        files={
            "file": (
                "resume.docx",
                create_docx(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 401


def test_set_default_resume_requires_authentication(client):
    from uuid import uuid4

    response = client.patch(
        f"/api/v1/resumes/{uuid4()}/default",
    )

    assert response.status_code == 401


def test_delete_resume_requires_authentication(client):
    from uuid import uuid4

    response = client.delete(
        f"/api/v1/resumes/{uuid4()}",
    )

    assert response.status_code == 401
