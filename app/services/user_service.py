from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ConflictError
from app.core.security import hash_password
from app.db.models.user import User, UserRole, Role
from app.schemas.user import UserCreate


class UserService:
    async def create_user(
        self,
        db: AsyncSession,
        user_data: UserCreate,
        role_name: str = "user",
        created_by: str | None = None,
    ) -> User:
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
            created_by=created_by,
            updated_by=created_by,
        )
        db.add(user)
        await db.flush()

        role_result = await db.execute(
            select(Role).where(Role.name == role_name)
        )
        role = role_result.scalar_one_or_none()
        if role:
            user_role = UserRole(
                user_id=user.id,
                role_id=role.id,
                assigned_by=created_by or "system",
            )
            db.add(user_role)
            await db.flush()

        return user

    async def get_user_by_id(self, db: AsyncSession, user_id: str) -> User | None:
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, db: AsyncSession, email: str) -> User | None:
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def update_user(
        self,
        db: AsyncSession,
        user_id: str,
        update_data: dict,
        updated_by: str | None = None,
    ) -> User:
        user = await self.get_user_by_id(db, user_id)
        if not user:
            raise NotFoundError("User not found")

        for field, value in update_data.items():
            if value is not None and hasattr(user, field):
                setattr(user, field, value)

        if updated_by:
            user.updated_by = updated_by

        await db.flush()
        return user

    async def deactivate_user(
        self, db: AsyncSession, user_id: str, deactivated_by: str | None = None
    ) -> User:
        user = await self.get_user_by_id(db, user_id)
        if not user:
            raise NotFoundError("User not found")

        user.is_active = False
        user.updated_by = deactivated_by
        await db.flush()
        return user


user_service = UserService()
