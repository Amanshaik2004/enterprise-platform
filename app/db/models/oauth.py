from __future__ import annotations
from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, JSON, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class OAuth2Client(Base):
    __tablename__ = "oauth2_clients"

    id: Mapped[str] = mapped_column(CHAR(36), primary_key=True, default=lambda: uuid4().hex)
    user_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    client_secret_hash: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    client_name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    redirect_uris: Mapped[list] = mapped_column(JSON, nullable=False)
    allowed_grant_types: Mapped[list] = mapped_column(JSON, nullable=False)
    scopes: Mapped[list] = mapped_column(JSON, nullable=False)
    is_confidential: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    logo_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="oauth_clients")


class OAuth2AuthorizationCode(Base):
    __tablename__ = "oauth2_authorization_codes"

    id: Mapped[str] = mapped_column(CHAR(36), primary_key=True, default=lambda: uuid4().hex)
    code: Mapped[str] = mapped_column(VARCHAR(255), unique=True, nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scopes: Mapped[list] = mapped_column(JSON, nullable=False)
    redirect_uri: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    code_challenge: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    code_challenge_method: Mapped[str | None] = mapped_column(VARCHAR(10), nullable=True)
    used: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)


class OAuth2AccessToken(Base):
    __tablename__ = "oauth2_access_tokens"

    id: Mapped[str] = mapped_column(CHAR(36), primary_key=True, default=lambda: uuid4().hex)
    token: Mapped[str] = mapped_column(VARCHAR(255), unique=True, nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scopes: Mapped[list] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    refresh_tokens: Mapped[list["OAuth2RefreshToken"]] = relationship(back_populates="access_token")


class OAuth2RefreshToken(Base):
    __tablename__ = "oauth2_refresh_tokens"

    id: Mapped[str] = mapped_column(CHAR(36), primary_key=True, default=lambda: uuid4().hex)
    token: Mapped[str] = mapped_column(VARCHAR(255), unique=True, nullable=False, index=True)
    client_id: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    access_token_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("oauth2_access_tokens.id", ondelete="CASCADE"), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    access_token: Mapped["OAuth2AccessToken"] = relationship(back_populates="refresh_tokens")


class SocialAccount(Base):
    __tablename__ = "social_accounts"

    id: Mapped[str] = mapped_column(CHAR(36), primary_key=True, default=lambda: uuid4().hex)
    user_id: Mapped[str] = mapped_column(CHAR(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    provider_account_id: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    email: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    name: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="social_accounts")

    __table_args__ = (
        UniqueConstraint("provider", "provider_account_id", name="uq_social_account_provider"),
    )
