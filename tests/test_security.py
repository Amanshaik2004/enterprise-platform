import pytest
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_token,
    encrypt_data,
    decrypt_data,
)


def test_password_hashing():
    password = "TestPassword@123"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong_password", hashed)


def test_jwt_token_creation_and_verification():
    subject = "user-123"
    token = create_access_token(subject=subject)
    payload = decode_token(token)
    assert payload["sub"] == subject
    assert "exp" in payload
    assert "iat" in payload
    assert "jti" in payload


def test_jwt_token_with_claims():
    claims = {"user_id": "u-123", "role": "admin"}
    token = create_access_token(subject="user-123", additional_claims=claims)
    payload = decode_token(token)
    assert payload["user_id"] == "u-123"
    assert payload["role"] == "admin"


def test_encryption_decryption():
    data = "sensitive-data-123"
    encrypted = encrypt_data(data)
    assert encrypted != data
    decrypted = decrypt_data(encrypted)
    assert decrypted == data


def test_password_validation():
    from app.schemas.user import UserCreate

    valid_user = UserCreate(
        email="test@example.com",
        username="testuser",
        password="ValidPass@123",
        first_name="Test",
        last_name="User",
    )
    assert valid_user.password == "ValidPass@123"

    with pytest.raises(ValueError):
        UserCreate(
            email="test@example.com",
            username="testuser",
            password="weak",
            first_name="Test",
            last_name="User",
        )
