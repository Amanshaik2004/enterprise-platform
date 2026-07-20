from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class DocumentFolder(BaseModel, UUIDMixin):
    __tablename__ = "document_folders"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("document_folders.id", ondelete="SET NULL"), nullable=True
    )
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_shared: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)

    children: Mapped[list["DocumentFolder"]] = relationship(lazy="noload", back_populates="parent")
    parent: Mapped["DocumentFolder | None"] = relationship(lazy="noload", back_populates="children", remote_side="DocumentFolder.id")
    documents: Mapped[list["Document"]] = relationship(lazy="noload", back_populates="folder")


class Document(BaseModel, UUIDMixin):
    __tablename__ = "documents"

    folder_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("document_folders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    file_url: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    file_size: Mapped[int | None] = mapped_column(nullable=True)
    file_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    content_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    document_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    tags: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_archived: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)

    folder: Mapped["DocumentFolder | None"] = relationship(lazy="noload", back_populates="documents")
    versions: Mapped[list["DocumentVersion"]] = relationship(lazy="noload", back_populates="document", cascade="all, delete-orphan")
    shares: Mapped[list["DocumentShare"]] = relationship(lazy="noload", back_populates="document", cascade="all, delete-orphan")


class DocumentVersion(BaseModel, UUIDMixin):
    __tablename__ = "document_versions"

    document_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(nullable=False)
    file_url: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    file_size: Mapped[int | None] = mapped_column(nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    document: Mapped["Document"] = relationship(lazy="noload", back_populates="versions")


class DocumentShare(BaseModel, UUIDMixin):
    __tablename__ = "document_shares"

    document_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shared_with_type: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    shared_with_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    permission: Mapped[str] = mapped_column(VARCHAR(20), default="view", nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)

    document: Mapped["Document"] = relationship(lazy="noload", back_populates="shares")


__all__ = [
    "DocumentFolder",
    "Document",
    "DocumentVersion",
    "DocumentShare",
]
