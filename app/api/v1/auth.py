from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.config.settings import get_settings
from app.core.audit import audit_service
from app.core.exceptions import AuthenticationError, NotFoundError, ConflictError
from app.core.rate_limiter import rate_limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.models.user import Role, User, UserRole, UserSession
from app.schemas.mfa import MFALoginRequest, MFALoginResponse
from app.schemas.user import (
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.services.mfa_service import mfa_service

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


@router.post(
    "/login",
    summary="Authenticate user and return tokens",
    operation_id="auth_login",
)
@rate_limiter.limit(settings.rate_limit_auth_endpoints)
async def login(
    request: Request,
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(
            (User.username == login_data.username) | (User.email == login_data.username)
        )
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(login_data.password, user.password_hash):
        if user:
            user.login_attempts = (user.login_attempts or 0) + 1
            await db.flush()
        raise AuthenticationError(settings.auth_error_invalid_credentials)

    if user.is_locked:
        if user.locked_until and datetime.now(timezone.utc) > user.locked_until:
            user.is_locked = False
            user.login_attempts = 0
            user.locked_until = None
            await db.flush()
        else:
            raise AuthenticationError(settings.auth_error_account_locked)

    if not user.is_active:
        raise AuthenticationError(settings.auth_error_account_deactivated)

    if await mfa_service.requires_mfa(db, user.id):
        mfa_token = create_access_token(
            subject=user.id,
            expires_delta=timedelta(minutes=5),
            additional_claims={"mfa_pending": True},
        )
        await db.commit()
        return {
            "requires_mfa": True,
            "mfa_token": mfa_token,
        }

    user.login_attempts = 0
    user.last_login_at = datetime.now(timezone.utc)
    user.last_login_ip = request.client.host if request.client else None

    access_token = create_access_token(
        subject=user.id,
        additional_claims={
            "email": user.email,
            "username": user.username,
        },
    )
    refresh_token = create_refresh_token(subject=user.id)

    session = UserSession(
        user_id=user.id,
        access_token=access_token,
        refresh_token=refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        device_id=login_data.device_id,
        device_type=login_data.device_type,
    )
    db.add(session)
    await db.flush()

    await audit_service.log(
        db=db,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_type="user",
        actor_ip=request.client.host if request.client else None,
    )

    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.security_jwt_access_token_expire_minutes * 60,
        user=UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_verified=user.is_verified,
            is_locked=user.is_locked,
            last_login_at=user.last_login_at,
            locale=user.locale,
            timezone=user.timezone,
            profile_image_url=user.profile_image_url,
            roles=[ur.role.name for ur in user.roles] if user.roles else [],
            created_at=user.created_at,
            updated_at=user.updated_at,
        ),
    )


@router.post(
    "/mfa-login",
    response_model=MFALoginResponse,
    operation_id="auth_mfa_login",
)
@rate_limiter.limit(settings.rate_limit_auth_endpoints)
async def mfa_login(
    request: Request,
    login_data: MFALoginRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.email == login_data.email)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(login_data.password, user.password_hash):
        if user:
            user.login_attempts = (user.login_attempts or 0) + 1
            await db.flush()
        raise AuthenticationError(settings.auth_error_invalid_credentials)

    if user.is_locked:
        if user.locked_until and datetime.now(timezone.utc) > user.locked_until:
            user.is_locked = False
            user.login_attempts = 0
            user.locked_until = None
            await db.flush()
        else:
            raise AuthenticationError(settings.auth_error_account_locked)

    if not user.is_active:
        raise AuthenticationError(settings.auth_error_account_deactivated)

    if not await mfa_service.verify_code(db, user.id, login_data.mfa_code):
        if not await mfa_service.verify_backup_code(db, user.id, login_data.mfa_code):
            user.login_attempts = (user.login_attempts or 0) + 1
            await db.flush()
            raise AuthenticationError("Invalid MFA code")

    user.login_attempts = 0
    user.last_login_at = datetime.now(timezone.utc)
    user.last_login_ip = request.client.host if request.client else None

    access_token = create_access_token(
        subject=user.id,
        additional_claims={
            "email": user.email,
            "username": user.username,
        },
    )
    refresh_token = create_refresh_token(subject=user.id)

    session = UserSession(
        user_id=user.id,
        access_token=access_token,
        refresh_token=refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        device_id=login_data.device_id if hasattr(login_data, 'device_id') else None,
        device_type=login_data.device_type if hasattr(login_data, 'device_type') else None,
    )
    db.add(session)
    await db.flush()

    await audit_service.log(
        db=db,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_type="user",
        actor_ip=request.client.host if request.client else None,
    )

    await db.commit()

    return MFALoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        requires_mfa=False,
    )


