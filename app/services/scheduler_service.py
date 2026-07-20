from __future__ import annotations

from datetime import datetime, timezone

from croniter import croniter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.db.models.event import ScheduledTask, TaskExecution
from app.schemas.event import ScheduledTaskCreate, ScheduledTaskUpdate


class SchedulerService:
    async def create(
        self,
        db: AsyncSession,
        data: ScheduledTaskCreate,
        created_by: str | None = None,
    ) -> ScheduledTask:
        next_run = self._calculate_next_run(data.cron_expression)
        obj = ScheduledTask(
            name=data.name,
            task_type=data.task_type,
            config=data.config,
            cron_expression=data.cron_expression,
            is_active=data.is_active,
            next_run_at=next_run,
            max_retries=data.max_retries,
            retry_delay_seconds=data.retry_delay_seconds,
            created_by=created_by,
        )
        db.add(obj)
        await db.flush()
        return obj

    async def get(self, db: AsyncSession, id: str) -> ScheduledTask:
        result = await db.execute(
            select(ScheduledTask).where(ScheduledTask.id == id)
        )
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError("Scheduled task not found")
        return obj

    async def list(
        self,
        db: AsyncSession,
        task_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ScheduledTask], int]:
        query = select(ScheduledTask)
        if task_type:
            query = query.where(ScheduledTask.task_type == task_type)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(ScheduledTask.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def update(
        self,
        db: AsyncSession,
        id: str,
        data: ScheduledTaskUpdate,
    ) -> ScheduledTask:
        obj = await self.get(db, id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(obj, field):
                setattr(obj, field, value)
        if data.cron_expression is not None:
            obj.next_run_at = self._calculate_next_run(obj.cron_expression)
        obj.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(obj)
        return obj

    async def delete(self, db: AsyncSession, id: str):
        obj = await self.get(db, id)
        await db.delete(obj)
        await db.flush()

    async def get_due_tasks(self, db: AsyncSession) -> list[ScheduledTask]:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(ScheduledTask).where(
                ScheduledTask.is_active == True,
                ScheduledTask.next_run_at <= now,
            )
        )
        return list(result.scalars().all())

    async def mark_run(self, db: AsyncSession, task: ScheduledTask) -> TaskExecution:
        execution = TaskExecution(
            task_id=task.id,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        db.add(execution)
        task.last_run_at = datetime.now(timezone.utc)
        await db.flush()
        return execution

    async def complete_execution(
        self,
        db: AsyncSession,
        execution: TaskExecution,
        result: dict | None = None,
        error: str | None = None,
    ):
        execution.completed_at = datetime.now(timezone.utc)
        execution.result = result
        execution.status = "failed" if error else "completed"
        execution.error_message = error
        await db.flush()

    async def update_next_run(self, db: AsyncSession, task: ScheduledTask):
        task.next_run_at = self._calculate_next_run(task.cron_expression)
        await db.flush()

    def _calculate_next_run(self, cron_expression: str) -> datetime:
        base = datetime.now(timezone.utc)
        cron = croniter(cron_expression, base)
        return cron.get_next(datetime)

    async def list_executions(
        self,
        db: AsyncSession,
        task_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TaskExecution], int]:
        query = (
            select(TaskExecution)
            .where(TaskExecution.task_id == task_id)
        )
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(TaskExecution.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def execute_manually(self, db: AsyncSession, task_id: str) -> TaskExecution:
        task = await self.get(db, task_id)
        return await self.mark_run(db, task)


scheduler_service = SchedulerService()
