from __future__ import annotations

import base64
import secrets
from datetime import datetime, timezone
from io import BytesIO

import pyotp
import qrcode
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config.settings import get_settings
from app.core.security import decrypt_data, encrypt_data, hash_password, verify_password
from app.db.models.mfa import MFABackupCode, MFASecret, MFAMethod


class MFAService:

    async def generate_secret(
        self, db: AsyncSession, user_id: str, email: str
    ) -> dict:
        settings = get_settings()

        secret_key = pyotp.random_base32()
        encrypted_secret = encrypt_data(secret_key)

        totp = pyotp.TOTP(secret_key)
        otpauth_url = totp.provisioning_uri(name=email, issuer_name=settings.app_name)

        qr = qrcode.make(otpauth_url)
        buffer = BytesIO()
        qr.save(buffer, format="PNG")
        qr_code = base64.b64encode(buffer.getvalue()).decode()

        existing = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
            )
        )
        for sec in existing.scalars().all():
            sec.is_active = False

        secret_record = MFASecret(
            user_id=user_id,
            secret=encrypted_secret,
            method=MFAMethod.TOTP,
        )
        db.add(secret_record)
        await db.flush()

        return {
            "id": secret_record.id,
            "otpauth_url": otpauth_url,
            "qr_code": qr_code,
        }

    async def verify_code(self, db: AsyncSession, user_id: str, code: str) -> bool:
        result = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
            ).order_by(MFASecret.created_at.desc())
        )
        secret_record = result.scalar_one_or_none()
        if not secret_record:
            return False

        decrypted_secret = decrypt_data(secret_record.secret)
        totp = pyotp.TOTP(decrypted_secret)
        return totp.verify(code)

    async def generate_backup_codes(
        self, db: AsyncSession, user_id: str
    ) -> list[str]:
        await db.execute(
            delete(MFABackupCode).where(MFABackupCode.user_id == user_id)
        )

        codes: list[str] = []
        for _ in range(8):
            code = secrets.token_hex(4).upper()
            codes.append(code)
            backup_code = MFABackupCode(
                user_id=user_id,
                code=hash_password(code),
            )
            db.add(backup_code)

        await db.flush()
        return codes

    async def verify_backup_code(
        self, db: AsyncSession, user_id: str, code: str
    ) -> bool:
        result = await db.execute(
            select(MFABackupCode).where(
                MFABackupCode.user_id == user_id,
                MFABackupCode.used == False,
            )
        )
        backup_codes = result.scalars().all()
        for backup_code in backup_codes:
            if verify_password(code, backup_code.code):
                backup_code.used = True
                await db.flush()
                return True
        return False

    async def enable_mfa(self, db: AsyncSession, user_id: str) -> None:
        result = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
            )
        )
        secret_record = result.scalar_one_or_none()
        if secret_record:
            secret_record.is_active = True
            secret_record.verified_at = datetime.now(timezone.utc)
            await db.flush()

    async def disable_mfa(self, db: AsyncSession, user_id: str) -> None:
        result = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
            )
        )
        for sec in result.scalars().all():
            sec.is_active = False
            sec.verified_at = None

        await db.execute(
            delete(MFABackupCode).where(MFABackupCode.user_id == user_id)
        )
        await db.flush()

    async def requires_mfa(self, db: AsyncSession, user_id: str) -> bool:
        result = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
                MFASecret.verified_at.is_not(None),
            )
        )
        return result.scalar_one_or_none() is not None

    async def get_status(
        self, db: AsyncSession, user_id: str
    ) -> dict:
        result = await db.execute(
            select(MFASecret).where(
                MFASecret.user_id == user_id,
                MFASecret.is_active == True,
            ).order_by(MFASecret.created_at.desc())
        )
        secret_record = result.scalar_one_or_none()
        if not secret_record:
            return {"enabled": False, "method": "totp", "verified_at": None}
        return {
            "enabled": secret_record.verified_at is not None,
            "method": secret_record.method.value,
            "verified_at": secret_record.verified_at,
        }


mfa_service = MFAService()