@router.post("/register", response_model=TokenResponse, operation_id="auth_register")
@rate_limiter.limit(settings.rate_limit_auth_endpoints)
async def register(
    request: Request,
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(User).where(
            (User.email == user_data.email) | (User.username == user_data.username)
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictError("User with this email or username already exists")

    user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=hash_password(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        phone=user_data.phone,
        locale=user_data.locale,
        timezone=user_data.timezone,
    )
    db.add(user)
    await db.flush()

    default_role_result = await db.execute(
        select(Role).where(Role.name == settings.app_default_role)
    )
    default_role = default_role_result.scalar_one_or_none()
    if default_role:
        user_role = UserRole(
            user_id=user.id,
            role_id=default_role.id,
            assigned_by=settings.app_system_actor,
        )
        db.add(user_role)
        await db.flush()

    access_token = create_access_token(
        subject=user.id,
        additional_claims={"email": user.email, "username": user.username},
    )
    refresh_token = create_refresh_token(subject=user.id)

    await audit_service.log(
        db=db,
        action="user.register",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_type="user",
        actor_ip=request.client.host if request.client else None,
    )

    await db.commit()

    user_result = await db.execute(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user.id)
    )
    user = user_result.scalar_one()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.security_jwt_access_token_expire_minutes * 60,
        user=UserResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_verified=user.is_verified,
            is_locked=user.is_locked,
            last_login_at=user.last_login_at,
            locale=user.locale,
            timezone=user.timezone,
            profile_image_url=user.profile_image_url,
            roles=[ur.role.name for ur in user.roles] if user.roles else [],
            created_at=user.created_at,
            updated_at=user.updated_at,
        ),
    )


@router.post("/refresh", response_model=TokenResponse, operation_id="auth_refresh")
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = decode_token(refresh_data.refresh_token)
    except ValueError as e:
        raise AuthenticationError(str(e))

    if payload.get("type") != settings.security_refresh_token_type:
        raise AuthenticationError("Invalid token type")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise AuthenticationError(settings.auth_error_user_not_found)

    access_token = create_access_token(subject=user.id)
    new_refresh_token = create_refresh_token(subject=user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.security_jwt_access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", operation_id="auth_logout")
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    auth_header = request.headers.get("authorization", "").replace(f"{settings.security_auth_scheme} ", "")
    if auth_header:
        await db.execute(
            update(UserSession)
            .where(
                (UserSession.access_token == auth_header)
                & (UserSession.user_id == current_user.id)
            )
            .values(is_active=False)
        )

    await audit_service.log(
        db=db,
        action="user.logout",
        resource_type="user",
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_type="user",
        actor_ip=request.client.host if request.client else None,
    )

    await db.commit()
    return {"message": "Successfully logged out"}


@router.post("/change-password", operation_id="auth_change_password")
async def change_password(
    request: Request,
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(password_data.current_password, current_user.password_hash):
        raise AuthenticationError("Current password is incorrect")

    current_user.password_hash = hash_password(password_data.new_password)
    current_user.password_changed_at = datetime.now(timezone.utc)

    await db.execute(
        update(UserSession)
        .where(
            (UserSession.user_id == current_user.id)
            & (UserSession.is_active == True)
        )
        .values(is_active=False)
    )

    await audit_service.log(
        db=db,
        action="user.password_change",
        resource_type="user",
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_type="user",
    )

    await db.commit()
    return {"message": "Password changed successfully"}


@router.post("/password-reset", operation_id="auth_request_password_reset")
@rate_limiter.limit(settings.rate_limit_password_reset)
async def request_password_reset(
    reset_data: PasswordResetRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.email == reset_data.email)
    )
    user = result.scalar_one_or_none()
    if user:
        reset_token = create_access_token(
            subject=user.id,
            expires_delta=timedelta(hours=settings.security_password_reset_token_expire_hours),
            additional_claims={"type": settings.security_password_reset_token_type},
        )
        # TODO: Send email with reset link
        await audit_service.log(
            db=db,
            action="user.password_reset_request",
            resource_type="user",
            resource_id=user.id,
            actor_id=user.id,
            actor_type="user",
        )
        await db.flush()

    await db.commit()
    return {
        "message": "If the email exists, a password reset link has been sent"
    }


@router.post("/password-reset/confirm", operation_id="auth_confirm_password_reset")
async def confirm_password_reset(
    reset_data: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = decode_token(reset_data.token)
    except ValueError as e:
        raise AuthenticationError("Invalid or expired reset token")

    if payload.get("type") != settings.security_password_reset_token_type:
        raise AuthenticationError("Invalid token type")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise NotFoundError("User not found")

    user.password_hash = hash_password(reset_data.new_password)
    user.password_changed_at = datetime.now(timezone.utc)

    await db.execute(
        update(UserSession)
        .where(
            (UserSession.user_id == user.id) & (UserSession.is_active == True)
        )
        .values(is_active=False)
    )

    await audit_service.log(
        db=db,
        action="user.password_reset",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_type="user",
    )

    await db.commit()
    return {"message": "Password has been reset successfully"}
