from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import AuthenticationError, ConflictError
from app.db.models.user import User
from app.db.models.mfa import MFASecret
from app.schemas.mfa import (
    MFABackupCodeResponse,
    MFASecretResponse,
    MFAStatusResponse,
    MFAVerifyRequest,
    MFAVerifyResponse,
)
from app.services.mfa_service import mfa_service

router = APIRouter(prefix="/mfa", tags=["Multi-Factor Authentication"])


@router.post(
    "/setup",
    response_model=MFASecretResponse,
    status_code=201,
    operation_id="mfa_setup",
)
async def setup_mfa(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await mfa_service.generate_secret(
        db, current_user.id, current_user.email
    )
    return MFASecretResponse(
        id=result["id"],
        otpauth_url=result["otpauth_url"],
        qr_code=result["qr_code"],
    )


@router.post(
    "/verify",
    response_model=MFAVerifyResponse,
    operation_id="mfa_verify",
)
async def verify_mfa(
    request: Request,
    verify_data: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not await mfa_service.verify_code(db, current_user.id, verify_data.code):
        raise AuthenticationError("Invalid verification code")

    await mfa_service.enable_mfa(db, current_user.id)
    backup_codes = await mfa_service.generate_backup_codes(db, current_user.id)
    await db.commit()

    return MFAVerifyResponse(
        verified=True,
        backup_codes=backup_codes,
    )


@router.post(
    "/disable",
    status_code=204,
    operation_id="mfa_disable",
)
async def disable_mfa(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await mfa_service.disable_mfa(db, current_user.id)
    await db.commit()


@router.get(
    "/status",
    response_model=MFAStatusResponse,
    operation_id="mfa_status",
)
async def mfa_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    status = await mfa_service.get_status(db, current_user.id)
    return MFAStatusResponse(
        enabled=status["enabled"],
        method=status["method"],
        verified_at=status["verified_at"],
    )
