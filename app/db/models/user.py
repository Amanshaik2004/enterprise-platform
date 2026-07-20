from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TINYINT, TEXT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import (
    UUIDMixin,
    TimestampMixin,
    SoftDeleteMixin,
    AuditMixin,
    VersionMixin,
    Base,
    BaseModel,
    generate_uuid,
)

if TYPE_CHECKING:
    from app.db.models.api_key import ApiKey


class Role(Base, UUIDMixin, TimestampMixin, AuditMixin):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    is_system_role: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    priority: Mapped[int] = mapped_column(default=0, nullable=False)

    users: Mapped[list["UserRole"]] = relationship(lazy="noload", back_populates="role")
    permissions: Mapped[list["Permission"]] = relationship(lazy="noload", 
        secondary="role_permissions", back_populates="roles"
    )


class Permission(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "permissions"

    resource: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    action: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    roles: Mapped[list[Role]] = relationship(lazy="noload", 
        secondary="role_permissions", back_populates="permissions"
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"

    role_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )
    permission_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True
    )


class User(BaseModel, UUIDMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(VARCHAR(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    first_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    last_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    phone: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_locked: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    login_attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_ip: Mapped[str | None] = mapped_column(VARCHAR(45), nullable=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    locale: Mapped[str] = mapped_column(VARCHAR(10), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(VARCHAR(50), default="UTC", nullable=False)

    roles: Mapped[list["UserRole"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    sessions: Mapped[list["UserSession"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    oauth_clients: Mapped[list["OAuth2Client"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    social_accounts: Mapped[list["SocialAccount"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    mfa_secrets: Mapped[list["MFASecret"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    mfa_challenges: Mapped[list["MFAChallenge"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    mfa_backup_codes: Mapped[list["MFABackupCode"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")
    api_keys: Mapped[list["ApiKey"]] = relationship(lazy="noload", back_populates="user", cascade="all, delete-orphan")


class UserRole(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_roles"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(lazy="noload", back_populates="roles")
    role: Mapped[Role] = relationship(lazy="noload", back_populates="users")


class UserSession(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_sessions"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    access_token: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    refresh_token: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(VARCHAR(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    device_id: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    device_type: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("(NOW() + INTERVAL 7 DAY)"))
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped[User] = relationship(lazy="noload", back_populates="sessions")
