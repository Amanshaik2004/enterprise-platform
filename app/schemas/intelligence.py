from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class WidgetBase(BaseModel):
    widget_type: str = Field(..., pattern=r"^(chart|table|metric|list)$")
    title: str
    data_source: str
    config: dict[str, Any] | None = None
    position_x: int = 0
    position_y: int = 0
    width: int = 2
    height: int = 2


class WidgetCreate(WidgetBase):
    pass


class WidgetUpdate(BaseModel):
    widget_type: str | None = None
    title: str | None = None
    data_source: str | None = None
    config: dict[str, Any] | None = None
    position_x: int | None = None
    position_y: int | None = None
    width: int | None = None
    height: int | None = None


class WidgetResponse(WidgetBase):
    id: str
    dashboard_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WidgetReorderRequest(BaseModel):
    widget_id: str
    position_x: int
    position_y: int


class DashboardBase(BaseModel):
    name: str
    description: str | None = None
    config: dict[str, Any] | None = None
    is_shared: bool = False


class DashboardCreate(DashboardBase):
    organization_id: str = ""


class DashboardUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    config: dict[str, Any] | None = None
    is_shared: bool | None = None


class DashboardResponse(DashboardBase):
    id: str
    org_id: str
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime
    widgets: list[WidgetResponse] = []

    model_config = {"from_attributes": True}


class DashboardSummary(BaseModel):
    id: str
    name: str
    widget_count: int = 0
    is_shared: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}


class KpiDefinitionBase(BaseModel):
    name: str
    description: str | None = None
    metric_name: str
    calculation_method: str = Field(..., pattern=r"^(count|sum|avg|min|max|formula)$")
    data_source: str
    filter_config: dict[str, Any] | None = None
    target_value: float | None = None
    unit: str
    frequency: str = Field(..., pattern=r"^(realtime|daily|weekly|monthly|quarterly|yearly)$")
    is_active: bool = True


class KpiDefinitionCreate(KpiDefinitionBase):
    organization_id: str | None = None


class KpiDefinitionUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    metric_name: str | None = None
    calculation_method: str | None = None
    data_source: str | None = None
    filter_config: dict[str, Any] | None = None
    target_value: float | None = None
    unit: str | None = None
    frequency: str | None = None
    is_active: bool | None = None


class KpiDefinitionResponse(KpiDefinitionBase):
    id: str
    org_id: str
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class KpiSummary(BaseModel):
    id: str
    name: str
    current_value: float | None = None
    target_value: float | None = None
    unit: str
    trend: str = "flat"

    model_config = {"from_attributes": True}


class KpiSnapshotResponse(BaseModel):
    id: str
    kpi_id: str
    value: float
    target_value: float | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportDefinitionBase(BaseModel):
    name: str
    description: str | None = None
    report_type: str = Field(..., pattern=r"^(tabular|chart|summary|export)$")
    data_source: str
    config: dict[str, Any] | None = None
    schedule_cron: str | None = None
    schedule_enabled: bool = False
    recipients_email: list[str] | None = None
    format: str = "csv"


class ReportDefinitionCreate(ReportDefinitionBase):
    organization_id: str = ""


class ReportDefinitionUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    report_type: str | None = None
    data_source: str | None = None
    config: dict[str, Any] | None = None
    schedule_cron: str | None = None
    schedule_enabled: bool | None = None
    recipients_email: list[str] | None = None
    format: str | None = None


class ReportDefinitionResponse(ReportDefinitionBase):
    id: str
    org_id: str
    last_run_at: datetime | None = None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportExecutionResponse(BaseModel):
    id: str
    report_id: str
    status: str
    result_summary: dict[str, Any] | None = None
    file_path: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetBase(BaseModel):
    name: str
    description: str | None = None
    query_config: dict[str, Any] | None = None
    cache_ttl_seconds: int = 300


class DatasetCreate(DatasetBase):
    organization_id: str = ""


class DatasetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    query_config: dict[str, Any] | None = None
    cache_ttl_seconds: int | None = None


class DatasetResponse(DatasetBase):
    id: str
    org_id: str
    last_refreshed_at: datetime | None = None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertRuleBase(BaseModel):
    name: str
    description: str | None = None
    kpi_id: str | None = None
    data_source: str
    condition: str = Field(..., pattern=r"^(gt|lt|gte|lte|eq|neq)$")
    threshold: float
    check_frequency: str
    is_active: bool = True
    notify_channels: dict[str, Any] | None = None


class AlertRuleCreate(AlertRuleBase):
    organization_id: str | None = None


class AlertRuleUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    kpi_id: str | None = None
    data_source: str | None = None
    condition: str | None = None
    threshold: float | None = None
    check_frequency: str | None = None
    is_active: bool | None = None
    notify_channels: dict[str, Any] | None = None


class AlertRuleResponse(AlertRuleBase):
    id: str
    org_id: str
    last_triggered_at: datetime | None = None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlertEventResponse(BaseModel):
    id: str
    alert_rule_id: str
    triggered_value: float
    threshold_value: float
    message: str
    acknowledged: bool
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class KpiDashboardRequest(BaseModel):
    kpi_ids: list[str] = Field(default_factory=list)


class KpiDashboardResponse(BaseModel):
    kpis: list[KpiSummary] = []
