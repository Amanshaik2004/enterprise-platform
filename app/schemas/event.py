from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class WebhookEndpointCreate(BaseModel):
    organization_id: str | None = None
    name: str
    url: str
    events: list[str]
    is_active: bool = True
    headers: dict[str, str] | None = None
    retry_count: int = 3
    timeout_seconds: int = 10


class WebhookEndpointUpdate(BaseModel):
    name: str | None = None
    url: str | None = None
    events: list[str] | None = None
    is_active: bool | None = None
    headers: dict[str, str] | None = None
    retry_count: int | None = None
    timeout_seconds: int | None = None


class WebhookEndpointResponse(BaseModel):
    id: str
    org_id: str | None = None
    name: str
    url: str
    events: list[str]
    is_active: bool
    headers: dict[str, str] | None = None
    retry_count: int
    timeout_seconds: int
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class WebhookEndpointCreatedResponse(BaseModel):
    id: str
    org_id: str | None = None
    name: str
    url: str
    secret: str
    events: list[str]
    is_active: bool
    headers: dict[str, str] | None = None
    retry_count: int
    timeout_seconds: int
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class WebhookDeliveryResponse(BaseModel):
    id: str
    webhook_id: str
    event_type: str
    status: str
    attempt_number: int
    response_status_code: int | None = None
    response_body: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None
    delivered_at: datetime | None = None
    created_at: datetime


class WebhookDeliveryStats(BaseModel):
    total: int = 0
    delivered: int = 0
    failed: int = 0
    pending: int = 0
    retrying: int = 0
    success_rate: float = 0.0


class EventLogResponse(BaseModel):
    id: str
    org_id: str | None = None
    event_type: str
    actor_id: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    action: str | None = None
    changes: dict | None = None
    metadata_json: dict | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    severity: str
    created_at: datetime


class EventLogListResponse(BaseModel):
    items: list[EventLogResponse]
    total: int
    page: int
    size: int


class EventLogFilter(BaseModel):
    event_type: str | None = None
    actor_id: str | None = None
    resource_type: str | None = None
    severity: str | None = None
    from_date: datetime | None = None
    to_date: datetime | None = None
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)


class EventStatsResponse(BaseModel):
    total_events: int = 0
    by_type: dict[str, int] = {}
    by_severity: dict[str, int] = {}


class ScheduledTaskCreate(BaseModel):
    name: str
    task_type: str
    config: dict = {}
    cron_expression: str
    is_active: bool = True
    max_retries: int = 3
    retry_delay_seconds: int = 300
    organization_id: str | None = None


class ScheduledTaskUpdate(BaseModel):
    name: str | None = None
    task_type: str | None = None
    config: dict | None = None
    cron_expression: str | None = None
    is_active: bool | None = None
    max_retries: int | None = None
    retry_delay_seconds: int | None = None


class ScheduledTaskResponse(BaseModel):
    id: str
    name: str
    task_type: str
    config: dict
    cron_expression: str
    is_active: bool
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    max_retries: int
    retry_delay_seconds: int
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class TaskExecutionResponse(BaseModel):
    id: str
    task_id: str
    status: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: dict | None = None
    error_message: str | None = None
    created_at: datetime
