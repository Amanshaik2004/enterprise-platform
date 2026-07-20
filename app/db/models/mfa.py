from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Text, func
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, DATETIME, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import UUIDMixin, Base, generate_uuid

if TYPE_CHECKING:
    from app.db.models.user import User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MFAMethod(str, enum.Enum):
    TOTP = "totp"
    SMS = "sms"
    EMAIL = "email"


class MFASecret(Base, UUIDMixin):
    __tablename__ = "mfa_secrets"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    secret: Mapped[str] = mapped_column(TEXT, nullable=False, comment="Encrypted TOTP secret")
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    method: Mapped[MFAMethod] = mapped_column(
        Enum(MFAMethod), default=MFAMethod.TOTP, nullable=False
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user: Mapped[User] = relationship(lazy="noload", back_populates="mfa_secrets")


class MFAChallenge(Base, UUIDMixin):
    __tablename__ = "mfa_challenges"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, comment="Hashed challenge code")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    user: Mapped[User] = relationship(lazy="noload", back_populates="mfa_challenges")


class MFABackupCode(Base, UUIDMixin):
    __tablename__ = "mfa_backup_codes"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, comment="Hashed backup code")
    used: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    user: Mapped[User] = relationship(lazy="noload", back_populates="mfa_backup_codes")
