from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    pass


class IntelligenceDashboard(Base):
    __tablename__ = "intelligence_dashboards"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    org_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_shared: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    widgets: Mapped[list["DashboardWidget"]] = relationship(
        lazy="noload", back_populates="dashboard", cascade="all, delete-orphan"
    )


class DashboardWidget(Base):
    __tablename__ = "dashboard_widgets"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    dashboard_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("intelligence_dashboards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    widget_type: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="chart/table/metric/list"
    )
    title: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    data_source: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    position_x: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    position_y: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    dashboard: Mapped["IntelligenceDashboard"] = relationship(lazy="noload", back_populates="widgets")


class KpiDefinition(Base):
    __tablename__ = "kpi_definitions"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    org_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    metric_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    calculation_method: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="count/sum/avg/min/max/formula"
    )
    data_source: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    filter_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    target_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="%/count/currency/etc"
    )
    frequency: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="realtime/daily/weekly/monthly/quarterly/yearly"
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    created_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    snapshots: Mapped[list["KpiSnapshot"]] = relationship(
        lazy="noload", back_populates="kpi_definition", cascade="all, delete-orphan"
    )
    alert_rules: Mapped[list["AlertRule"]] = relationship(
        lazy="noload", back_populates="kpi_definition"
    )


class KpiSnapshot(Base):
    __tablename__ = "kpi_snapshots"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    kpi_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("kpi_definitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    value: Mapped[float] = mapped_column(Float, nullable=False)
    target_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    period_start: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )

    kpi_definition: Mapped["KpiDefinition"] = relationship(lazy="noload", back_populates="snapshots")


class ReportDefinition(Base):
    __tablename__ = "report_definitions"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    org_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    report_type: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="tabular/chart/summary/export"
    )
    data_source: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    schedule_cron: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    schedule_enabled: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    recipients_email: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    format: Mapped[str] = mapped_column(
        VARCHAR(20), default="csv", nullable=False, comment="csv/xlsx/pdf"
    )
    created_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    executions: Mapped[list["ReportExecution"]] = relationship(
        lazy="noload", back_populates="report_definition", cascade="all, delete-orphan"
    )


class ReportExecution(Base):
    __tablename__ = "report_executions"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    report_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("report_definitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        VARCHAR(20), default="running", nullable=False, comment="running/completed/failed"
    )
    result_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    file_path: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )

    report_definition: Mapped["ReportDefinition"] = relationship(lazy="noload", back_populates="executions")


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    org_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    query_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cache_ttl_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    last_refreshed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    org_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    kpi_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("kpi_definitions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    data_source: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    condition: Mapped[str] = mapped_column(
        VARCHAR(20), nullable=False, comment="gt/lt/gte/lte/eq/neq"
    )
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    check_frequency: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="realtime/daily/hourly"
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    notify_channels: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    kpi_definition: Mapped["KpiDefinition | None"] = relationship(lazy="noload", back_populates="alert_rules")
    events: Mapped[list["AlertEvent"]] = relationship(
        lazy="noload", back_populates="alert_rule", cascade="all, delete-orphan"
    )


class AlertEvent(Base):
    __tablename__ = "alert_events"

    id: Mapped[str] = mapped_column(
        CHAR(36), primary_key=True, default=lambda: uuid.uuid4().hex
    )
    alert_rule_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("alert_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    triggered_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    message: Mapped[str] = mapped_column(TEXT, nullable=False)
    acknowledged: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    acknowledged_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), default=datetime.utcnow, nullable=False
    )

    alert_rule: Mapped["AlertRule"] = relationship(lazy="noload", back_populates="events")
