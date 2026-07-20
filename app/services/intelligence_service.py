from __future__ import annotations

import csv
import io
import logging
import os
import random
import uuid
from datetime import datetime, timedelta
from typing import Any

from fastapi import UploadFile
from sqlalchemy import select, func, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import cache_service
from app.core.exceptions import NotFoundError
from app.db.models.intelligence import (
    IntelligenceDashboard as Dashboard, DashboardWidget,
    KpiDefinition, KpiSnapshot,
    ReportDefinition, ReportExecution,
    Dataset,
    AlertRule, AlertEvent,
)
from app.db.models.sales import SalesOrder
from app.db.models.employee import Employee
from app.db.models.finance import JournalEntry, JournalEntryLine, Budget, BudgetLine
from app.db.models.user import User
from app.db.models.hrms import LeaveRequest, Attendance
from app.db.models.organization import Organization, Department
from app.config.settings import get_settings
from app.schemas.intelligence import (
    DashboardCreate, DashboardUpdate,
    WidgetCreate, WidgetUpdate,
    KpiDefinitionCreate, KpiDefinitionUpdate,
    ReportDefinitionCreate, ReportDefinitionUpdate,
    DatasetCreate, DatasetUpdate,
    AlertRuleCreate, AlertRuleUpdate,
)

logger = logging.getLogger(__name__)
settings = get_settings()


