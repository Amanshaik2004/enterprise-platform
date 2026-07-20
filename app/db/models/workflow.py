from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, DATETIME, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class Workflow(BaseModel, UUIDMixin):
    __tablename__ = "workflows"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    slug: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    category: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True, index=True)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_published: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timeout_seconds: Mapped[int | None] = mapped_column(default=3600, nullable=True)
    retry_on_failure: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    max_retries: Mapped[int] = mapped_column(default=3, nullable=False)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)

    steps: Mapped[list["WorkflowStep"]] = relationship(lazy="noload", 
        back_populates="workflow", cascade="all, delete-orphan"
    )
    instances: Mapped[list["WorkflowInstance"]] = relationship(lazy="noload", 
        back_populates="workflow", cascade="all, delete-orphan"
    )


class WorkflowStep(BaseModel, UUIDMixin):
    __tablename__ = "workflow_steps"

    workflow_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    step_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    order: Mapped[int] = mapped_column(default=0, nullable=False)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    input_mapping: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_mapping: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    condition_expression: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    timeout_seconds: Mapped[int | None] = mapped_column(default=300, nullable=True)
    retry_on_failure: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    max_retries: Mapped[int] = mapped_column(default=3, nullable=False)

    workflow: Mapped[Workflow] = relationship(lazy="noload", back_populates="steps")


class WorkflowInstance(BaseModel, UUIDMixin):
    __tablename__ = "workflow_instances"

    workflow_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="pending", nullable=False, index=True
    )
    current_step: Mapped[int] = mapped_column(default=0, nullable=False)
    input_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    triggered_by: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True, index=True)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)

    workflow: Mapped[Workflow] = relationship(lazy="noload", back_populates="instances")
