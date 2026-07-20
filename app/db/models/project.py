from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Project(BaseModel, UUIDMixin):
    __tablename__ = "projects"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    start_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    end_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="planning", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(VARCHAR(20), default="medium", nullable=False)
    budget: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    project_manager_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    department_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    customer_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    is_billable: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)

    tasks: Mapped[list["ProjectTask"]] = relationship(lazy="noload", back_populates="project", cascade="all, delete-orphan")
    milestones: Mapped[list["ProjectMilestone"]] = relationship(lazy="noload", back_populates="project", cascade="all, delete-orphan")
    team: Mapped[list["ProjectTeam"]] = relationship(lazy="noload", back_populates="project", cascade="all, delete-orphan")


class ProjectTask(BaseModel, UUIDMixin):
    __tablename__ = "project_tasks"

    project_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_task_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("project_tasks.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    assignee_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(VARCHAR(20), default="todo", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(VARCHAR(20), default="medium", nullable=False)
    start_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    due_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    estimated_hours: Mapped[float | None] = mapped_column(nullable=True)
    actual_hours: Mapped[float | None] = mapped_column(nullable=True)
    milestone_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True
    )

    project: Mapped["Project"] = relationship(lazy="noload", back_populates="tasks")
    parent_task: Mapped["ProjectTask | None"] = relationship(lazy="noload", back_populates="subtasks", remote_side="ProjectTask.id")
    subtasks: Mapped[list["ProjectTask"]] = relationship(lazy="noload", back_populates="parent_task")


class ProjectMilestone(BaseModel, UUIDMixin):
    __tablename__ = "project_milestones"

    project_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    due_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="pending", nullable=False, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)

    project: Mapped["Project"] = relationship(lazy="noload", back_populates="milestones")


class ProjectTeam(BaseModel, UUIDMixin):
    __tablename__ = "project_team"

    project_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    allocation_percent: Mapped[float | None] = mapped_column(nullable=True)

    project: Mapped["Project"] = relationship(lazy="noload", back_populates="team")


__all__ = [
    "Project",
    "ProjectTask",
    "ProjectMilestone",
    "ProjectTeam",
]
