from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models.user import User
from app.schemas.event import (
    ScheduledTaskCreate,
    ScheduledTaskResponse,
    ScheduledTaskUpdate,
    TaskExecutionResponse,
)
from app.services.scheduler_service import scheduler_service

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])


@router.post("/tasks", response_model=ScheduledTaskResponse, status_code=201)
async def create_task(
    data: ScheduledTaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await scheduler_service.create(db, data, created_by=current_user.id)
    await db.commit()
    return ScheduledTaskResponse(
        id=obj.id,
        name=obj.name,
        task_type=obj.task_type,
        config=obj.config,
        cron_expression=obj.cron_expression,
        is_active=obj.is_active,
        last_run_at=obj.last_run_at,
        next_run_at=obj.next_run_at,
        max_retries=obj.max_retries,
        retry_delay_seconds=obj.retry_delay_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.get("/tasks", response_model=list[ScheduledTaskResponse])
async def list_tasks(
    task_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = await scheduler_service.list(db, task_type=task_type, page=page, page_size=page_size)
    return [
        ScheduledTaskResponse(
            id=item.id,
            name=item.name,
            task_type=item.task_type,
            config=item.config,
            cron_expression=item.cron_expression,
            is_active=item.is_active,
            last_run_at=item.last_run_at,
            next_run_at=item.next_run_at,
            max_retries=item.max_retries,
            retry_delay_seconds=item.retry_delay_seconds,
            created_by=item.created_by,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
        for item in items
    ]


@router.get("/tasks/{id}", response_model=ScheduledTaskResponse)
async def get_task(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await scheduler_service.get(db, id)
    return ScheduledTaskResponse(
        id=obj.id,
        name=obj.name,
        task_type=obj.task_type,
        config=obj.config,
        cron_expression=obj.cron_expression,
        is_active=obj.is_active,
        last_run_at=obj.last_run_at,
        next_run_at=obj.next_run_at,
        max_retries=obj.max_retries,
        retry_delay_seconds=obj.retry_delay_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.patch("/tasks/{id}", response_model=ScheduledTaskResponse)
async def update_task(
    id: str,
    data: ScheduledTaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await scheduler_service.update(db, id, data)
    await db.commit()
    return ScheduledTaskResponse(
        id=obj.id,
        name=obj.name,
        task_type=obj.task_type,
        config=obj.config,
        cron_expression=obj.cron_expression,
        is_active=obj.is_active,
        last_run_at=obj.last_run_at,
        next_run_at=obj.next_run_at,
        max_retries=obj.max_retries,
        retry_delay_seconds=obj.retry_delay_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.delete("/tasks/{id}", status_code=204)
async def delete_task(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await scheduler_service.delete(db, id)
    await db.commit()


@router.post("/tasks/{id}/execute", response_model=TaskExecutionResponse)
async def execute_task(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    execution = await scheduler_service.execute_manually(db, id)
    await db.commit()
    return TaskExecutionResponse(
        id=execution.id,
        task_id=execution.task_id,
        status=execution.status,
        started_at=execution.started_at,
        completed_at=execution.completed_at,
        result=execution.result,
        error_message=execution.error_message,
        created_at=execution.created_at,
    )


@router.get("/tasks/{id}/executions", response_model=list[TaskExecutionResponse])
async def list_executions(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = await scheduler_service.list_executions(db, id, page=page, page_size=page_size)
    return [
        TaskExecutionResponse(
            id=item.id,
            task_id=item.task_id,
            status=item.status,
            started_at=item.started_at,
            completed_at=item.completed_at,
            result=item.result,
            error_message=item.error_message,
            created_at=item.created_at,
        )
        for item in items
    ]
