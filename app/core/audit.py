import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.db.models.audit import AuditLog

logger = logging.getLogger(__name__)
settings = get_settings()


class AuditService:
    async def log(
        self,
        db: AsyncSession,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        actor_id: str | None = None,
        actor_type: str | None = None,
        actor_ip: str | None = None,
        actor_user_agent: str | None = None,
        details: dict[str, Any] | None = None,
        changes: dict[str, Any] | None = None,
        status: str = "success",
        severity: str = "info",
        correlation_id: str | None = None,
        session_id: str | None = None,
        request_id: str | None = None,
        duration_ms: int | None = None,
        resource_tenant_id: str | None = None,
    ) -> AuditLog:
        if (
            resource_type in settings.compliance_audit_exclude_paths
            or action in settings.compliance_audit_exclude_paths
        ):
            return None

        audit_entry = AuditLog(
            timestamp=datetime.now(timezone.utc),
            actor_id=actor_id,
            actor_type=actor_type,
            actor_ip=actor_ip,
            actor_user_agent=actor_user_agent,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            resource_tenant_id=resource_tenant_id,
            details=details,
            changes=changes,
            status=status,
            severity=severity,
            correlation_id=correlation_id,
            session_id=session_id,
            request_id=request_id,
            duration_ms=duration_ms,
        )
        db.add(audit_entry)
        await db.flush()
        return audit_entry


audit_service = AuditService()
