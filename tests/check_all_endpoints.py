"""Comprehensive integration test for all API endpoints.

Runs as a standalone script and reports pass/fail for every endpoint.
"""
import asyncio
import sys
import traceback
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import get_db
from app.config.settings import get_settings
from app.db.base import Base
from app.main import app

s = get_settings()
DB_URL = f"mysql+aiomysql://{s.db_user}:{s.db_password}@{s.db_host}:{s.db_port}/test_{s.db_database}"
engine = create_async_engine(DB_URL, poolclass=NullPool)
factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

passed, failed, skipped = [], [], []


async def call(c, method, url, headers=None, json=None):
    try:
        r = await c.request(method, url, headers=headers or {}, json=json or {})
        return r
    except BaseException:
        return None


def test(name, r, expected=None):
    if expected is None:
        expected = {200, 201, 204}
    if r is None:
        failed.append(f"{name}: EXCEPTION")
    elif r.status_code in expected:
        passed.append(name)
    elif r.status_code >= 500:
        failed.append(f"{name}: {r.status_code} (server error)")
    else:
        failed.append(f"{name}: {r.status_code}")


async def run():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r = await call(c, "POST", "/api/v1/auth/register", json={
            "email": "admin@test.com", "username": "admin",
            "password": "Admin@123", "first_name": "Admin", "last_name": "User",
        })
        test("register", r)
        if r and r.status_code in (200, 201):
            data = r.json()
            token = data.get("access_token") or ""
        else:
            token = ""
        h = {"Authorization": f"Bearer {token}"}
        uid = ""

        r = await call(c, "GET", "/api/v1/users/me", headers=h)
        if r and r.status_code < 400:
            uid = r.json().get("id", "")

        ht = {}

        for path in ["/health", "/live", "/ready"]:
            test(path, await call(c, "GET", path))

        r = await call(c, "POST", "/api/v1/organizations", headers=h, json={"name": "TestOrg"})
        test("create org", r)
        oid = r.json()["id"] if r and r.status_code in (200, 201) else ""
        if oid:
            h["X-Tenant-Id"] = oid

        r = await call(c, "GET", "/api/v1/users/me", headers=h)
        test("users/me", r)
        r = await call(c, "GET", "/api/v1/users", headers=h)
        test("users list", r)

        r = await call(c, "POST", "/api/v1/branches", headers=h, json={"name": "Main", "organization_id": oid})
        test("create branch", r)

        r = await call(c, "POST", "/api/v1/departments", headers=h, json={"name": "Eng", "organization_id": oid})
        test("create dept", r)

        if oid:
            r = await call(c, "POST", "/api/v1/customers", headers=h, json={"code": "C-001", "name": "Test", "type": "individual"})
            test("create customer", r)
            cid = r.json()["id"] if r and r.status_code in (200, 201) else ""

            r = await call(c, "POST", "/api/v1/products", headers=h, json={"sku": "P-001", "name": "Widget", "organization_id": oid})
            test("create product", r)
            pid = r.json()["id"] if r and r.status_code in (200, 201) else ""

            r = await call(c, "POST", "/api/v1/vendors", headers=h, json={"vendor_code": "V-001", "company_name": "SupplyCo", "organization_id": oid})
            test("create vendor", r)
            vid = r.json()["id"] if r and r.status_code in (200, 201) else ""

            r = await call(c, "POST", "/api/v1/warehouses", headers=h, json={"name": "WH-A", "code": "WHA", "organization_id": oid})
            test("create warehouse", r)

            r = await call(c, "POST", "/api/v1/employees", headers=h, json={"user_id": uid, "employee_code": "E-001", "employment_type": "full_time"})
            test("create employee", r)
            eid = r.json()["id"] if r and r.status_code in (200, 201) else ""

            r = await call(c, "POST", "/api/v1/projects", headers=h, json={"name": "Proj", "code": "PJ-001", "organization_id": oid})
            test("create project", r)
            pj_id = r.json()["id"] if r and r.status_code in (200, 201) else ""

            r = await call(c, "POST", "/api/v1/support/tickets", headers=h, json={"ticket_number": "T-001", "subject": "Bug"})
            test("create ticket", r)

            r = await call(c, "POST", "/api/v1/contracts", headers=h, json={"contract_number": "C-001", "title": "Svc", "start_date": "2026-07-01"})
            test("create contract", r)

            r = await call(c, "POST", "/api/v1/documents", headers=h, json={"name": "Rpt", "file_url": "https://s.com/d.pdf", "document_type": "report"})
            test("create document", r)

            r = await call(c, "POST", "/api/v1/assets", headers=h, json={"asset_code": "A-001", "name": "Laptop", "organization_id": oid})
            test("create asset", r)

            r = await call(c, "POST", "/api/v1/finance/accounts", headers=h, json={"account_code": "1000", "name": "Cash", "type": "asset"})
            test("create account", r)

            r = await call(c, "POST", "/api/v1/dashboards/", headers=h, json={"name": "Exec"})
            test("create dashboard", r)

            r = await call(c, "POST", "/api/v1/kpis/", headers=h, json={
                "name": "Rev", "metric_name": "r", "calculation_method": "sum",
                "data_source": "inv", "unit": "USD", "frequency": "monthly",
            })
            test("create KPI", r)

            r = await call(c, "POST", "/api/v1/reports/", headers=h, json={"name": "Sum", "report_type": "tabular", "data_source": "inv"})
            test("create report", r)

            r = await call(c, "POST", "/api/v1/datasets/", headers=h, json={"name": "Sales"})
            test("create dataset", r)

            r = await call(c, "POST", "/api/v1/alerts/rules", headers=h, json={
                "name": "High Error", "data_source": "l", "condition": "gt",
                "threshold": 5.0, "check_frequency": "60",
            })
            test("create alert rule", r)

            r = await call(c, "POST", "/api/v1/webhooks", headers=h, json={
                "name": "N", "url": "https://h.com/e", "events": ["o.c"],
            })
            test("create webhook", r)

            r = await call(c, "POST", "/api/v1/scheduler/tasks", headers=h, json={
                "name": "Daily", "task_type": "r", "cron_expression": "0 8 * * *",
            })
            test("create scheduled task", r)

            r = await call(c, "POST", "/api/v1/api-keys", headers=h, json={"name": "Test"})
            test("create API key", r)

            r = await call(c, "GET", "/api/v1/mfa/status", headers=h)
            test("mfa status", r)

            r = await call(c, "POST", "/api/v1/oauth/clients", headers=h, json={
                "client_name": "App", "redirect_uris": ["http://l/cb"],
            })
            test("create oauth client", r)

            r = await call(c, "GET", "/api/v1/auth/social/google/url")
            test("social google url", r)

            for path in ["org-summary", "user-stats", "sales-kpi", "finance-kpi", "hr-kpi"]:
                test(f"analytics/{path}", await call(c, "GET", f"/api/v1/analytics/{path}", headers=h))

            test("events list", await call(c, "GET", "/api/v1/events", headers=h))

            r = await call(c, "POST", "/api/v1/categories", headers=h, json={"name": "Elect", "organization_id": oid})
            test("create category", r)

            r = await call(c, "POST", "/api/v1/segments", headers=h, json={"name": "Prem"})
            test("create segment", r)

            r = await call(c, "POST", "/api/v1/attributes", headers=h, json={"name": "Color", "organization_id": oid})
            test("create attribute", r)

            r = await call(c, "POST", "/api/v1/hr/leave-types", headers=h, json={"name": "AL", "code": "AL", "days_per_year": 20})
            test("create leave type", r)

            r = await call(c, "POST", "/api/v1/hr/attendance", headers=h, json={"employee_id": eid, "date": "2026-07-20", "action": "in"})
            test("create attendance", r)

            r = await call(c, "POST", "/api/v1/hr/candidates", headers=h, json={"first_name": "H", "last_name": "M", "email": "h@m.com"})
            test("create candidate", r)

    total = len(passed) + len(failed)
    print(f"\n=== RESULTS ===")
    print(f"  Passed: {len(passed)}/{total}")
    print(f"  Failed: {len(failed)}/{total}")
    if failed:
        print(f"\n  Failed tests ({len(failed)}):")
        for f in failed[:20]:
            print(f"    {f}")
        if len(failed) > 20:
            print(f"    ... and {len(failed)-20} more")
    return len(failed) == 0


if __name__ == "__main__":
    success = asyncio.run(run())
    sys.exit(0 if success else 1)
