"""Seed the database with realistic demo data (fictional companies).

Usage:
    python -m app.seed            # wipe & reseed the demo dataset
    python -m app.seed --keep     # add only missing companies

All seeded rows record model='demo-seed'. Generated activity history is
rebuilt from each company's state so the dashboard timeline is consistent.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.enums import (
    ActivityType,
    Channel,
    CompanySource,
    DraftStatus,
    FitCategory,
    FollowUpStatus,
    LeadStatus,
)
from app.models import (
    ActivityLog,
    Company,
    FollowUp,
    OutreachDraft,
    Qualification,
    ResearchReport,
)
from app.seed_data import C, COMPANIES


def _days_ago(days: float, offset_hours: int = 0) -> datetime:
    moment = datetime.now(timezone.utc) - timedelta(days=days, hours=-offset_hours)
    return moment


def _days_date(delta: int) -> date:
    return date.today() + timedelta(days=delta)


def seed(db: Session, fresh: bool = True) -> dict:
    if fresh:
        ActivityLog.__table__.drop(db.get_bind(), checkfirst=True)
        FollowUp.__table__.drop(db.get_bind(), checkfirst=True)
        OutreachDraft.__table__.drop(db.get_bind(), checkfirst=True)
        Qualification.__table__.drop(db.get_bind(), checkfirst=True)
        ResearchReport.__table__.drop(db.get_bind(), checkfirst=True)
        Company.__table__.drop(db.get_bind(), checkfirst=True)
        init_db()

    created = skipped = 0
    for index, spec in enumerate(COMPANIES):
        existing = db.scalar(select(Company).where(Company.name == spec["name"]))
        if existing is not None:
            skipped += 1
            continue

        company = Company(
            name=spec["name"],
            website=spec.get("website"),
            industry=spec.get("industry"),
            size=spec.get("size"),
            location=spec.get("location"),
            business_model=spec.get("business_model"),
            description=spec.get("description"),
            source=CompanySource.DEMO,
            status=LeadStatus(spec["status"]),
            created_at=_days_ago(spec["created_days_ago"], offset_hours=index * 3 % 12),
            updated_at=_days_ago(spec["created_days_ago"]),
        )
        db.add(company)
        db.flush()

        events: list[tuple[datetime, ActivityType, str, dict]] = [
            (
                company.created_at,
                ActivityType.CREATED,
                f"Company added to the pipeline: {company.name}.",
                {"source": "demo_seed"},
            )
        ]

        if spec.get("research"):
            research = spec["research"]
            report = ResearchReport(
                company_id=company.id,
                summary=research["summary"],
                offerings=research["offerings"],
                target_customers=research["target_customers"],
                business_model=research["business_model"],
                recent_signals=research["recent_signals"],
                sources=research["sources"],
                model=C,
                prompt_version="1.3.0",
                created_at=_days_ago(spec["created_days_ago"] - 1, offset_hours=2),
            )
            db.add(report)
            events.append(
                (
                    report.created_at,
                    ActivityType.RESEARCH_COMPLETED,
                    f"Research completed (demo-seed, prompt v1.3.0).",
                    {"model": C},
                )
            )

        if spec.get("qualification"):
            qual = spec["qualification"]
            qualification = Qualification(
                company_id=company.id,
                fit_score=qual["fit_score"],
                fit_category=FitCategory(qual["fit_category"]),
                pain_points=qual["pain_points"],
                buying_signals=qual["buying_signals"],
                recommended_angle=qual["recommended_angle"],
                disqualify_reason=qual.get("disqualify_reason"),
                rationale=qual["rationale"],
                icp_version="1.1",
                model=C,
                created_at=_days_ago(spec["created_days_ago"] - 2, offset_hours=4),
            )
            db.add(qualification)
            if qual.get("disqualify_reason"):
                events.append(
                    (
                        qualification.created_at,
                        ActivityType.DISQUALIFIED,
                        f"Lead disqualified by AI ({qual['fit_score']}/100, cold): {qual['disqualify_reason']}",
                        {"fit_score": qual["fit_score"]},
                    )
                )
            else:
                events.append(
                    (
                        qualification.created_at,
                        ActivityType.QUALIFIED,
                        f"Lead qualified by AI: {qual['fit_score']}/100 ({qual['fit_category']}).",
                        {"fit_score": qual["fit_score"]},
                    )
                )

        for draft_spec in spec.get("drafts", []):
            draft = OutreachDraft(
                company_id=company.id,
                channel=Channel(draft_spec["channel"]),
                subject=draft_spec.get("subject"),
                body=draft_spec["body"],
                status=DraftStatus(draft_spec["status"]),
                edited_by_human=bool(draft_spec.get("edited_by_human")),
                model=C,
                created_at=_days_ago(draft_spec["generated_days_ago"], offset_hours=1),
                approved_at=(
                    _days_ago(draft_spec["approved_days_ago"], offset_hours=3)
                    if draft_spec.get("approved_days_ago") is not None
                    else None
                ),
                sent_at=(
                    _days_ago(draft_spec["sent_days_ago"], offset_hours=5)
                    if draft_spec.get("sent_days_ago") is not None
                    else None
                ),
            )
            db.add(draft)
            db.flush()
            channel = draft.channel.value
            events.append(
                (
                    draft.created_at,
                    ActivityType.DRAFT_GENERATED,
                    f"{channel} draft generated (demo-seed, prompt v1.4.0). Awaiting human review.",
                    {"channel": channel, "draft_id": draft.id},
                )
            )
            if draft.edited_by_human:
                events.append(
                    (
                        draft.created_at + timedelta(hours=1),
                        ActivityType.DRAFT_EDITED,
                        f"{channel} draft edited by a human.",
                        {"draft_id": draft.id},
                    )
                )
            if draft.status == DraftStatus.APPROVED:
                events.append(
                    (
                        draft.approved_at,
                        ActivityType.DRAFT_APPROVED,
                        f"{channel} draft approved by a human reviewer.",
                        {"draft_id": draft.id},
                    )
                )
            if draft.status == DraftStatus.SENT:
                events.append(
                    (
                        draft.approved_at,
                        ActivityType.DRAFT_APPROVED,
                        f"{channel} draft approved by a human reviewer.",
                        {"draft_id": draft.id},
                    )
                )
                events.append(
                    (
                        draft.sent_at,
                        ActivityType.DRAFT_SENT,
                        f"{channel} message sent by a human (approved draft #{draft.id}).",
                        {"draft_id": draft.id},
                    )
                )
            if draft.status == DraftStatus.REJECTED:
                events.append(
                    (
                        draft.created_at + timedelta(days=1),
                        ActivityType.DRAFT_REJECTED,
                        f"{channel} draft rejected by a human reviewer (angle too generic — rewrite next quarter).",
                        {"draft_id": draft.id},
                    )
                )

        for follow_up_spec in spec.get("follow_ups", []):
            follow_up = FollowUp(
                company_id=company.id,
                title=follow_up_spec["title"],
                note=follow_up_spec.get("note"),
                due_date=_days_date(follow_up_spec["due_in_days"]),
                status=FollowUpStatus(follow_up_spec["status"]),
                created_at=_days_ago(max(spec["created_days_ago"] - 5, 0), offset_hours=6),
                completed_at=(
                    _days_ago(follow_up_spec["done_days_ago"])
                    if follow_up_spec.get("done_days_ago") is not None
                    else None
                ),
            )
            db.add(follow_up)
            db.flush()
            events.append(
                (
                    follow_up.created_at,
                    ActivityType.FOLLOWUP_CREATED,
                    f"Follow-up scheduled for {follow_up.due_date.isoformat()}: {follow_up.title}",
                    {"follow_up_id": follow_up.id},
                )
            )
            if follow_up.status == FollowUpStatus.DONE:
                events.append(
                    (
                        follow_up.completed_at,
                        ActivityType.FOLLOWUP_COMPLETED,
                        f"Follow-up completed: {follow_up.title}",
                        {"follow_up_id": follow_up.id},
                    )
                )

        for days_ago, message, _ in spec.get("notes", []):
            events.append(
                (
                    _days_ago(days_ago, offset_hours=8),
                    ActivityType.STATUS_CHANGED,
                    message,
                    {"to": company.status.value},
                )
            )

        for when, activity_type, message, meta in sorted(events, key=lambda e: e[0]):
            db.add(
                ActivityLog(
                    company_id=company.id,
                    type=activity_type,
                    message=message,
                    meta=meta,
                    created_at=when,
                )
            )
        created += 1

    db.commit()
    return {"created": created, "skipped_existing": skipped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the ProspectAI demo database")
    parser.add_argument(
        "--keep", action="store_true", help="keep existing data, add only missing companies"
    )
    args = parser.parse_args(argv)
    with SessionLocal() as db:
        result = seed(db, fresh=not args.keep)
    print(
        f"Seeded {result['created']} companies "
        f"({result['skipped_existing']} already existed and were skipped)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
