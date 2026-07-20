from __future__ import annotations
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.core.audit import audit_service
from app.db.models.user import User
from app.db.models.support import Ticket, TicketCategory, TicketComment
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field


class TicketCreate(BaseModel):
    ticket_number: str
    subject: str
    description: str | None = None
    category_id: str | None = None
    priority: str = "medium"
    source: str | None = None
    customer_id: str | None = None
    assigned_to: str | None = None
    due_by: datetime | None = None
    organization_id: str = ""


class TicketUpdate(BaseModel):
    subject: str | None = None
    description: str | None = None
    category_id: str | None = None
    priority: str | None = None
    due_by: datetime | None = None


class TicketAssign(BaseModel):
    assignee_id: str


class TicketStatusUpdate(BaseModel):
    status: str


class TicketResponse(BaseModel):
    id: str
    ticket_number: str
    subject: str
    description: str | None = None
    category_id: str | None = None
    priority: str
    status: str
    source: str | None = None
    customer_id: str | None = None
    assigned_to: str | None = None
    due_by: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TicketCommentCreate(BaseModel):
    author_type: str
    author_id: str | None = None
    body: str
    is_internal: bool = False


class TicketCommentResponse(BaseModel):
    id: str
    ticket_id: str
    author_type: str
    author_id: str | None = None
    body: str
    is_internal: bool
    created_at: datetime


class TicketCategoryResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TicketDetailResponse(TicketResponse):
    comments: list[TicketCommentResponse]



router = APIRouter(prefix="/support", tags=["Support"])


@router.post("/tickets", response_model=TicketResponse, operation_id="create_ticket")
async def create_ticket(
    data: TicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    data_dict = data.model_dump()
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    data_dict["organization_id"] = org_id
    ticket = Ticket(**data_dict)
    db.add(ticket)
    await db.flush()
    await db.commit()
    await db.refresh(ticket)

    await audit_service.log(
        db, action="create", resource_type="ticket", resource_id=ticket.id,
        actor_id=current_user.id,
        details={"subject": ticket.subject, "priority": ticket.priority},
    )

    return TicketResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        subject=ticket.subject,
        description=ticket.description,
        category_id=ticket.category_id,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        customer_id=ticket.customer_id,
        assigned_to=ticket.assigned_to,
        due_by=ticket.due_by,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.get("/tickets", response_model=PaginatedResponse, operation_id="list_tickets")
async def list_tickets(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    assignee: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Ticket)

    if status:
        query = query.where(Ticket.status == status)
    if priority:
        query = query.where(Ticket.priority == priority)
    if assignee:
        query = query.where(Ticket.assigned_to == assignee)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Ticket.created_at.desc())

    result = await db.execute(query)
    tickets = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            TicketResponse(
                id=t.id,
                ticket_number=t.ticket_number,
                subject=t.subject,
                description=t.description,
                category_id=t.category_id,
                priority=t.priority,
                status=t.status,
                source=t.source,
                customer_id=t.customer_id,
                assigned_to=t.assigned_to,
                due_by=t.due_by,
                resolved_at=t.resolved_at,
                closed_at=t.closed_at,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in tickets
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketDetailResponse, operation_id="get_ticket")
async def get_ticket(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found")

    comments_result = await db.execute(
        select(TicketComment)
        .where(TicketComment.ticket_id == ticket_id)
        .order_by(TicketComment.created_at.asc())
    )
    comments = comments_result.scalars().all()

    return TicketDetailResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        subject=ticket.subject,
        description=ticket.description,
        category_id=ticket.category_id,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        customer_id=ticket.customer_id,
        assigned_to=ticket.assigned_to,
        due_by=ticket.due_by,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        comments=[
            TicketCommentResponse(
                id=c.id,
                ticket_id=c.ticket_id,
                author_type=c.author_type,
                author_id=c.author_id,
                body=c.body,
                is_internal=c.is_internal,
                created_at=c.created_at,
            )
            for c in comments
        ],
    )


@router.put("/tickets/{ticket_id}", response_model=TicketResponse, operation_id="update_ticket")
async def update_ticket(
    ticket_id: str,
    data: TicketUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(ticket, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(ticket)

    await audit_service.log(
        db, action="update", resource_type="ticket", resource_id=ticket.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return TicketResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        subject=ticket.subject,
        description=ticket.description,
        category_id=ticket.category_id,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        customer_id=ticket.customer_id,
        assigned_to=ticket.assigned_to,
        due_by=ticket.due_by,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.put("/tickets/{ticket_id}/assign", response_model=TicketResponse, operation_id="assign_ticket")
async def assign_ticket(
    ticket_id: str,
    data: TicketAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found")

    ticket.assigned_to = data.assignee_id

    await db.flush()
    await db.commit()
    await db.refresh(ticket)

    await audit_service.log(
        db, action="assign", resource_type="ticket", resource_id=ticket.id,
        actor_id=current_user.id, details={"assigned_to": data.assignee_id},
    )

    return TicketResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        subject=ticket.subject,
        description=ticket.description,
        category_id=ticket.category_id,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        customer_id=ticket.customer_id,
        assigned_to=ticket.assigned_to,
        due_by=ticket.due_by,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.put("/tickets/{ticket_id}/status", response_model=TicketResponse, operation_id="update_ticket_status")
async def update_ticket_status(
    ticket_id: str,
    data: TicketStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalar_one_or_none()
    if not ticket:
        raise NotFoundError("Ticket not found")

    ticket.status = data.status
    if data.status == "resolved":
        ticket.resolved_at = datetime.utcnow()
    elif data.status == "closed":
        ticket.closed_at = datetime.utcnow()

    await db.flush()
    await db.commit()
    await db.refresh(ticket)

    await audit_service.log(
        db, action="update_status", resource_type="ticket", resource_id=ticket.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    return TicketResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        subject=ticket.subject,
        description=ticket.description,
        category_id=ticket.category_id,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        customer_id=ticket.customer_id,
        assigned_to=ticket.assigned_to,
        due_by=ticket.due_by,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.post("/tickets/{ticket_id}/comments", response_model=TicketCommentResponse, operation_id="add_ticket_comment")
async def add_ticket_comment(
    ticket_id: str,
    data: TicketCommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    ticket_result = await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    if not ticket_result.scalar_one_or_none():
        raise NotFoundError("Ticket not found")

    comment = TicketComment(
        ticket_id=ticket_id,
        **data.model_dump(),
        created_at=datetime.utcnow(),
    )
    db.add(comment)
    await db.flush()
    await db.commit()
    await db.refresh(comment)

    return TicketCommentResponse(
        id=comment.id,
        ticket_id=comment.ticket_id,
        author_type=comment.author_type,
        author_id=comment.author_id,
        body=comment.body,
        is_internal=comment.is_internal,
        created_at=comment.created_at,
    )


@router.get("/ticket-categories", response_model=list[TicketCategoryResponse], operation_id="list_ticket_categories")
async def list_ticket_categories(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(TicketCategory).where(TicketCategory.is_active == True).order_by(TicketCategory.name.asc())
    )
    categories = result.scalars().all()

    return [
        TicketCategoryResponse(
            id=c.id,
            name=c.name,
            description=c.description,
            is_active=c.is_active,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in categories
    ]




