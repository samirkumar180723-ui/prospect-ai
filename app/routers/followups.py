"""Follow-up reminder endpoints."""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ActivityType, FollowUpStatus
from app.models import Company, FollowUp
from app.schemas import FollowUpCreate, FollowUpOut
from app.services import reminders
from app.services.activity import log_activity

router = APIRouter(prefix="/api/followups", tags=["follow-ups"])


class FollowUpWithCompany(FollowUpOut):
    company_name: str | None = None
    overdue: bool = False


def _serialize(db: Session, follow_up: FollowUp) -> FollowUpWithCompany:
    data = FollowUpOut.model_validate(follow_up).model_dump()
    company = db.get(Company, follow_up.company_id)
    data["company_name"] = company.name if company else None
    data["overdue"] = (
        follow_up.status == FollowUpStatus.PENDING and follow_up.due_date < date.today()
    )
    return FollowUpWithCompany(**data)


@router.get("", response_model=list[FollowUpWithCompany])
def list_followups(
    within_days: int = Query(default=7, ge=0, le=365),
    include_overdue: bool = True,
    db: Session = Depends(get_db),
):
    """Pending reminders due within N days (overdue first). Used by n8n cron."""
    rows = reminders.due_followups(
        db, within_days=within_days, include_overdue=include_overdue
    )
    return [_serialize(db, row) for row in rows]


@router.post("", response_model=FollowUpWithCompany, status_code=201)
def create_followup(payload: FollowUpCreate, db: Session = Depends(get_db)):
    if db.get(Company, payload.company_id) is None:
        raise HTTPException(
            status_code=404, detail=f"Company {payload.company_id} not found"
        )
    follow_up = reminders.create_followup(
        db,
        company_id=payload.company_id,
        title=payload.title,
        due_date=payload.due_date,
        note=payload.note,
        draft_id=payload.draft_id,
    )
    log_activity(
        db,
        payload.company_id,
        ActivityType.FOLLOWUP_CREATED,
        f"Follow-up scheduled for {payload.due_date.isoformat()}: {payload.title}",
        {"follow_up_id": follow_up.id},
    )
    db.commit()
    db.refresh(follow_up)
    return _serialize(db, follow_up)


@router.post("/{follow_up_id}/complete", response_model=FollowUpWithCompany)
def complete_followup(follow_up_id: int, db: Session = Depends(get_db)):
    follow_up = db.get(FollowUp, follow_up_id)
    if follow_up is None:
        raise HTTPException(status_code=404, detail=f"Follow-up {follow_up_id} not found")
    if follow_up.status != FollowUpStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=f"Follow-up is already {follow_up.status.value}.",
        )
    follow_up.status = FollowUpStatus.DONE
    follow_up.completed_at = datetime.now(timezone.utc)
    log_activity(
        db,
        follow_up.company_id,
        ActivityType.FOLLOWUP_COMPLETED,
        f"Follow-up completed: {follow_up.title}",
        {"follow_up_id": follow_up.id},
    )
    db.commit()
    db.refresh(follow_up)
    return _serialize(db, follow_up)
