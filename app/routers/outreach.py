"""Outreach draft endpoints — the human-review gate lives here.

Design policy (see COMPLIANCE.md):
  * every draft starts as ``draft``;
  * only an explicit human ``approve`` action makes it sendable;
  * ``send`` works only on ``approved`` drafts, one draft at a time —
    there is deliberately no bulk-send endpoint;
  * "send" records the fact that a human sent the message from their own
    mail/LinkedIn account; the API itself never transmits messages.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ActivityType, DraftStatus, LeadStatus
from app.models import Company, OutreachDraft
from app.schemas import DraftOut, DraftUpdate
from app.services.activity import log_activity
from app.services import reminders as reminders_service

router = APIRouter(prefix="/api/outreach", tags=["outreach"])


def _get_draft(db: Session, draft_id: int) -> OutreachDraft:
    draft = db.get(OutreachDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail=f"Draft {draft_id} not found")
    return draft


def _company(db: Session, draft: OutreachDraft) -> Company:
    return db.get(Company, draft.company_id)


@router.patch("/{draft_id}", response_model=DraftOut)
def edit_draft(draft_id: int, payload: DraftUpdate, db: Session = Depends(get_db)):
    """Human edits a generated draft (only before it is sent)."""
    draft = _get_draft(db, draft_id)
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="Sent messages cannot be edited.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to update.")
    for field, value in changes.items():
        if value is not None:
            setattr(draft, field, value)
    draft.edited_by_human = True
    log_activity(
        db,
        draft.company_id,
        ActivityType.DRAFT_EDITED,
        f"{draft.channel.value} draft edited by a human.",
        {"draft_id": draft.id},
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/approve", response_model=DraftOut)
def approve_draft(draft_id: int, db: Session = Depends(get_db)):
    """Human approves a draft for sending."""
    draft = _get_draft(db, draft_id)
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="Draft already sent.")
    if draft.status == DraftStatus.APPROVED:
        raise HTTPException(status_code=409, detail="Draft already approved.")
    draft.status = DraftStatus.APPROVED
    draft.approved_at = datetime.now(timezone.utc)
    log_activity(
        db,
        draft.company_id,
        ActivityType.DRAFT_APPROVED,
        f"{draft.channel.value} draft approved by a human reviewer.",
        {"draft_id": draft.id},
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/reject", response_model=DraftOut)
def reject_draft(draft_id: int, db: Session = Depends(get_db)):
    """Human rejects a draft; it stays in the system for audit purposes."""
    draft = _get_draft(db, draft_id)
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="Sent messages cannot be rejected.")
    draft.status = DraftStatus.REJECTED
    log_activity(
        db,
        draft.company_id,
        ActivityType.DRAFT_REJECTED,
        f"{draft.channel.value} draft rejected by a human reviewer.",
        {"draft_id": draft.id},
    )
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/send", response_model=DraftOut)
def mark_sent(draft_id: int, db: Session = Depends(get_db)):
    """Record that a human sent an APPROVED message, and schedule a follow-up.

    This endpoint is the review gate: it refuses any draft that has not been
    explicitly approved. It never transmits a message itself.
    """
    draft = _get_draft(db, draft_id)
    if draft.status == DraftStatus.DRAFT:
        raise HTTPException(
            status_code=409,
            detail="Review gate: approve this draft before sending "
            "(POST /api/outreach/{id}/approve). Bulk sending is not supported.",
        )
    if draft.status == DraftStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Rejected drafts cannot be sent.")
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="Draft already sent.")

    draft.status = DraftStatus.SENT
    draft.sent_at = datetime.now(timezone.utc)
    company = _company(db, draft)
    if company and company.status not in (
        LeadStatus.CONTACTED,
        LeadStatus.ENGAGED,
        LeadStatus.MEETING_BOOKED,
        LeadStatus.WON,
        LeadStatus.LOST,
    ):
        company.status = LeadStatus.CONTACTED

    follow_up = reminders_service.create_followup(
        db,
        company_id=draft.company_id,
        title=f"Follow up with {company.name if company else 'the lead'} on the {draft.channel.value} outreach",
        due_date=date.today() + timedelta(days=7),
        note="Auto-scheduled when the outreach was marked as sent. No reply yet.",
        draft_id=draft.id,
    )
    log_activity(
        db,
        draft.company_id,
        ActivityType.DRAFT_SENT,
        f"{draft.channel.value} message sent by a human (approved draft #{draft.id}); "
        f"follow-up scheduled for {follow_up.due_date.isoformat()}.",
        {"draft_id": draft.id, "follow_up_id": follow_up.id},
    )
    db.commit()
    db.refresh(draft)
    return draft
