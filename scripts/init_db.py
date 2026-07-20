#!/usr/bin/env python3
"""Initialize database schema and seed default data."""

import asyncio
import logging

from app.config.settings import get_settings
from app.db.base import Base
from app.db.models import *  # noqa: F403 — imports all 80+ models
from app.db.models.user import Role, Permission, User  # explicit imports for seed functions
from app.db.session import engine, async_session_factory
from app.core.security import hash_password

logger = logging.getLogger(__name__)
settings = get_settings()


async def create_tables():
    logger.info("Creating database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created successfully")


async def seed_default_roles():
    logger.info("Seeding default roles...")
    async with async_session_factory() as db:
        default_roles = [
            {"name": "super_admin", "description": "Full system access", "is_system_role": True, "priority": 100},
            {"name": "admin", "description": "Administrative access", "is_system_role": True, "priority": 80},
            {"name": "manager", "description": "Manager access", "is_system_role": True, "priority": 60},
            {"name": "user", "description": "Standard user access", "is_system_role": True, "priority": 40},
            {"name": "viewer", "description": "Read-only access", "is_system_role": True, "priority": 20},
        ]
        for role_data in default_roles:
            from sqlalchemy import select
            result = await db.execute(select(Role).where(Role.name == role_data["name"]))
            if not result.scalar_one_or_none():
                role = Role(**role_data)
                db.add(role)
        await db.commit()
    logger.info("Default roles seeded")


async def seed_default_permissions():
    logger.info("Seeding default permissions...")
    async with async_session_factory() as db:
        resources = [
            # Core
            "users", "roles", "permissions", "tenants", "audit_logs", "settings", "storage",
            # Organization
            "organizations", "divisions", "departments", "branches", "teams",
            # Employee
            "employees", "employment_histories", "skills", "certifications",
            # Customer
            "customers", "customer_segments", "customer_addresses", "customer_contacts",
            # Product
            "products", "product_categories", "product_variants", "product_attributes",
            # Vendor
            "vendors", "purchase_orders", "purchase_order_items",
            # Inventory
            "warehouses", "inventory", "stock_transfers",
            # Sales & Billing
            "sales_orders", "invoices", "payments",
            # Finance
            "accounts", "journal_entries", "budgets",
            # Accounting
            "fiscal_years", "tax_rates", "currencies", "payment_terms",
            # HRMS
            "leave_types", "leave_requests", "attendance", "timesheets", "payroll",
            # Recruitment
            "recruitment_requests", "candidates", "job_applications", "interviews",
            # Project
            "projects", "project_tasks", "project_milestones", "project_teams",
            # Support
            "tickets", "ticket_categories", "sla",
            # Contracts
            "contracts", "contract_line_items",
            # Documents
            "documents", "document_folders",
            # Assets
            "assets", "asset_categories",
            # Extra
            "workflows", "integrations", "notifications", "reports", "dashboards",
        ]
        actions = ["create", "read", "update", "delete", "list"]

        from sqlalchemy import select
        for resource in resources:
            for action in actions:
                result = await db.execute(
                    select(Permission).where(
                        (Permission.resource == resource) & (Permission.action == action)
                    )
                )
                if not result.scalar_one_or_none():
                    perm = Permission(
                        resource=resource,
                        action=action,
                        description=f"{action} on {resource}",
                    )
                    db.add(perm)
        await db.commit()
    logger.info("Default permissions seeded")


async def create_super_admin():
    logger.info("Creating super admin user...")
    async with async_session_factory() as db:
        from sqlalchemy import select
        result = await db.execute(select(User).where(User.email == "admin@platform.com"))
        if not result.scalar_one_or_none():
            admin = User(
                email="admin@platform.com",
                username="superadmin",
                password_hash=hash_password("Admin@123456"),
                first_name="Super",
                last_name="Admin",
                is_verified=True,
                created_by="system",
                updated_by="system",
            )
            db.add(admin)
            await db.flush()

            role_result = await db.execute(select(Role).where(Role.name == "super_admin"))
            role = role_result.scalar_one_or_none()
            if role:
                user_role = UserRole(
                    user_id=admin.id,
                    role_id=role.id,
                    assigned_by="system",
                )
                db.add(user_role)
            await db.commit()
            logger.info("Super admin created: admin@platform.com / Admin@123456")
        else:
            logger.info("Super admin already exists")


async def main():
    logging.basicConfig(level=logging.INFO)
    logger.info("Starting database initialization...")
    await create_tables()
    await seed_default_roles()
    await seed_default_permissions()
    await create_super_admin()
    logger.info("Database initialization complete!")


if __name__ == "__main__":
    asyncio.run(main())
