import logging

from fastapi import APIRouter

from app.api.v1 import auth, users, oauth, social
from app.api.v1 import (
    organization, employee, customer, product, inventory, sales,
    finance, hrms, project, support, contract, document, asset, vendor,
    api_keys, mfa,
)
from app.api.v1 import webhooks, events, scheduler
from app.api.v1 import dashboards, kpis, reports, datasets, alerts, analytics

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1")

# Core modules
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(organization.router)
router.include_router(organization.department_router)
router.include_router(organization.branch_router)
router.include_router(organization.team_router)
router.include_router(employee.router)
router.include_router(customer.router)
router.include_router(customer.segment_router)
router.include_router(customer.contact_router)
router.include_router(customer.interaction_router)
router.include_router(product.router)
router.include_router(product.category_router)
router.include_router(product.variant_router)
router.include_router(product.attribute_router)
router.include_router(inventory.router)
router.include_router(inventory.inventory_router)
router.include_router(sales.router)
router.include_router(sales.invoice_router)
router.include_router(sales.payment_router)

# Enterprise modules
router.include_router(finance.router)
router.include_router(hrms.router)
router.include_router(project.router)
router.include_router(support.router)
router.include_router(contract.router)
router.include_router(document.router)
router.include_router(asset.router)
router.include_router(vendor.router)
router.include_router(api_keys.router)
router.include_router(mfa.router)
router.include_router(oauth.router)
router.include_router(social.router)

# Intelligence modules
router.include_router(dashboards.router)
router.include_router(kpis.router)
router.include_router(reports.router)
router.include_router(datasets.router)
router.include_router(alerts.router)
router.include_router(analytics.router)

# Event system modules
router.include_router(webhooks.router)
router.include_router(events.router)
router.include_router(scheduler.router)

# Lazy-load optional route modules to avoid circular imports
_optional_routes = ["workflows", "integrations", "notifications"]
for _mod_name in _optional_routes:
    try:
        _mod = __import__(f"app.api.v1.{_mod_name}", fromlist=["router"])
        router.include_router(_mod.router)
    except (ImportError, Exception) as e:
        logger.debug("Optional route module '%s' not loaded: %s", _mod_name, e)
