import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config.settings import get_settings

settings = get_settings()

pwd_context = CryptContext(
    schemes=[settings.security_password_scheme],
    deprecated="auto",
    bcrypt__rounds=settings.security_bcrypt_rounds,
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    subject: str | dict[str, Any],
    expires_delta: timedelta | None = None,
    additional_claims: dict[str, Any] | None = None,
) -> str:
    if isinstance(subject, dict):
        claims = subject.copy()
    else:
        claims = {"sub": subject}

    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        or timedelta(minutes=settings.security_jwt_access_token_expire_minutes)
    )

    claims.update(
        {
            "iss": settings.app_name,
            "iat": now,
            "exp": expire,
            "jti": str(uuid.uuid4()),
        }
    )

    if additional_claims:
        claims.update(additional_claims)

    return jwt.encode(
        claims,
        settings.app_secret_key,
        algorithm=settings.security_jwt_algorithm,
    )


def create_refresh_token(subject: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.security_jwt_refresh_token_expire_days)

    claims = {
        "sub": subject,
        "iss": settings.app_name,
        "iat": now,
        "exp": expire,
        "jti": str(uuid.uuid4()),
        "type": settings.security_refresh_token_type,
    }

    return jwt.encode(
        claims,
        settings.app_secret_key,
        algorithm=settings.security_jwt_algorithm,
    )


def decode_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.app_secret_key,
            algorithms=[settings.security_jwt_algorithm],
        )
        return payload
    except JWTError as e:
        raise ValueError(settings.auth_error_invalid_token.format(details=str(e)))


def encrypt_data(data: str) -> str:
    if not settings.security_encryption_key:
        key = Fernet.generate_key()
        settings.security_encryption_key = key.decode()
    fernet = Fernet(
        settings.security_encryption_key.encode()
        if isinstance(settings.security_encryption_key, str)
        else settings.security_encryption_key
    )
    return fernet.encrypt(data.encode()).decode()


def decrypt_data(encrypted_data: str) -> str:
    if not settings.security_encryption_key:
        raise ValueError("Encryption key not configured")
    fernet = Fernet(
        settings.security_encryption_key.encode()
        if isinstance(settings.security_encryption_key, str)
        else settings.security_encryption_key
    )
    return fernet.decrypt(encrypted_data.encode()).decode()
