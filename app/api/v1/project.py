from datetime import date, datetime
from decimal import Decimal
from typing import Any, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.core.audit import audit_service
from app.db.models.user import User
from app.db.models.project import Project, ProjectTask, ProjectMilestone, ProjectTeam
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field




class ProjectCreate(BaseModel):
    name: str
    code: str
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    priority: str = "medium"
    budget: Decimal | None = None
    project_manager_id: str | None = None
    department_id: str | None = None
    customer_id: str | None = None
    is_billable: bool = False
    organization_id: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None
    priority: str | None = None
    budget: Decimal | None = None
    project_manager_id: str | None = None
    department_id: str | None = None
    customer_id: str | None = None
    is_billable: bool | None = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    code: str
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str
    priority: str
    budget: Decimal | None = None
    project_manager_id: str | None = None
    department_id: str | None = None
    customer_id: str | None = None
    is_billable: bool
    created_at: datetime
    updated_at: datetime


class ProjectTaskCreate(BaseModel):
    parent_task_id: str | None = None
    name: str
    description: str | None = None
    assignee_id: str | None = None
    priority: str = "medium"
    start_date: date | None = None
    due_date: date | None = None
    estimated_hours: float | None = None
    milestone_id: str | None = None


class ProjectTaskResponse(BaseModel):
    id: str
    project_id: str
    parent_task_id: str | None = None
    name: str
    description: str | None = None
    assignee_id: str | None = None
    status: str
    priority: str
    start_date: date | None = None
    due_date: date | None = None
    estimated_hours: float | None = None
    actual_hours: float | None = None
    milestone_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectMilestoneCreate(BaseModel):
    name: str
    description: str | None = None
    due_date: date | None = None


class ProjectMilestoneResponse(BaseModel):
    id: str
    project_id: str
    name: str
    description: str | None = None
    due_date: date | None = None
    status: str
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ProjectTeamAdd(BaseModel):
    employee_id: str
    role: str
    allocation_percent: float | None = None


class ProjectTeamResponse(BaseModel):
    id: str
    project_id: str
    employee_id: str
    role: str
    allocation_percent: float | None = None
    created_at: datetime
    updated_at: datetime


class TaskStatusUpdate(BaseModel):
    status: str
    actual_hours: float | None = None


class ProjectDetailResponse(ProjectResponse):
    tasks: list
    milestones: list


router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, operation_id="create_project")
async def create_project(
    data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Project).where(Project.code == data.code))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Project with code {data.code} already exists")

    project = Project(**data.model_dump())
    db.add(project)
    await db.flush()
    await db.commit()
    await db.refresh(project)

    await audit_service.log(
        db, action="create", resource_type="project", resource_id=project.id,
        actor_id=current_user.id, details={"code": project.code, "name": project.name},
    )

    return ProjectResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        description=project.description,
        start_date=project.start_date,
        end_date=project.end_date,
        status=project.status,
        priority=project.priority,
        budget=project.budget,
        project_manager_id=project.project_manager_id,
        department_id=project.department_id,
        customer_id=project.customer_id,
        is_billable=project.is_billable,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("", response_model=PaginatedResponse, operation_id="list_projects")
