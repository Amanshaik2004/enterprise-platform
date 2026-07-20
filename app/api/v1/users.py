from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.user import User, UserRole
from app.schemas.common import APIResponse, PaginatedResponse, PaginationParams
from app.schemas.user import UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, operation_id="get_current_user")
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user),
):
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        phone=current_user.phone,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        is_locked=current_user.is_locked,
        last_login_at=current_user.last_login_at,
        locale=current_user.locale,
        timezone=current_user.timezone,
        profile_image_url=current_user.profile_image_url,
        roles=[ur.role.name for ur in current_user.roles] if current_user.roles else [],
        created_at=current_user.created_at,
        updated_at=current_user.updated_at,
    )


@router.put("/me", response_model=UserResponse, operation_id="update_current_user")
async def update_current_user_profile(
    update_data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    for field, value in update_data.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(current_user)

    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        username=current_user.username,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        phone=current_user.phone,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        is_locked=current_user.is_locked,
        last_login_at=current_user.last_login_at,
        locale=current_user.locale,
        timezone=current_user.timezone,
        profile_image_url=current_user.profile_image_url,
        roles=[ur.role.name for ur in current_user.roles] if current_user.roles else [],
        created_at=current_user.created_at,
        updated_at=current_user.updated_at,
    )


@router.get("", response_model=PaginatedResponse[UserResponse], operation_id="list_users")
async def list_users(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name or email"),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(User).options(selectinload(User.roles).selectinload(UserRole.role))

    if search:
        search_filter = (
            User.first_name.ilike(f"%{search}%")
            | User.last_name.ilike(f"%{search}%")
            | User.email.ilike(f"%{search}%")
            | User.username.ilike(f"%{search}%")
        )
        query = query.where(search_filter)

    if is_active is not None:
        query = query.where(User.is_active == is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(User, sort_field):
        sort_col = getattr(User, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(User.created_at.desc())

    result = await db.execute(query)
    users = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            UserResponse(
                id=u.id,
                email=u.email,
                username=u.username,
                first_name=u.first_name,
                last_name=u.last_name,
                phone=u.phone,
                is_active=u.is_active,
                is_verified=u.is_verified,
                is_locked=u.is_locked,
                last_login_at=u.last_login_at,
                locale=u.locale,
                timezone=u.timezone,
                profile_image_url=u.profile_image_url,
                roles=[ur.role.name for ur in u.roles] if u.roles else [],
                created_at=u.created_at,
                updated_at=u.updated_at,
            )
            for u in users
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{user_id}", response_model=UserResponse, operation_id="get_user")
async def get_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(User)
        .options(selectinload(User.roles).selectinload(UserRole.role))
        .where(User.id == user_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundError("User not found")

    return UserResponse(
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
    )
