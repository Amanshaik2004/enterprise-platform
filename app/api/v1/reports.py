from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.intelligence import (
    ReportDefinitionCreate, ReportDefinitionUpdate, ReportDefinitionResponse,
    ReportExecutionResponse,
)
from app.services.intelligence_service import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/", response_model=PaginatedResponse[ReportDefinitionResponse])
async def list_reports(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await report_service.list(db, org_id, page=page, page_size=page_size, search=search)
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/{report_id}", response_model=ReportDefinitionResponse)
async def get_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await report_service.get(db, report_id)


@router.post("/", response_model=ReportDefinitionResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    data: ReportDefinitionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await report_service.create(db, data, org_id=org_id, created_by=current_user.id)


@router.put("/{report_id}", response_model=ReportDefinitionResponse)
async def update_report(
    report_id: str,
    data: ReportDefinitionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await report_service.update(db, report_id, data)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await report_service.delete(db, report_id)


@router.post("/{report_id}/execute", response_model=ReportExecutionResponse)
async def execute_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await report_service.execute(db, report_id)


@router.get("/{report_id}/executions", response_model=PaginatedResponse[ReportExecutionResponse])
async def list_executions(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = await report_service.list_executions(db, report_id, page=page, page_size=page_size)
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/executions/{execution_id}", response_model=ReportExecutionResponse)
async def get_execution(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await report_service.get_execution(db, execution_id)


@router.get("/executions/{execution_id}/download")
async def download_report(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    execution = await report_service.get_execution(db, execution_id)
    if not execution.file_path or not os.path.exists(execution.file_path):
        return {"error": "Report file not found"}
    return FileResponse(
        execution.file_path,
        filename=os.path.basename(execution.file_path),
        media_type="application/octet-stream",
    )


@router.patch("/{report_id}/schedule")
async def update_schedule(
    report_id: str,
    data: ReportDefinitionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    report = await report_service.get(db, report_id)
    if data.schedule_cron is not None:
        report.schedule_cron = data.schedule_cron
    if data.schedule_enabled is not None:
        report.schedule_enabled = data.schedule_enabled
    report.updated_at = __import__("datetime").datetime.utcnow()
    await db.flush()
    await db.commit()
    await db.refresh(report)
    return report