async def list_projects(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Project)

    if status:
        query = query.where(Project.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Project.created_at.desc())

    result = await db.execute(query)
    projects = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            ProjectResponse(
                id=p.id,
                name=p.name,
                code=p.code,
                description=p.description,
                start_date=p.start_date,
                end_date=p.end_date,
                status=p.status,
                priority=p.priority,
                budget=p.budget,
                project_manager_id=p.project_manager_id,
                department_id=p.department_id,
                customer_id=p.customer_id,
                is_billable=p.is_billable,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
            for p in projects
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{project_id}", response_model=ProjectDetailResponse, operation_id="get_project")
async def get_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise NotFoundError("Project not found")

    tasks_result = await db.execute(
        select(ProjectTask).where(ProjectTask.project_id == project.id).order_by(ProjectTask.created_at.desc())
    )
    tasks = tasks_result.scalars().all()

    milestones_result = await db.execute(
        select(ProjectMilestone).where(ProjectMilestone.project_id == project.id).order_by(ProjectMilestone.due_date.asc())
    )
    milestones = milestones_result.scalars().all()

    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        description=project.description,
        start_date=project.start_date,
        end_date=project.end_date,
        status=project.status,
        priority=project.priority,
        budget=project.budget,
        project_manager_id=project.project_manager_id,
        department_id=project.department_id,
        customer_id=project.customer_id,
        is_billable=project.is_billable,
        created_at=project.created_at,
        updated_at=project.updated_at,
        tasks=[
            ProjectTaskResponse(
                id=t.id,
                project_id=t.project_id,
                parent_task_id=t.parent_task_id,
                name=t.name,
                description=t.description,
                assignee_id=t.assignee_id,
                status=t.status,
                priority=t.priority,
                start_date=t.start_date,
                due_date=t.due_date,
                estimated_hours=t.estimated_hours,
                actual_hours=t.actual_hours,
                milestone_id=t.milestone_id,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in tasks
        ],
        milestones=[
            ProjectMilestoneResponse(
                id=m.id,
                project_id=m.project_id,
                name=m.name,
                description=m.description,
                due_date=m.due_date,
                status=m.status,
                completed_at=m.completed_at,
                created_at=m.created_at,
                updated_at=m.updated_at,
            )
            for m in milestones
        ],
    )


@router.put("/{project_id}", response_model=ProjectResponse, operation_id="update_project")
async def update_project(
    project_id: str,
    data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise NotFoundError("Project not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(project, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(project)

    await audit_service.log(
        db, action="update", resource_type="project", resource_id=project.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return ProjectResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        description=project.description,
        start_date=project.start_date,
        end_date=project.end_date,
        status=project.status,
        priority=project.priority,
        budget=project.budget,
        project_manager_id=project.project_manager_id,
        department_id=project.department_id,
        customer_id=project.customer_id,
        is_billable=project.is_billable,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.delete("/{project_id}", response_model=APIResponse, operation_id="delete_project")
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise NotFoundError("Project not found")

    await db.delete(project)
    await db.commit()

    await audit_service.log(
        db, action="delete", resource_type="project", resource_id=project_id,
        actor_id=current_user.id,
    )

    return APIResponse(message="Project deleted successfully")


@router.post("/{project_id}/milestones", response_model=ProjectMilestoneResponse, operation_id="create_project_milestone")
async def create_project_milestone(
    project_id: str,
    data: ProjectMilestoneCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    milestone = ProjectMilestone(project_id=project_id, **data.model_dump())
    db.add(milestone)
    await db.flush()
    await db.commit()
    await db.refresh(milestone)

    return ProjectMilestoneResponse(
        id=milestone.id,
        project_id=milestone.project_id,
        name=milestone.name,
        description=milestone.description,
        due_date=milestone.due_date,
        status=milestone.status,
        completed_at=milestone.completed_at,
        created_at=milestone.created_at,
        updated_at=milestone.updated_at,
    )


@router.get("/{project_id}/milestones", response_model=list[ProjectMilestoneResponse], operation_id="list_project_milestones")
async def list_project_milestones(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    result = await db.execute(
        select(ProjectMilestone)
        .where(ProjectMilestone.project_id == project_id)
        .order_by(ProjectMilestone.due_date.asc())
    )
    milestones = result.scalars().all()

    return [
        ProjectMilestoneResponse(
            id=m.id,
            project_id=m.project_id,
            name=m.name,
            description=m.description,
            due_date=m.due_date,
            status=m.status,
            completed_at=m.completed_at,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )
        for m in milestones
    ]


@router.post("/{project_id}/tasks", response_model=ProjectTaskResponse, operation_id="create_project_task")
async def create_project_task(
    project_id: str,
    data: ProjectTaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    task = ProjectTask(project_id=project_id, **data.model_dump())
    db.add(task)
    await db.flush()
    await db.commit()
    await db.refresh(task)

    return ProjectTaskResponse(
        id=task.id,
        project_id=task.project_id,
        parent_task_id=task.parent_task_id,
        name=task.name,
        description=task.description,
        assignee_id=task.assignee_id,
        status=task.status,
        priority=task.priority,
        start_date=task.start_date,
        due_date=task.due_date,
        estimated_hours=task.estimated_hours,
        actual_hours=task.actual_hours,
        milestone_id=task.milestone_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.get("/{project_id}/tasks", response_model=list[ProjectTaskResponse], operation_id="list_project_tasks")
async def list_project_tasks(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    result = await db.execute(
        select(ProjectTask)
        .where(ProjectTask.project_id == project_id)
        .order_by(ProjectTask.created_at.desc())
    )
    tasks = result.scalars().all()

    return [
        ProjectTaskResponse(
            id=t.id,
            project_id=t.project_id,
            parent_task_id=t.parent_task_id,
            name=t.name,
            description=t.description,
            assignee_id=t.assignee_id,
            status=t.status,
            priority=t.priority,
            start_date=t.start_date,
            due_date=t.due_date,
            estimated_hours=t.estimated_hours,
            actual_hours=t.actual_hours,
            milestone_id=t.milestone_id,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in tasks
    ]


@router.put("/tasks/{task_id}/status", response_model=ProjectTaskResponse, operation_id="update_task_status")
async def update_task_status(
    task_id: str,
    data: TaskStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(ProjectTask).where(ProjectTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise NotFoundError("Task not found")

    task.status = data.status
    if data.actual_hours is not None:
        task.actual_hours = data.actual_hours

    await db.flush()
    await db.commit()
    await db.refresh(task)

    await audit_service.log(
        db, action="update_status", resource_type="project_task", resource_id=task.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    return ProjectTaskResponse(
        id=task.id,
        project_id=task.project_id,
        parent_task_id=task.parent_task_id,
        name=task.name,
        description=task.description,
        assignee_id=task.assignee_id,
        status=task.status,
        priority=task.priority,
        start_date=task.start_date,
        due_date=task.due_date,
        estimated_hours=task.estimated_hours,
        actual_hours=task.actual_hours,
        milestone_id=task.milestone_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.post("/{project_id}/team", response_model=ProjectTeamResponse, operation_id="add_project_team_member")
async def add_project_team_member(
    project_id: str,
    data: ProjectTeamAdd,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    existing = await db.execute(
        select(ProjectTeam).where(
            ProjectTeam.project_id == project_id,
            ProjectTeam.employee_id == data.employee_id,
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Team member already added to project")

    team = ProjectTeam(project_id=project_id, **data.model_dump())
    db.add(team)
    await db.flush()
    await db.commit()
    await db.refresh(team)

    return ProjectTeamResponse(
        id=team.id,
        project_id=team.project_id,
        employee_id=team.employee_id,
        role=team.role,
        allocation_percent=team.allocation_percent,
        created_at=team.created_at,
        updated_at=team.updated_at,
    )


@router.get("/{project_id}/team", response_model=list[ProjectTeamResponse], operation_id="list_project_team")
async def list_project_team(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project_result = await db.execute(select(Project).where(Project.id == project_id))
    if not project_result.scalar_one_or_none():
        raise NotFoundError("Project not found")

    result = await db.execute(
        select(ProjectTeam)
        .where(ProjectTeam.project_id == project_id)
        .order_by(ProjectTeam.role.asc())
    )
    team = result.scalars().all()

    return [
        ProjectTeamResponse(
            id=t.id,
            project_id=t.project_id,
            employee_id=t.employee_id,
            role=t.role,
            allocation_percent=t.allocation_percent,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in team
    ]

