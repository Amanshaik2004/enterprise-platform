from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class Dashboard(BaseModel, UUIDMixin):
    __tablename__ = "dashboards"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    slug: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    layout: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_public: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_default: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    owner_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)

    reports: Mapped[list["Report"]] = relationship(lazy="noload", 
        back_populates="dashboard", cascade="all, delete-orphan"
    )


class Report(BaseModel, UUIDMixin):
    __tablename__ = "reports"

    dashboard_id: Mapped[str | None] = mapped_column(
        VARCHAR(36), ForeignKey("dashboards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    report_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    source: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    query_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    visualization_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    schedule_cron: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    last_run_at: Mapped[str | None] = mapped_column(VARCHAR(30), nullable=True)
    last_run_status: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    is_auto_refresh: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    refresh_interval_seconds: Mapped[int | None] = mapped_column(default=300, nullable=True)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)

    dashboard: Mapped[Dashboard | None] = relationship(lazy="noload", back_populates="reports")
