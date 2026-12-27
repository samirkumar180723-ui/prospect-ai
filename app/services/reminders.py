"""Follow-up reminders: what is due, what is overdue, what is done."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import FollowUpStatus
from app.models import Company, FollowUp


def due_followups(
    db: Session,
    within_days: int = 7,
    include_overdue: bool = True,
    limit: int = 200,
) -> list[FollowUp]:
    """Pending follow-ups due within ``within_days`` days (overdue first)."""
    today = date.today()
    horizon = today + timedelta(days=within_days)
    stmt = (
        select(FollowUp)
        .where(FollowUp.status == FollowUpStatus.PENDING, FollowUp.due_date <= horizon)
        .order_by(FollowUp.due_date)
        .limit(limit)
    )
    rows = list(db.scalars(stmt))
    if not include_overdue:
        rows = [row for row in rows if row.due_date >= today]
    return rows


def overdue_followups(db: Session) -> list[FollowUp]:
    today = date.today()
    return list(
        db.scalars(
            select(FollowUp)
            .where(FollowUp.status == FollowUpStatus.PENDING, FollowUp.due_date < today)
            .order_by(FollowUp.due_date)
        )
    )


def create_followup(
    db: Session,
    company_id: int,
    title: str,
    due_date: date,
    note: str | None = None,
    draft_id: int | None = None,
) -> FollowUp:
    follow_up = FollowUp(
        company_id=company_id,
        title=title,
        note=note,
        due_date=due_date,
        draft_id=draft_id,
        status=FollowUpStatus.PENDING,
    )
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)
    return follow_up


def complete_followup(db: Session, follow_up_id: int) -> FollowUp | None:
    follow_up = db.get(FollowUp, follow_up_id)
    if follow_up is None or follow_up.status != FollowUpStatus.PENDING:
        return follow_up
    follow_up.status = FollowUpStatus.DONE
    db.commit()
    db.refresh(follow_up)
    return follow_up


def company_name(db: Session, company_id: int) -> str:
    return db.scalar(select(Company.name).where(Company.id == company_id)) or "unknown"
