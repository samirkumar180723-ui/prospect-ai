"""Append-only activity log helper — every pipeline step writes an audit entry."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.enums import ActivityType
from app.models import ActivityLog


def log_activity(
    db: Session,
    company_id: int | None,
    activity_type: ActivityType,
    message: str,
    meta: dict | None = None,
) -> ActivityLog:
    """Queue an activity entry; the caller commits together with its change."""
    entry = ActivityLog(
        company_id=company_id,
        type=activity_type,
        message=message,
        meta=meta or {},
    )
    db.add(entry)
    return entry
