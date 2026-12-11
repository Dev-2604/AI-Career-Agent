
import pytest

from cryptography.fernet import Fernet

from app.services import github_token_service


@pytest.fixture
def test_fernet(monkeypatch):
    key = Fernet.generate_key()
    fernet = Fernet(key)

    monkeypatch.setattr(
        github_token_service,
        "get_fernet",
        lambda: fernet,
    )

    return fernet


def test_encrypt_and_decrypt_github_token(test_fernet):
    original_token = "github-access-token-example"

    encrypted = github_token_service.encrypt_github_token(
        original_token
    )

    decrypted = github_token_service.decrypt_github_token(
        encrypted
    )

    assert encrypted != original_token
    assert decrypted == original_token


def test_encrypted_token_is_not_plain_text(test_fernet):
    original_token = "secret-github-token"

    encrypted = github_token_service.encrypt_github_token(
        original_token
    )

    assert original_token not in encrypted


def test_encrypt_empty_token_raises_error():
    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):
        github_token_service.encrypt_github_token("")


def test_decrypt_empty_token_raises_error():
    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):
        github_token_service.decrypt_github_token("")


def test_decrypt_invalid_token_raises_error(test_fernet):
    with pytest.raises(
        ValueError,
        match="Unable to decrypt",
    ):
        github_token_service.decrypt_github_token(
            "invalid-encrypted-token"
        )



def test_decrypt_token_with_wrong_key_raises_error(monkeypatch):
    original_fernet = Fernet(Fernet.generate_key())
    wrong_fernet = Fernet(Fernet.generate_key())

    encrypted = original_fernet.encrypt(
        b"github-secret"
    ).decode()

    monkeypatch.setattr(
        github_token_service,
        "get_fernet",
        lambda: wrong_fernet,
    )

    with pytest.raises(
        ValueError,
        match="Unable to decrypt",
    ):
        github_token_service.decrypt_github_token(encrypted)
