from collections.abc import AsyncGenerator
from typing import Any

from fastapi import Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_token
from app.db.models.user import User, UserRole, Role
from app.db.session import get_async_session

security_scheme = HTTPBearer(auto_error=False)
settings = get_settings()


async def get_db() -> AsyncGenerator[AsyncSession, Any]:
    async for session in get_async_session():
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
    x_tenant_id: str | None = Header(default=None),
) -> User:
    if not credentials:
        raise AuthenticationError(settings.auth_error_auth_required)

    try:
        payload = decode_token(credentials.credentials)
    except ValueError as e:
        raise AuthenticationError(str(e))

    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError(settings.auth_error_invalid_token)

    result = await db.execute(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise AuthenticationError("User not found")
    if not user.is_active:
        raise AuthenticationError(settings.auth_error_user_deactivated)
    if user.is_locked:
        raise AuthenticationError(settings.auth_error_user_locked)

    if x_tenant_id:
        user.current_tenant_id = x_tenant_id

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active:
        raise AuthenticationError("User account is deactivated")
    return current_user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if not credentials:
        return None
    try:
        return await get_current_user(credentials, db)
    except Exception:
        return None


def require_permission(resource: str, action: str):
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        result = await db.execute(
            select(UserRole).where(UserRole.user_id == current_user.id)
        )
        user_roles = result.scalars().all()

        has_permission = False
        for user_role in user_roles:
            role_result = await db.execute(
                select(Role).where(Role.id == user_role.role_id)
            )
            role = role_result.scalar_one_or_none()
            if role:
                for perm in role.permissions:
                    if perm.resource == resource and perm.action in (action, settings.security_permission_wildcard):
                        has_permission = True
                        break
            if has_permission:
                break

        if not has_permission:
            raise AuthorizationError(
                f"Missing required permission: {resource}:{action}"
            )
        return current_user

    return permission_checker


def require_role(role_name: str):
    async def role_checker(
        current_user: User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        result = await db.execute(
            select(UserRole).where(UserRole.user_id == current_user.id)
        )
        user_roles = result.scalars().all()

        for user_role in user_roles:
            role_result = await db.execute(
                select(Role).where(Role.id == user_role.role_id)
            )
            role = role_result.scalar_one_or_none()
            if role and role.name == role_name:
                return current_user

        raise AuthorizationError(f"Required role not met: {role_name}")

    return role_checker


async def pagination_params(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=None, ge=1, le=100, description="Items per page"),
    sort_by: str | None = Query(default=None, description="Sort field"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
) -> dict:
    return {
        "page": page,
        "page_size": page_size or settings.app_default_page_size,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }


async def get_tenant_id(
    x_tenant_id: str | None = Header(default=None),
    current_user: User = Depends(get_current_active_user),
) -> str | None:
    return x_tenant_id or getattr(current_user, "current_tenant_id", None)
