from __future__ import annotations

from typing import Any, Generic, TypeVar
from sqlalchemy import select, func, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError

ModelType = TypeVar("ModelType")
CreateSchemaType = TypeVar("CreateSchemaType")
UpdateSchemaType = TypeVar("UpdateSchemaType")

class BaseCRUDService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    def __init__(self, model: type[ModelType]):
        self.model = model

    async def list(
        self, db: AsyncSession,
        page: int = 1, page_size: int = 20,
        filters: dict | None = None,
        search: str | None = None,
        search_fields: list[str] | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        eager_loads: list | None = None,
    ) -> tuple[list[ModelType], int]:
        query = select(self.model)
        if eager_loads:
            for load in eager_loads:
                query = query.options(selectinload(load))
        if filters:
            for key, value in filters.items():
                if value is not None and hasattr(self.model, key):
                    query = query.where(getattr(self.model, key) == value)
        if search and search_fields:
            from sqlalchemy import or_
            conditions = [getattr(self.model, f).ilike(f"%{search}%") for f in search_fields if hasattr(self.model, f)]
            if conditions:
                query = query.where(or_(*conditions))
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        if sort_by and hasattr(self.model, sort_by):
            sort_col = getattr(self.model, sort_by)
            query = query.order_by(sort_col.desc() if sort_order == "desc" else sort_col.asc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get(self, db: AsyncSession, id: str, eager_loads: list | None = None) -> ModelType:
        query = select(self.model).where(self.model.id == id)
        if eager_loads:
            for load in eager_loads:
                query = query.options(selectinload(load))
        result = await db.execute(query)
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError(f"{self.model.__name__} not found")
        return obj

    async def create(self, db: AsyncSession, data: CreateSchemaType | dict, commit: bool = True) -> ModelType:
        if isinstance(data, dict):
            create_data = data
        else:
            create_data = data.model_dump(exclude_unset=True)
        obj = self.model(**create_data)
        db.add(obj)
        await db.flush()
        if commit:
            await db.commit()
        return obj

    async def update(
        self, db: AsyncSession, id: str, data: UpdateSchemaType | dict, commit: bool = True
    ) -> ModelType:
        obj = await self.get(db, id)
        if isinstance(data, dict):
            update_data = data
        else:
            update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(obj, field):
                setattr(obj, field, value)
        await db.flush()
        if commit:
            await db.commit()
        await db.refresh(obj)
        return obj

    async def delete(self, db: AsyncSession, id: str, soft: bool = True, commit: bool = True) -> None:
        obj = await self.get(db, id)
        if soft and hasattr(obj, "is_deleted"):
            obj.is_deleted = True
        elif soft and hasattr(obj, "is_active"):
            obj.is_active = False
        else:
            await db.execute(sa_delete(self.model).where(self.model.id == id))
        await db.flush()
        if commit:
            await db.commit()