class DashboardService:
    async def list(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20,
        search: str | None = None, include_shared: bool = False,
    ) -> tuple[list[Dashboard], int]:
        query = select(Dashboard).where(Dashboard.org_id == org_id)
        if include_shared:
            query = query.where(
                (Dashboard.org_id == org_id) | (Dashboard.is_shared == True)
            )
        if search:
            query = query.where(Dashboard.name.ilike(f"%{search}%"))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(Dashboard.updated_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, dashboard_id: str) -> Dashboard:
        query = (
            select(Dashboard)
            .options(selectinload(Dashboard.widgets))
            .where(Dashboard.id == dashboard_id)
        )
        result = await db.execute(query)
        dashboard = result.scalar_one_or_none()
        if not dashboard:
            raise NotFoundError("Dashboard not found")
        return dashboard

    async def create(
        self, db: AsyncSession, data: DashboardCreate, org_id: str, created_by: str | None = None
    ) -> Dashboard:
        dashboard = Dashboard(
            id=uuid.uuid4().hex,
            org_id=org_id,
            name=data.name,
            description=data.description,
            config=data.config,
            is_shared=data.is_shared,
            created_by=created_by,
        )
        db.add(dashboard)
        await db.flush()
        await db.commit()
        await db.refresh(dashboard)
        return dashboard

    async def update(
        self, db: AsyncSession, dashboard_id: str, data: DashboardUpdate
    ) -> Dashboard:
        query = select(Dashboard).where(Dashboard.id == dashboard_id)
        result = await db.execute(query)
        dashboard = result.scalar_one_or_none()
        if not dashboard:
            raise NotFoundError("Dashboard not found")
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(dashboard, field):
                setattr(dashboard, field, value)
        dashboard.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(dashboard)
        return dashboard

    async def delete(self, db: AsyncSession, dashboard_id: str) -> None:
        query = select(Dashboard).where(Dashboard.id == dashboard_id)
        result = await db.execute(query)
        dashboard = result.scalar_one_or_none()
        if not dashboard:
            raise NotFoundError("Dashboard not found")
        await db.delete(dashboard)
        await db.flush()
        await db.commit()

    async def clone(
        self, db: AsyncSession, dashboard_id: str, created_by: str | None = None
    ) -> Dashboard:
        original = await self.get(db, dashboard_id)
        new_dashboard = Dashboard(
            id=uuid.uuid4().hex,
            org_id=original.org_id,
            name=f"{original.name} (Copy)",
            description=original.description,
            config=original.config,
            is_shared=False,
            created_by=created_by,
        )
        db.add(new_dashboard)
        await db.flush()

        for widget in original.widgets:
            new_widget = DashboardWidget(
                id=uuid.uuid4().hex,
                dashboard_id=new_dashboard.id,
                widget_type=widget.widget_type,
                title=widget.title,
                data_source=widget.data_source,
                config=widget.config,
                position_x=widget.position_x,
                position_y=widget.position_y,
                width=widget.width,
                height=widget.height,
            )
            db.add(new_widget)

        await db.flush()
        await db.commit()
        return await self.get(db, new_dashboard.id)

    async def list_shared(self, db: AsyncSession, page: int = 1, page_size: int = 20) -> tuple[list[Dashboard], int]:
        query = select(Dashboard).where(Dashboard.is_shared == True)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(Dashboard.updated_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total


class WidgetService:
    async def create(
        self, db: AsyncSession, dashboard_id: str, data: WidgetCreate
    ) -> DashboardWidget:
        widget = DashboardWidget(
            id=uuid.uuid4().hex,
            dashboard_id=dashboard_id,
            widget_type=data.widget_type,
            title=data.title,
            data_source=data.data_source,
            config=data.config,
            position_x=data.position_x,
            position_y=data.position_y,
            width=data.width,
            height=data.height,
        )
        db.add(widget)
        await db.flush()
        await db.commit()
        await db.refresh(widget)
        return widget

    async def update(
        self, db: AsyncSession, widget_id: str, data: WidgetUpdate
    ) -> DashboardWidget:
        query = select(DashboardWidget).where(DashboardWidget.id == widget_id)
        result = await db.execute(query)
        widget = result.scalar_one_or_none()
        if not widget:
            raise NotFoundError("Widget not found")
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(widget, field):
                setattr(widget, field, value)
        widget.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(widget)
        return widget

    async def delete(self, db: AsyncSession, widget_id: str) -> None:
        query = select(DashboardWidget).where(DashboardWidget.id == widget_id)
        result = await db.execute(query)
        widget = result.scalar_one_or_none()
        if not widget:
            raise NotFoundError("Widget not found")
        await db.delete(widget)
        await db.flush()
        await db.commit()

    async def reorder(
        self, db: AsyncSession, dashboard_id: str, positions: list[dict[str, int]]
    ) -> list[DashboardWidget]:
        query = select(DashboardWidget).where(DashboardWidget.dashboard_id == dashboard_id)
        result = await db.execute(query)
        widgets = {w.id: w for w in result.scalars().all()}

        for item in positions:
            widget_id = item.get("widget_id")
            if widget_id and widget_id in widgets:
                widgets[widget_id].position_x = item.get("position_x", widgets[widget_id].position_x)
                widgets[widget_id].position_y = item.get("position_y", widgets[widget_id].position_y)
                widgets[widget_id].updated_at = datetime.utcnow()

        await db.flush()
        await db.commit()
        return list(widgets.values())


class KpiService:
    async def list(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20,
        search: str | None = None,
    ) -> tuple[list[KpiDefinition], int]:
        query = select(KpiDefinition).where(KpiDefinition.org_id == org_id)
        if search:
            query = query.where(KpiDefinition.name.ilike(f"%{search}%"))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(KpiDefinition.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, kpi_id: str) -> KpiDefinition:
        query = select(KpiDefinition).where(KpiDefinition.id == kpi_id)
        result = await db.execute(query)
        kpi = result.scalar_one_or_none()
        if not kpi:
            raise NotFoundError("KPI definition not found")
        return kpi

    async def create(
        self, db: AsyncSession, data: KpiDefinitionCreate, org_id: str, created_by: str | None = None
    ) -> KpiDefinition:
        kpi = KpiDefinition(
            id=uuid.uuid4().hex,
            org_id=org_id,
            name=data.name,
            description=data.description,
            metric_name=data.metric_name,
            calculation_method=data.calculation_method,
            data_source=data.data_source,
            filter_config=data.filter_config,
            target_value=data.target_value,
            unit=data.unit,
            frequency=data.frequency,
            is_active=data.is_active,
            created_by=created_by,
        )
        db.add(kpi)
        await db.flush()
        await db.commit()
        await db.refresh(kpi)
        return kpi

    async def update(
        self, db: AsyncSession, kpi_id: str, data: KpiDefinitionUpdate
    ) -> KpiDefinition:
        kpi = await self.get(db, kpi_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(kpi, field):
                setattr(kpi, field, value)
        kpi.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(kpi)
        return kpi

    async def delete(self, db: AsyncSession, kpi_id: str) -> None:
        kpi = await self.get(db, kpi_id)
        await db.delete(kpi)
        await db.flush()
        await db.commit()

    async def calculate_current_value(self, db: AsyncSession, kpi_id: str) -> float:
        kpi = await self.get(db, kpi_id)
        now = datetime.utcnow()

        # Determine period boundaries based on frequency
        if kpi.frequency == "daily":
            period_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif kpi.frequency == "weekly":
            period_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        elif kpi.frequency == "monthly":
            period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        elif kpi.frequency == "quarterly":
            quarter_month = ((now.month - 1) // 3) * 3 + 1
            period_start = now.replace(month=quarter_month, day=1, hour=0, minute=0, second=0, microsecond=0)
        elif kpi.frequency == "yearly":
            period_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            period_start = (now - timedelta(hours=1))

        # Mock calculation - in production this would query the actual data source
        value = random.uniform(10, 10000)

        snapshot = KpiSnapshot(
            id=uuid.uuid4().hex,
            kpi_id=kpi_id,
            value=round(value, 2),
            target_value=kpi.target_value,
            period_start=period_start,
            period_end=now,
        )
        db.add(snapshot)
        await db.flush()
        await db.commit()
        return round(value, 2)

    async def get_trend(self, db: AsyncSession, kpi_id: str, limit: int = 3) -> str:
        query = (
            select(KpiSnapshot)
            .where(KpiSnapshot.kpi_id == kpi_id)
            .order_by(KpiSnapshot.created_at.desc())
            .limit(limit)
        )
        result = await db.execute(query)
        snapshots = list(result.scalars().all())

        if len(snapshots) < 2:
            return "flat"

        values = [s.value for s in reversed(snapshots)]
        if values[-1] > values[0] * 1.01:
            return "up"
        elif values[-1] < values[0] * 0.99:
            return "down"
        return "flat"

    async def list_summary(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20
    ) -> tuple[list[dict], int]:
        query = select(KpiDefinition).where(KpiDefinition.org_id == org_id, KpiDefinition.is_active == True)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(KpiDefinition.created_at.desc())
        result = await db.execute(query)
        kpis = list(result.scalars().all())

        summaries = []
        for kpi in kpis:
            latest_snapshot_query = (
                select(KpiSnapshot)
                .where(KpiSnapshot.kpi_id == kpi.id)
                .order_by(KpiSnapshot.created_at.desc())
                .limit(1)
            )
            snap_result = await db.execute(latest_snapshot_query)
            latest = snap_result.scalar_one_or_none()
            trend = await self.get_trend(db, kpi.id)

            summaries.append({
                "id": kpi.id,
                "name": kpi.name,
                "current_value": latest.value if latest else None,
                "target_value": kpi.target_value,
                "unit": kpi.unit,
                "trend": trend,
            })

        return summaries, total

    async def get_snapshots(
        self, db: AsyncSession, kpi_id: str, limit: int = 50
    ) -> list[KpiSnapshot]:
        query = (
            select(KpiSnapshot)
            .where(KpiSnapshot.kpi_id == kpi_id)
            .order_by(KpiSnapshot.created_at.desc())
            .limit(limit)
        )
        result = await db.execute(query)
        return list(result.scalars().all())


class ReportService:
    async def list(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20,
        search: str | None = None,
    ) -> tuple[list[ReportDefinition], int]:
        query = select(ReportDefinition).where(ReportDefinition.org_id == org_id)
        if search:
            query = query.where(ReportDefinition.name.ilike(f"%{search}%"))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(ReportDefinition.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, report_id: str) -> ReportDefinition:
        query = select(ReportDefinition).where(ReportDefinition.id == report_id)
        result = await db.execute(query)
        report = result.scalar_one_or_none()
        if not report:
            raise NotFoundError("Report definition not found")
        return report

    async def create(
        self, db: AsyncSession, data: ReportDefinitionCreate, org_id: str, created_by: str | None = None
    ) -> ReportDefinition:
        recipients = data.recipients_email
        report = ReportDefinition(
            id=uuid.uuid4().hex,
            org_id=org_id,
            name=data.name,
            description=data.description,
            report_type=data.report_type,
            data_source=data.data_source,
            config=data.config,
            schedule_cron=data.schedule_cron,
            schedule_enabled=data.schedule_enabled,
            recipients_email=recipients,
            format=data.format,
            created_by=created_by,
        )
        db.add(report)
        await db.flush()
        await db.commit()
        await db.refresh(report)
        return report

    async def update(
        self, db: AsyncSession, report_id: str, data: ReportDefinitionUpdate
    ) -> ReportDefinition:
        report = await self.get(db, report_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(report, field):
                setattr(report, field, value)
        report.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(report)
        return report

    async def delete(self, db: AsyncSession, report_id: str) -> None:
        report = await self.get(db, report_id)
        await db.delete(report)
        await db.flush()
        await db.commit()

    async def execute(self, db: AsyncSession, report_id: str) -> ReportExecution:
        report = await self.get(db, report_id)
        execution = ReportExecution(
            id=uuid.uuid4().hex,
            report_id=report_id,
            status="running",
            started_at=datetime.utcnow(),
        )
        db.add(execution)
        await db.flush()

        try:
            query_config = report.config or {}
            columns = query_config.get("columns", ["id", "name"])
            mock_data = [
                {col: f"sample_{col}_{i}" for col in columns}
                for i in range(10)
            ]

            report_dir = "/tmp/reports"
            os.makedirs(report_dir, exist_ok=True)
            file_path = os.path.join(report_dir, f"{execution.id}.csv")

            if report.format == "csv":
                from app.core.report_generator import generate_csv
                generate_csv(mock_data, columns, file_path)
            else:
                from app.core.report_generator import generate_csv
                generate_csv(mock_data, columns, file_path)

            execution.status = "completed"
            execution.file_path = file_path
            execution.result_summary = {"rows": len(mock_data), "columns": columns}
            execution.completed_at = datetime.utcnow()

            report.last_run_at = datetime.utcnow()
        except Exception as e:
            execution.status = "failed"
            execution.error_message = str(e)
            execution.completed_at = datetime.utcnow()
            logger.exception(f"Report execution failed: {e}")

        await db.flush()
        await db.commit()
        await db.refresh(execution)
        return execution

    async def list_executions(
        self, db: AsyncSession, report_id: str, page: int = 1, page_size: int = 20
    ) -> tuple[list[ReportExecution], int]:
        query = select(ReportExecution).where(ReportExecution.report_id == report_id)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(ReportExecution.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get_execution(self, db: AsyncSession, execution_id: str) -> ReportExecution:
        query = select(ReportExecution).where(ReportExecution.id == execution_id)
        result = await db.execute(query)
        execution = result.scalar_one_or_none()
        if not execution:
            raise NotFoundError("Report execution not found")
        return execution


class DatasetService:
    async def list(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20,
        search: str | None = None,
    ) -> tuple[list[Dataset], int]:
        query = select(Dataset).where(Dataset.org_id == org_id)
        if search:
            query = query.where(Dataset.name.ilike(f"%{search}%"))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(Dataset.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, dataset_id: str) -> Dataset:
        query = select(Dataset).where(Dataset.id == dataset_id)
        result = await db.execute(query)
        dataset = result.scalar_one_or_none()
        if not dataset:
            raise NotFoundError("Dataset not found")
        return dataset

    async def create(
        self, db: AsyncSession, data: DatasetCreate, org_id: str, created_by: str | None = None
    ) -> Dataset:
        dataset = Dataset(
            id=uuid.uuid4().hex,
            org_id=org_id,
            name=data.name,
            description=data.description,
            query_config=data.query_config,
            cache_ttl_seconds=data.cache_ttl_seconds,
            created_by=created_by,
        )
        db.add(dataset)
        await db.flush()
        await db.commit()
        await db.refresh(dataset)
        return dataset

    async def update(
        self, db: AsyncSession, dataset_id: str, data: DatasetUpdate
    ) -> Dataset:
        dataset = await self.get(db, dataset_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(dataset, field):
                setattr(dataset, field, value)
        dataset.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(dataset)
        return dataset

    async def delete(self, db: AsyncSession, dataset_id: str) -> None:
        dataset = await self.get(db, dataset_id)
        await db.delete(dataset)
        await db.flush()
        await db.commit()

    async def refresh(self, db: AsyncSession, dataset_id: str) -> Dataset:
        dataset = await self.get(db, dataset_id)
        query_config = dataset.query_config or {}
        data_source = query_config.get("data_source", "")

        mock_data = [{"id": "1", "name": "sample", "value": 100}]
        dataset.last_refreshed_at = datetime.utcnow()

        cache_key = f"dataset:{dataset_id}:data"
        await cache_service.async_set(cache_key, mock_data, dataset.cache_ttl_seconds)

        await db.flush()
        await db.commit()
        await db.refresh(dataset)
        return dataset

    async def get_data(self, db: AsyncSession, dataset_id: str) -> list[dict]:
        dataset = await self.get(db, dataset_id)

        cache_key = f"dataset:{dataset_id}:data"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        query_config = dataset.query_config or {}
        mock_data = [{"id": "1", "name": "sample", "value": 100}]

        await cache_service.async_set(cache_key, mock_data, dataset.cache_ttl_seconds)
        return mock_data


class AlertService:
    async def list(
        self, db: AsyncSession, org_id: str, page: int = 1, page_size: int = 20,
        search: str | None = None,
    ) -> tuple[list[AlertRule], int]:
        query = select(AlertRule).where(AlertRule.org_id == org_id)
        if search:
            query = query.where(AlertRule.name.ilike(f"%{search}%"))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(AlertRule.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, alert_rule_id: str) -> AlertRule:
        query = select(AlertRule).where(AlertRule.id == alert_rule_id)
        result = await db.execute(query)
        rule = result.scalar_one_or_none()
        if not rule:
            raise NotFoundError("Alert rule not found")
        return rule

    async def create(
        self, db: AsyncSession, data: AlertRuleCreate, org_id: str, created_by: str | None = None
    ) -> AlertRule:
        rule = AlertRule(
            id=uuid.uuid4().hex,
            org_id=org_id,
            name=data.name,
            description=data.description,
            kpi_id=data.kpi_id,
            data_source=data.data_source,
            condition=data.condition,
            threshold=data.threshold,
            check_frequency=data.check_frequency,
            is_active=data.is_active,
            notify_channels=data.notify_channels,
            created_by=created_by,
        )
        db.add(rule)
        await db.flush()
        await db.commit()
        await db.refresh(rule)
        return rule

    async def update(
        self, db: AsyncSession, alert_rule_id: str, data: AlertRuleUpdate
    ) -> AlertRule:
        rule = await self.get(db, alert_rule_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(rule, field):
                setattr(rule, field, value)
        rule.updated_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(rule)
        return rule

    async def delete(self, db: AsyncSession, alert_rule_id: str) -> None:
        rule = await self.get(db, alert_rule_id)
        await db.delete(rule)
        await db.flush()
        await db.commit()

    async def evaluate_all(self, db: AsyncSession, org_id: str | None = None) -> list[AlertEvent]:
        query = select(AlertRule).where(AlertRule.is_active == True)
        if org_id:
            query = query.where(AlertRule.org_id == org_id)
        result = await db.execute(query)
        rules = list(result.scalars().all())

        events = []
        for rule in rules:
            triggered_value = random.uniform(0, 100)
            threshold = rule.threshold
            is_triggered = False

            if rule.condition == "gt" and triggered_value > threshold:
                is_triggered = True
            elif rule.condition == "lt" and triggered_value < threshold:
                is_triggered = True
            elif rule.condition == "gte" and triggered_value >= threshold:
                is_triggered = True
            elif rule.condition == "lte" and triggered_value <= threshold:
                is_triggered = True
            elif rule.condition == "eq" and abs(triggered_value - threshold) < 0.001:
                is_triggered = True
            elif rule.condition == "neq" and abs(triggered_value - threshold) >= 0.001:
                is_triggered = True

            if is_triggered:
                event = AlertEvent(
                    id=uuid.uuid4().hex,
                    alert_rule_id=rule.id,
                    triggered_value=round(triggered_value, 2),
                    threshold_value=threshold,
                    message=f"Alert '{rule.name}': {rule.condition} threshold {threshold} triggered with value {triggered_value:.2f}",
                )
                db.add(event)
                rule.last_triggered_at = datetime.utcnow()
                events.append(event)

        if events:
            await db.flush()
            await db.commit()

        return events

    async def acknowledge(self, db: AsyncSession, event_id: str, user_id: str) -> AlertEvent:
        query = select(AlertEvent).where(AlertEvent.id == event_id)
        result = await db.execute(query)
        event = result.scalar_one_or_none()
        if not event:
            raise NotFoundError("Alert event not found")
        event.acknowledged = True
        event.acknowledged_by = user_id
        event.acknowledged_at = datetime.utcnow()
        await db.flush()
        await db.commit()
        await db.refresh(event)
        return event

    async def get_recent_events(
        self, db: AsyncSession, org_id: str, limit: int = 50, acknowledged: bool | None = None
    ) -> list[AlertEvent]:
        query = (
            select(AlertEvent)
            .join(AlertRule, AlertEvent.alert_rule_id == AlertRule.id)
            .where(AlertRule.org_id == org_id)
        )
        if acknowledged is not None:
            query = query.where(AlertEvent.acknowledged == acknowledged)
        query = query.order_by(AlertEvent.created_at.desc()).limit(limit)
        result = await db.execute(query)
        return list(result.scalars().all())


dashboard_service = DashboardService()
widget_service = WidgetService()
kpi_service = KpiService()
report_service = ReportService()
dataset_service = DatasetService()
alert_service = AlertService()
