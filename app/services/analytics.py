"""Pipeline analytics: funnel, conversion rates, follow-up health, trends.

The funnel is derived from the *activity log* (not the current status), so
companies that advanced and later stalled or were lost still count at every
stage they genuinely reached.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import (
    ActivityType,
    Channel,
    CompanySource,
    DraftStatus,
    FollowUpStatus,
    LeadStatus,
)
from app.models import ActivityLog, Company, FollowUp, OutreachDraft, Qualification


def _pct(numerator: int, denominator: int) -> float:
    if not denominator:
        return 0.0
    return round(100.0 * numerator / denominator, 1)


def _weeks_ago(when: datetime, today: date) -> int:
    return (today - when.date()).days // 7


def overview(db: Session, weeks: int = 12) -> dict:
    today = date.today()
    companies = db.scalars(select(Company)).all()
    total = len(companies)

    totals = {status.value: 0 for status in LeadStatus}
    for company in companies:
        totals[company.status.value] += 1

    researched = db.scalar(
        select(func.count(func.distinct(ActivityLog.company_id))).where(
            ActivityLog.type == ActivityType.RESEARCH_COMPLETED
        )
    )
    qualified = db.scalar(
        select(func.count(func.distinct(ActivityLog.company_id))).where(
            ActivityLog.type == ActivityType.QUALIFIED
        )
    )
    contacted = db.scalar(
        select(func.count(func.distinct(ActivityLog.company_id))).where(
            ActivityLog.type == ActivityType.DRAFT_SENT
        )
    )
    engaged = sum(
        1
        for c in companies
        if c.status in (LeadStatus.ENGAGED, LeadStatus.MEETING_BOOKED, LeadStatus.WON)
    )
    meetings = sum(1 for c in companies if c.status in (LeadStatus.MEETING_BOOKED, LeadStatus.WON))
    won = sum(1 for c in companies if c.status == LeadStatus.WON)

    funnel = {
        "total": total,
        "researched": researched or 0,
        "qualified": qualified or 0,
        "contacted": contacted or 0,
        "engaged": engaged,
        "meeting_booked": meetings,
        "won": won,
    }
    conversion = {
        "researched": _pct(funnel["researched"], total),
        "qualified": _pct(funnel["qualified"], funnel["researched"]),
        "contacted": _pct(funnel["contacted"], funnel["qualified"]),
        "engaged": _pct(funnel["engaged"], funnel["contacted"]),
        "won": _pct(funnel["won"], funnel["contacted"]),
    }

    # --- Average AI fit score by industry (latest qualification per company) ---
    rows = db.execute(
        select(
            Company.industry,
            Qualification.fit_score,
            Qualification.company_id,
            Qualification.created_at,
        )
        .join(Company, Company.id == Qualification.company_id)
        .order_by(Qualification.company_id, Qualification.created_at.desc(), Qualification.id.desc())
    ).all()
    latest_by_company: dict[int, tuple] = {}
    for industry, score, company_id, created in rows:
        latest_by_company.setdefault(company_id, (industry, score))
    by_industry: dict[str, list[int]] = {}
    for industry, score in latest_by_company.values():
        if industry:
            by_industry.setdefault(industry, []).append(score)
    avg_fit_by_industry = sorted(
        (
            {
                "industry": industry,
                "companies": len(scores),
                "avg_fit_score": round(sum(scores) / len(scores), 1),
            }
            for industry, scores in by_industry.items()
        ),
        key=lambda item: -item["avg_fit_score"],
    )

    # --- Outreach drafts by status & channel --------------------------------
    drafts_by_status = {status.value: 0 for status in DraftStatus}
    drafts_by_channel = {channel.value: 0 for channel in Channel}
    for draft in db.scalars(select(OutreachDraft)):
        drafts_by_status[draft.status.value] += 1
        drafts_by_channel[draft.channel.value] += 1

    # --- Follow-up health ----------------------------------------------------
    pending = db.scalar(
        select(func.count()).select_from(FollowUp).where(FollowUp.status == FollowUpStatus.PENDING)
    )
    due_now = db.scalar(
        select(func.count())
        .select_from(FollowUp)
        .where(FollowUp.status == FollowUpStatus.PENDING, FollowUp.due_date <= today)
    )
    overdue = db.scalar(
        select(func.count())
        .select_from(FollowUp)
        .where(FollowUp.status == FollowUpStatus.PENDING, FollowUp.due_date < today)
    )
    follow_ups = {
        "pending": pending or 0,
        "due": due_now or 0,
        "overdue": overdue or 0,
        "done": db.scalar(
            select(func.count()).select_from(FollowUp).where(FollowUp.status == FollowUpStatus.DONE)
        )
        or 0,
    }

    # --- Weekly trend: new leads + messages sent -----------------------------
    horizon = today - timedelta(weeks=weeks)
    weekly: list[dict] = []
    for week_offset in range(weeks - 1, -1, -1):
        week_start = today - timedelta(days=today.weekday()) - timedelta(weeks=week_offset)
        week_end = week_start + timedelta(days=6)
        created = sum(
            1
            for c in companies
            if week_start <= c.created_at.date() <= week_end
        )
        sent = db.scalar(
            select(func.count())
            .select_from(OutreachDraft)
            .where(
                OutreachDraft.status == DraftStatus.SENT,
                OutreachDraft.sent_at >= datetime.combine(week_start, datetime.min.time()),
                OutreachDraft.sent_at <= datetime.combine(week_end, datetime.max.time()),
            )
        )
        weekly.append(
            {"week": week_start.isoformat(), "created": created, "sent": sent or 0}
        )
    weekly = [w for w in weekly if w["week"] >= horizon.isoformat()]

    # --- Lead sources ---------------------------------------------------------
    sources = {
        source.value: db.scalar(
            select(func.count())
            .select_from(Company)
            .where(Company.source == CompanySource(source.value))
        )
        or 0
        for source in CompanySource
    }

    return {
        "totals": totals,
        "funnel": funnel,
        "conversion": conversion,
        "avg_fit_by_industry": avg_fit_by_industry,
        "drafts_by_status": drafts_by_status,
        "drafts_by_channel": drafts_by_channel,
        "follow_ups": follow_ups,
        "weekly_activity": weekly,
        "sources": sources,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }
