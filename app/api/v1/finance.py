from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.core.audit import audit_service
from app.db.models.user import User
from app.db.models.finance import Account, JournalEntry, JournalEntryLine, Budget, BudgetLine
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field




class AccountCreate(BaseModel):
    account_code: str
    name: str
    description: str | None = None
    type: str
    parent_id: str | None = None
    currency: str | None = None
    opening_balance: Decimal = Decimal(0)
    organization_id: str = ""


class AccountUpdate(BaseModel):
    account_code: str | None = None
    name: str | None = None
    description: str | None = None
    type: str | None = None
    parent_id: str | None = None
    is_active: bool | None = None
    currency: str | None = None


class AccountResponse(BaseModel):
    id: str
    account_code: str
    name: str
    description: str | None = None
    type: str
    parent_id: str | None = None
    is_active: bool
    currency: str | None = None
    opening_balance: Decimal
    current_balance: Decimal
    created_at: datetime
    updated_at: datetime


class JournalEntryLineCreate(BaseModel):
    account_id: str
    debit_amount: Decimal = Decimal(0)
    credit_amount: Decimal = Decimal(0)
    description: str | None = None


class JournalEntryCreate(BaseModel):
    entry_number: str
    entry_date: date
    description: str | None = None
    reference_type: str | None = None
    reference_id: str | None = None
    lines: list[JournalEntryLineCreate]


class JournalEntryLineResponse(BaseModel):
    id: str
    account_id: str
    debit_amount: Decimal
    credit_amount: Decimal
    description: str | None = None


class JournalEntryListResponse(BaseModel):
    id: str
    entry_number: str
    entry_date: date
    description: str | None = None
    reference_type: str | None = None
    reference_id: str | None = None
    status: str
    posted_by: str | None = None
    posted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class JournalEntryResponse(JournalEntryListResponse):
    lines: list[JournalEntryLineResponse]


class BudgetLineCreate(BaseModel):
    account_id: str
    planned_amount: Decimal


class BudgetLineUpdate(BaseModel):
    account_id: str
    planned_amount: Decimal


class BudgetCreate(BaseModel):
    name: str
    fiscal_year: str
    start_date: date
    end_date: date
    lines: list[BudgetLineCreate]


class BudgetUpdate(BaseModel):
    name: str | None = None
    fiscal_year: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None
    lines: list[BudgetLineUpdate] | None = None


class BudgetLineResponse(BaseModel):
    id: str
    account_id: str
    planned_amount: Decimal
    actual_amount: Decimal


class BudgetListResponse(BaseModel):
    id: str
    name: str
    fiscal_year: str
    start_date: date
    end_date: date
    status: str
    created_at: datetime
    updated_at: datetime


class BudgetResponse(BudgetListResponse):
    lines: list[BudgetLineResponse]



router = APIRouter(prefix="/finance", tags=["Finance"])


@router.get("/accounts", response_model=PaginatedResponse, operation_id="list_accounts")
async def list_accounts(
    pagination: dict = Depends(pagination_params),
    type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Account)

    if type:
        query = query.where(Account.type == type)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Account.account_code.asc())

    result = await db.execute(query)
    accounts = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            AccountResponse(
                id=a.id,
                account_code=a.account_code,
                name=a.name,
                description=a.description,
                type=a.type,
                parent_id=a.parent_id,
                is_active=a.is_active,
                currency=a.currency,
                opening_balance=a.opening_balance,
                current_balance=a.current_balance,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in accounts
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/accounts", response_model=AccountResponse, operation_id="create_account")
async def create_account(
    data: AccountCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Account).where(Account.account_code == data.account_code))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Account with code {data.account_code} already exists")

    data_dict = data.model_dump()
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    data_dict["organization_id"] = org_id
    account = Account(**data_dict)
    db.add(account)
    await db.flush()
    await db.commit()
    await db.refresh(account)

    await audit_service.log(
        db, action="create", resource_type="account", resource_id=account.id,
        actor_id=current_user.id, details={"account_code": account.account_code, "name": account.name},
    )

    return AccountResponse(
        id=account.id,
        account_code=account.account_code,
        name=account.name,
        description=account.description,
        type=account.type,
        parent_id=account.parent_id,
        is_active=account.is_active,
        currency=account.currency,
        opening_balance=account.opening_balance,
        current_balance=account.current_balance,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


@router.get("/accounts/{account_id}", response_model=AccountResponse, operation_id="get_account")
async def get_account(
    account_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise NotFoundError("Account not found")

    return AccountResponse(
        id=account.id,
        account_code=account.account_code,
        name=account.name,
        description=account.description,
        type=account.type,
        parent_id=account.parent_id,
        is_active=account.is_active,
        currency=account.currency,
        opening_balance=account.opening_balance,
        current_balance=account.current_balance,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


@router.put("/accounts/{account_id}", response_model=AccountResponse, operation_id="update_account")
async def update_account(
    account_id: str,
    data: AccountUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise NotFoundError("Account not found")

    if data.account_code and data.account_code != account.account_code:
        existing = await db.execute(select(Account).where(Account.account_code == data.account_code))
        if existing.scalar_one_or_none():
            raise ConflictError(f"Account with code {data.account_code} already exists")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(account, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(account)

    await audit_service.log(
        db, action="update", resource_type="account", resource_id=account.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return AccountResponse(
        id=account.id,
        account_code=account.account_code,
        name=account.name,
        description=account.description,
        type=account.type,
        parent_id=account.parent_id,
        is_active=account.is_active,
        currency=account.currency,
        opening_balance=account.opening_balance,
        current_balance=account.current_balance,
        created_at=account.created_at,
        updated_at=account.updated_at,
    )


@router.delete("/accounts/{account_id}", response_model=APIResponse, operation_id="delete_account")
async def delete_account(
    account_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise NotFoundError("Account not found")

    await db.delete(account)
    await db.commit()

    await audit_service.log(
        db, action="delete", resource_type="account", resource_id=account_id,
        actor_id=current_user.id,
    )

    return APIResponse(message="Account deleted successfully")


@router.post("/journal-entries", response_model=JournalEntryResponse, operation_id="create_journal_entry")
async def create_journal_entry(
    data: JournalEntryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    total_debit = sum(line.debit_amount for line in data.lines)
    total_credit = sum(line.credit_amount for line in data.lines)
    if total_debit != total_credit:
        raise ConflictError("Total debits must equal total credits")

    entry = JournalEntry(
        entry_number=data.entry_number,
        entry_date=data.entry_date,
        description=data.description,
        reference_type=data.reference_type,
        reference_id=data.reference_id,
    )
    db.add(entry)
    await db.flush()

    for line_data in data.lines:
        line = JournalEntryLine(
            journal_entry_id=entry.id,
            account_id=line_data.account_id,
            debit_amount=line_data.debit_amount,
            credit_amount=line_data.credit_amount,
            description=line_data.description,
        )
        db.add(line)

    await db.commit()
    await db.refresh(entry)

    lines_result = await db.execute(
        select(JournalEntryLine).where(JournalEntryLine.journal_entry_id == entry.id)
    )
    lines = lines_result.scalars().all()

    await audit_service.log(
        db, action="create", resource_type="journal_entry", resource_id=entry.id,
        actor_id=current_user.id, details={"entry_number": entry.entry_number},
    )

    return JournalEntryResponse(
        id=entry.id,
        entry_number=entry.entry_number,
        entry_date=entry.entry_date,
        description=entry.description,
        reference_type=entry.reference_type,
        reference_id=entry.reference_id,
        status=entry.status,
        posted_by=entry.posted_by,
        posted_at=entry.posted_at,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        lines=[
            JournalEntryLineResponse(
                id=l.id,
                account_id=l.account_id,
                debit_amount=l.debit_amount,
                credit_amount=l.credit_amount,
                description=l.description,
            )
            for l in lines
        ],
    )


@router.get("/journal-entries", response_model=PaginatedResponse, operation_id="list_journal_entries")
async def list_journal_entries(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    entry_date_from: date | None = Query(default=None),
    entry_date_to: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(JournalEntry)

    if status:
        query = query.where(JournalEntry.status == status)
    if entry_date_from:
        query = query.where(JournalEntry.entry_date >= entry_date_from)
    if entry_date_to:
        query = query.where(JournalEntry.entry_date <= entry_date_to)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(JournalEntry.entry_date.desc())

    result = await db.execute(query)
    entries = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            JournalEntryListResponse(
                id=e.id,
                entry_number=e.entry_number,
                entry_date=e.entry_date,
                description=e.description,
                reference_type=e.reference_type,
                reference_id=e.reference_id,
                status=e.status,
                posted_by=e.posted_by,
                posted_at=e.posted_at,
                created_at=e.created_at,
                updated_at=e.updated_at,
            )
            for e in entries
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/journal-entries/{entry_id}", response_model=JournalEntryResponse, operation_id="get_journal_entry")
async def get_journal_entry(
    entry_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(JournalEntry).where(JournalEntry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise NotFoundError("Journal entry not found")

    lines_result = await db.execute(
        select(JournalEntryLine).where(JournalEntryLine.journal_entry_id == entry.id)
    )
    lines = lines_result.scalars().all()

    return JournalEntryResponse(
        id=entry.id,
        entry_number=entry.entry_number,
        entry_date=entry.entry_date,
        description=entry.description,
        reference_type=entry.reference_type,
        reference_id=entry.reference_id,
        status=entry.status,
        posted_by=entry.posted_by,
        posted_at=entry.posted_at,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        lines=[
            JournalEntryLineResponse(
                id=l.id,
                account_id=l.account_id,
                debit_amount=l.debit_amount,
                credit_amount=l.credit_amount,
                description=l.description,
            )
            for l in lines
        ],
    )


@router.post("/journal-entries/{entry_id}/post", response_model=JournalEntryResponse, operation_id="post_journal_entry")
async def post_journal_entry(
    entry_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(JournalEntry).where(JournalEntry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise NotFoundError("Journal entry not found")

    if entry.status == "posted":
        raise ConflictError("Journal entry is already posted")

    total_debit = 0
    total_credit = 0
    lines_result = await db.execute(
        select(JournalEntryLine).where(JournalEntryLine.journal_entry_id == entry.id)
    )
    lines = lines_result.scalars().all()
    for line in lines:
        total_debit += line.debit_amount
        total_credit += line.credit_amount

    if total_debit != total_credit:
        raise ConflictError("Cannot post entry: debits and credits are not balanced")

    entry.status = "posted"
    entry.posted_by = current_user.id
    entry.posted_at = datetime.utcnow()

    for line in lines:
        stmt = (
            sa_update(Account)
            .where(Account.id == line.account_id)
            .values(
                current_balance=Account.current_balance + line.debit_amount - line.credit_amount
            )
        )
        await db.execute(stmt)

    await db.flush()
    await db.commit()
    await db.refresh(entry)

    await audit_service.log(
        db, action="post", resource_type="journal_entry", resource_id=entry.id,
        actor_id=current_user.id, details={"entry_number": entry.entry_number},
    )

    return JournalEntryResponse(
        id=entry.id,
        entry_number=entry.entry_number,
        entry_date=entry.entry_date,
        description=entry.description,
        reference_type=entry.reference_type,
        reference_id=entry.reference_id,
        status=entry.status,
        posted_by=entry.posted_by,
        posted_at=entry.posted_at,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
        lines=[
            JournalEntryLineResponse(
                id=l.id,
                account_id=l.account_id,
                debit_amount=l.debit_amount,
                credit_amount=l.credit_amount,
                description=l.description,
            )
            for l in lines
        ],
    )


@router.post("/budgets", response_model=BudgetResponse, operation_id="create_budget")
async def create_budget(
    data: BudgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    budget = Budget(
        name=data.name,
        fiscal_year=data.fiscal_year,
        start_date=data.start_date,
        end_date=data.end_date,
    )
    db.add(budget)
    await db.flush()

    for line_data in data.lines:
        line = BudgetLine(
            budget_id=budget.id,
            account_id=line_data.account_id,
            planned_amount=line_data.planned_amount,
            actual_amount=0,
        )
        db.add(line)

    await db.commit()
    await db.refresh(budget)

    lines_result = await db.execute(
        select(BudgetLine).where(BudgetLine.budget_id == budget.id)
    )
    lines = lines_result.scalars().all()

    await audit_service.log(
        db, action="create", resource_type="budget", resource_id=budget.id,
        actor_id=current_user.id, details={"name": budget.name, "fiscal_year": budget.fiscal_year},
    )

    return BudgetResponse(
        id=budget.id,
        name=budget.name,
        fiscal_year=budget.fiscal_year,
        start_date=budget.start_date,
        end_date=budget.end_date,
        status=budget.status,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
        lines=[
            BudgetLineResponse(
                id=l.id,
                account_id=l.account_id,
                planned_amount=l.planned_amount,
                actual_amount=l.actual_amount,
            )
            for l in lines
        ],
    )


@router.get("/budgets", response_model=PaginatedResponse, operation_id="list_budgets")
async def list_budgets(
    pagination: dict = Depends(pagination_params),
    fiscal_year: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Budget)

    if fiscal_year:
        query = query.where(Budget.fiscal_year == fiscal_year)
    if status:
        query = query.where(Budget.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Budget.fiscal_year.desc())

    result = await db.execute(query)
    budgets = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            BudgetListResponse(
                id=b.id,
                name=b.name,
                fiscal_year=b.fiscal_year,
                start_date=b.start_date,
                end_date=b.end_date,
                status=b.status,
                created_at=b.created_at,
                updated_at=b.updated_at,
            )
            for b in budgets
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/budgets/{budget_id}", response_model=BudgetResponse, operation_id="get_budget")
async def get_budget(
    budget_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Budget).where(Budget.id == budget_id))
    budget = result.scalar_one_or_none()
    if not budget:
        raise NotFoundError("Budget not found")

    lines_result = await db.execute(
        select(BudgetLine).where(BudgetLine.budget_id == budget.id)
    )
    lines = lines_result.scalars().all()

    return BudgetResponse(
        id=budget.id,
        name=budget.name,
        fiscal_year=budget.fiscal_year,
        start_date=budget.start_date,
        end_date=budget.end_date,
        status=budget.status,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
        lines=[
            BudgetLineResponse(
                id=l.id,
                account_id=l.account_id,
                planned_amount=l.planned_amount,
                actual_amount=l.actual_amount,
            )
            for l in lines
        ],
    )


@router.put("/budgets/{budget_id}", response_model=BudgetResponse, operation_id="update_budget")
async def update_budget(
    budget_id: str,
    data: BudgetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Budget).where(Budget.id == budget_id))
    budget = result.scalar_one_or_none()
    if not budget:
        raise NotFoundError("Budget not found")

    updates = data.model_dump(exclude_unset=True, exclude={"lines"})
    for field, value in updates.items():
        setattr(budget, field, value)

    if data.lines is not None:
        existing_lines = await db.execute(
            select(BudgetLine).where(BudgetLine.budget_id == budget.id)
        )
        for el in existing_lines.scalars().all():
            await db.delete(el)

        for line_data in data.lines:
            line = BudgetLine(
                budget_id=budget.id,
                account_id=line_data.account_id,
                planned_amount=line_data.planned_amount,
                actual_amount=0,
            )
            db.add(line)

    await db.flush()
    await db.commit()
    await db.refresh(budget)

    lines_result = await db.execute(
        select(BudgetLine).where(BudgetLine.budget_id == budget.id)
    )
    lines = lines_result.scalars().all()

    await audit_service.log(
        db, action="update", resource_type="budget", resource_id=budget.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return BudgetResponse(
        id=budget.id,
        name=budget.name,
        fiscal_year=budget.fiscal_year,
        start_date=budget.start_date,
        end_date=budget.end_date,
        status=budget.status,
        created_at=budget.created_at,
        updated_at=budget.updated_at,
        lines=[
            BudgetLineResponse(
                id=l.id,
                account_id=l.account_id,
                planned_amount=l.planned_amount,
                actual_amount=l.actual_amount,
            )
            for l in lines
        ],
    )

