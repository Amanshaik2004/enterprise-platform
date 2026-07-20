from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_service
from app.db.models.sales import SalesOrder
from app.db.models.employee import Employee
from app.db.models.finance import JournalEntry, JournalEntryLine, Budget, BudgetLine
from app.db.models.user import User, UserSession
from app.db.models.hrms import LeaveRequest, Attendance
from app.db.models.organization import Organization, Department
from app.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AnalyticsService:
    async def get_user_stats(
        self, db: AsyncSession, user_id: str, period: str = "monthly"
    ) -> dict[str, Any]:
        cache_key = f"analytics:user_stats:{user_id}:{period}"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        now = datetime.utcnow()
        if period == "daily":
            since = now - timedelta(days=1)
        elif period == "weekly":
            since = now - timedelta(weeks=1)
        elif period == "monthly":
            since = now - timedelta(days=30)
        else:
            since = now - timedelta(days=365)

        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()

        session_query = select(func.count()).select_from(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.created_at >= since,
        )
        session_result = await db.execute(session_query)
        session_count = session_result.scalar() or 0

        last_session_query = (
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.created_at.desc())
            .limit(1)
        )
        last_session_result = await db.execute(last_session_query)
        last_session = last_session_result.scalar_one_or_none()

        result = {
            "user_id": user_id,
            "username": user.username if user else None,
            "email": user.email if user else None,
            "login_count": session_count,
            "last_active": last_session.created_at.isoformat() if last_session else None,
            "period": period,
        }

        await cache_service.async_set(cache_key, result, ttl=300)
        return result

    async def get_org_stats(self, db: AsyncSession, org_id: str) -> dict[str, Any]:
        cache_key = f"analytics:org_stats:{org_id}"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        user_count_result = await db.execute(
            select(func.count()).select_from(User).where(User.is_active == True)
        )
        user_count = user_count_result.scalar() or 0

        dept_count_result = await db.execute(
            select(func.count()).select_from(Department)
        )
        dept_count = dept_count_result.scalar() or 0

        emp_count_result = await db.execute(
            select(func.count()).select_from(Employee).where(Employee.is_active == True)
        )
        emp_count = emp_count_result.scalar() or 0

        order_count_result = await db.execute(
            select(func.count()).select_from(SalesOrder)
        )
        order_count = order_count_result.scalar() or 0

        result = {
            "org_id": org_id,
            "user_count": user_count,
            "department_count": dept_count,
            "employee_count": emp_count,
            "active_employee_count": emp_count,
            "sales_order_count": order_count,
        }

        await cache_service.async_set(cache_key, result, ttl=600)
        return result

    async def get_sales_kpi(
        self, db: AsyncSession, org_id: str, period: str = "monthly"
    ) -> dict[str, Any]:
        cache_key = f"analytics:sales_kpi:{org_id}:{period}"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        now = datetime.utcnow()
        if period == "daily":
            since = now - timedelta(days=1)
        elif period == "weekly":
            since = now - timedelta(weeks=1)
        elif period == "monthly":
            since = now - timedelta(days=30)
        elif period == "quarterly":
            since = now - timedelta(days=90)
        else:
            since = now - timedelta(days=365)

        revenue_result = await db.execute(
            select(func.sum(SalesOrder.total_amount))
            .where(
                SalesOrder.organization_id == org_id,
                SalesOrder.order_date >= since,
                SalesOrder.status != "cancelled",
            )
        )
        revenue = float(revenue_result.scalar() or 0)

        order_count_result = await db.execute(
            select(func.count())
            .select_from(SalesOrder)
            .where(
                SalesOrder.organization_id == org_id,
                SalesOrder.order_date >= since,
                SalesOrder.status != "cancelled",
            )
        )
        order_count = order_count_result.scalar() or 0

        avg_order_value = round(revenue / order_count, 2) if order_count > 0 else 0

        result = {
            "org_id": org_id,
            "period": period,
            "period_start": since.isoformat(),
            "period_end": now.isoformat(),
            "revenue": round(revenue, 2),
            "orders": order_count,
            "avg_order_value": avg_order_value,
        }

        await cache_service.async_set(cache_key, result, ttl=600)
        return result

    async def get_hr_kpi(
        self, db: AsyncSession, org_id: str, period: str = "monthly"
    ) -> dict[str, Any]:
        cache_key = f"analytics:hr_kpi:{org_id}:{period}"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        now = datetime.utcnow()
        if period == "daily":
            since = now - timedelta(days=1)
        elif period == "weekly":
            since = now - timedelta(weeks=1)
        elif period == "monthly":
            since = now - timedelta(days=30)
        elif period == "quarterly":
            since = now - timedelta(days=90)
        else:
            since = now - timedelta(days=365)

        headcount_result = await db.execute(
            select(func.count())
            .select_from(Employee)
            .where(Employee.is_active == True)
        )
        headcount = headcount_result.scalar() or 0

        leave_count_result = await db.execute(
            select(func.count())
            .select_from(LeaveRequest)
            .where(
                LeaveRequest.created_at >= since,
                LeaveRequest.status == "approved",
            )
        )
        leave_count = leave_count_result.scalar() or 0

        leave_days_result = await db.execute(
            select(func.sum(LeaveRequest.total_days))
            .select_from(LeaveRequest)
            .where(
                LeaveRequest.created_at >= since,
                LeaveRequest.status == "approved",
            )
        )
        leave_days = leave_days_result.scalar() or 0

        turnover = round((leave_count / max(headcount, 1)) * 100, 2) if headcount > 0 else 0

        result = {
            "org_id": org_id,
            "period": period,
            "headcount": headcount,
            "leave_requests": leave_count,
            "leave_days_used": leave_days,
            "leave_utilization": round(leave_days / max(headcount, 1), 2) if headcount > 0 else 0,
            "turnover_rate": turnover,
        }

        await cache_service.async_set(cache_key, result, ttl=600)
        return result

    async def get_finance_kpi(
        self, db: AsyncSession, org_id: str, period: str = "monthly"
    ) -> dict[str, Any]:
        cache_key = f"analytics:finance_kpi:{org_id}:{period}"
        cached = await cache_service.async_get(cache_key)
        if cached is not None:
            return cached

        now = datetime.utcnow()
        if period == "daily":
            since = now - timedelta(days=1)
        elif period == "weekly":
            since = now - timedelta(weeks=1)
        elif period == "monthly":
            since = now - timedelta(days=30)
        elif period == "quarterly":
            since = now - timedelta(days=90)
        else:
            since = now - timedelta(days=365)

        # Revenue from journal entries (credit entries to revenue accounts)
        revenue_result = await db.execute(
            select(func.coalesce(func.sum(JournalEntryLine.credit_amount), 0))
            .select_from(JournalEntryLine)
            .join(JournalEntry, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(
                JournalEntry.organization_id == org_id,
                JournalEntry.entry_date >= since.date() if hasattr(since, 'date') else True,
                JournalEntry.status == "posted",
            )
        )
        actual_revenue = float(revenue_result.scalar() or 0)

        # Budget
        budget_result = await db.execute(
            select(func.coalesce(func.sum(BudgetLine.planned_amount), 0))
            .select_from(BudgetLine)
            .join(Budget, BudgetLine.budget_id == Budget.id)
            .where(
                Budget.organization_id == org_id,
                Budget.start_date >= since.date() if hasattr(since, 'date') else True,
            )
        )
        budgeted_revenue = float(budget_result.scalar() or 0)

        expense_result = await db.execute(
            select(func.coalesce(func.sum(JournalEntryLine.debit_amount), 0))
            .select_from(JournalEntryLine)
            .join(JournalEntry, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(
                JournalEntry.organization_id == org_id,
                JournalEntry.entry_date >= since.date() if hasattr(since, 'date') else True,
                JournalEntry.status == "posted",
            )
        )
        actual_expenses = float(expense_result.scalar() or 0)

        expense_ratio = round(actual_expenses / max(actual_revenue, 1) * 100, 2)

        result = {
            "org_id": org_id,
            "period": period,
            "actual_revenue": round(actual_revenue, 2),
            "budgeted_revenue": round(budgeted_revenue, 2),
            "revenue_variance": round(actual_revenue - budgeted_revenue, 2),
            "revenue_variance_pct": round(
                ((actual_revenue - budgeted_revenue) / max(budgeted_revenue, 1)) * 100, 2
            ) if budgeted_revenue else 0,
            "actual_expenses": round(actual_expenses, 2),
            "expense_ratio": expense_ratio,
        }

        await cache_service.async_set(cache_key, result, ttl=600)
        return result


analytics_service = AnalyticsService()
