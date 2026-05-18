from sqlalchemy.ext.asyncio import AsyncSession
from models.transaction import AuditLog
from typing import Optional


async def write_audit_log(
    db: AsyncSession,
    action: str,
    entity: str,
    user_id: Optional[int] = None,
    entity_id: Optional[int] = None,
    detail: Optional[str] = None,
    ip_address: Optional[str] = None,
):
    log = AuditLog(
        user_id=user_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        detail=detail,
        ip_address=ip_address,
    )
    db.add(log)
    await db.flush()
