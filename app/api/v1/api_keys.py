from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models.user import User
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
    ApiKeyUpdate,
)
from app.services.api_key_service import api_key_service

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="create_api_key",
)
async def create_api_key(
    data: ApiKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created_at = datetime.utcnow()

    api_key, full_key = await api_key_service.create_key(
        db=db,
        user_id=current_user.id,
        name=data.name,
        scopes=data.scopes,
        expires_at=data.expires_at,
    )

    resp = ApiKeyCreatedResponse(
        id=api_key.id,
        name=data.name,
        key_prefix=api_key.key_prefix,
        full_key=full_key,
        scopes=data.scopes or [],
        expires_at=data.expires_at,
        created_at=created_at,
    )

    await db.commit()
    return resp


@router.get(
    "",
    response_model=list[ApiKeyResponse],
    operation_id="list_api_keys",
)
async def list_api_keys(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    keys = await api_key_service.get_keys(db=db, user_id=current_user.id)
    return [ApiKeyResponse.model_validate(k) for k in keys]


@router.get(
    "/{key_id}",
    response_model=ApiKeyResponse,
    operation_id="get_api_key",
)
async def get_api_key(
    key_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    api_key = await api_key_service.get_key(db=db, key_id=key_id, user_id=current_user.id)
    return ApiKeyResponse.model_validate(api_key)


@router.patch(
    "/{key_id}",
    response_model=ApiKeyResponse,
    operation_id="update_api_key",
)
async def update_api_key(
    key_id: str,
    data: ApiKeyUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    update_data = data.model_dump(exclude_unset=True)
    api_key = await api_key_service.update_key(
        db=db, key_id=key_id, user_id=current_user.id, data=update_data
    )
    await db.commit()
    return ApiKeyResponse.model_validate(api_key)


@router.delete(
    "/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="revoke_api_key",
)
async def revoke_api_key(
    key_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await api_key_service.revoke_key(db=db, key_id=key_id, user_id=current_user.id)
    await db.commit()
