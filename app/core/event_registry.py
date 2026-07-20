from __future__ import annotations

from enum import Enum

# User events
USER_CREATED = "user.created"
USER_UPDATED = "user.updated"
USER_DELETED = "user.deleted"
USER_LOGIN = "user.login"
USER_LOGOUT = "user.logout"

# Organization events
ORGANIZATION_CREATED = "organization.created"
ORGANIZATION_UPDATED = "organization.updated"
ORGANIZATION_DELETED = "organization.deleted"

# Employee events
EMPLOYEE_CREATED = "employee.created"
EMPLOYEE_UPDATED = "employee.updated"
EMPLOYEE_DELETED = "employee.deleted"

# Order events
ORDER_CREATED = "order.created"
ORDER_UPDATED = "order.updated"
ORDER_CANCELLED = "order.cancelled"

# Invoice / Payment events
INVOICE_CREATED = "invoice.created"
PAYMENT_RECEIVED = "payment.received"

# Support ticket events
TICKET_CREATED = "ticket.created"
TICKET_UPDATED = "ticket.updated"
TICKET_CLOSED = "ticket.closed"

# Project events
PROJECT_CREATED = "project.created"
PROJECT_COMPLETED = "project.completed"

# Contract events
CONTRACT_CREATED = "contract.created"
CONTRACT_EXPIRING = "contract.expiring"
CONTRACT_RENEWED = "contract.renewed"

# Document events
DOCUMENT_UPLOADED = "document.uploaded"
DOCUMENT_SHARED = "document.shared"

# System events
ALERT_TRIGGERED = "alert.triggered"
REPORT_GENERATED = "report.generated"
SCHEDULED_TASK_RUN = "scheduled_task.run"

# Generic audit event
AUDIT_EVENT = "audit.event"


ALL_EVENT_TYPES = [
    USER_CREATED, USER_UPDATED, USER_DELETED, USER_LOGIN, USER_LOGOUT,
    ORGANIZATION_CREATED, ORGANIZATION_UPDATED, ORGANIZATION_DELETED,
    EMPLOYEE_CREATED, EMPLOYEE_UPDATED, EMPLOYEE_DELETED,
    ORDER_CREATED, ORDER_UPDATED, ORDER_CANCELLED,
    INVOICE_CREATED, PAYMENT_RECEIVED,
    TICKET_CREATED, TICKET_UPDATED, TICKET_CLOSED,
    PROJECT_CREATED, PROJECT_COMPLETED,
    CONTRACT_CREATED, CONTRACT_EXPIRING, CONTRACT_RENEWED,
    DOCUMENT_UPLOADED, DOCUMENT_SHARED,
    ALERT_TRIGGERED, REPORT_GENERATED, SCHEDULED_TASK_RUN,
    AUDIT_EVENT,
]


class EventSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


def get_all_event_types() -> list[str]:
    return list(ALL_EVENT_TYPES)
