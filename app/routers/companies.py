"""Company endpoints: CRUD plus the AI pipeline actions (research/qualify/outreach)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import pipeline
from app.database import get_db
from app.enums import ActivityType, Channel, CompanySource, FollowUpStatus, LeadStatus
from app.models import Company, FollowUp
from app.schemas import (
    CompanyCreate,
    CompanyDetail,
    CompanyListItem,
    CompanyOut,
    CompanyPage,
    CompanyUpdate,
    DraftOut,
    QualificationOut,
    ResearchOut,
)
from app.services.activity import log_activity

router = APIRouter(prefix="/api/companies", tags=["companies"])


def _get_company(db: Session, company_id: int) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail=f"Company {company_id} not found")
    return company


def _to_list_item(db: Session, company: Company) -> CompanyListItem:
    qualification = pipeline.latest_qualification(db, company.id)
    open_follow_ups = (
        db.scalar(
            select(func.count())
            .select_from(FollowUp)
            .where(
                FollowUp.company_id == company.id,
                FollowUp.status == FollowUpStatus.PENDING,
            )
        )
        or 0
    )
    return CompanyListItem(
        **CompanyOut.model_validate(company).model_dump(),
        latest_fit_score=qualification.fit_score if qualification else None,
        latest_fit_category=qualification.fit_category if qualification else None,
        open_follow_ups=open_follow_ups,
    )


@router.get("", response_model=CompanyPage)
def list_companies(
    q: str | None = None,
    status: LeadStatus | None = None,
    industry: str | None = None,
    category: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Search/filter companies (by text, status, industry, fit category)."""
    stmt = select(Company).order_by(Company.updated_at.desc(), Company.id.desc())
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Company.name.ilike(like),
                Company.industry.ilike(like),
                Company.location.ilike(like),
                Company.business_model.ilike(like),
            )
        )
    if status is not None:
        stmt = stmt.where(Company.status == status)
    if industry:
        stmt = stmt.where(Company.industry.ilike(f"%{industry.strip()}%"))

    items = []
    for company in db.scalars(stmt):
        if category:
            qualification = pipeline.latest_qualification(db, company.id)
            if qualification is None or qualification.fit_category.value != category:
                continue
        items.append(_to_list_item(db, company))

    total = len(items)
    start = (page - 1) * page_size
    return CompanyPage(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=CompanyOut, status_code=201)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Company).where(Company.name == payload.name.strip())):
        raise HTTPException(status_code=409, detail=f"Company '{payload.name}' already exists")
    data = payload.model_dump()
    data["name"] = data.pop("name").strip()
    company = Company(**data, source=CompanySource.MANUAL, status=LeadStatus.NEW)
    db.add(company)
    db.flush()
    log_activity(
        db, company.id, ActivityType.CREATED, f"Company added manually: {company.name}."
    )
    db.commit()
    db.refresh(company)
    return company


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(company_id: int, db: Session = Depends(get_db)):
    company = _get_company(db, company_id)
    company.research_reports = sorted(
        company.research_reports, key=lambda r: (r.created_at, r.id), reverse=True
    )
    company.qualifications = sorted(
        company.qualifications, key=lambda q: (q.created_at, q.id), reverse=True
    )
    company.drafts = sorted(company.drafts, key=lambda d: (d.created_at, d.id), reverse=True)
    company.follow_ups = sorted(company.follow_ups, key=lambda f: f.due_date)
    company.activities = sorted(
        company.activities, key=lambda a: (a.created_at, a.id), reverse=True
    )
    return company


@router.patch("/{company_id}", response_model=CompanyOut)
def update_company(
    company_id: int, payload: CompanyUpdate, db: Session = Depends(get_db)
):
    company = _get_company(db, company_id)
    changes = payload.model_dump(exclude_unset=True)

    if "status" in changes and changes["status"] is not None:
        new_status = changes.pop("status")
        if company.status != new_status:
            log_activity(
                db,
                company.id,
                ActivityType.STATUS_CHANGED,
                f"Status changed manually: {company.status.value} -> {new_status.value}.",
                {"from": company.status.value, "to": new_status.value},
            )
            company.status = new_status

    for field, value in changes.items():
        if value is not None:
            setattr(company, field, value)

    db.commit()
    db.refresh(company)
    return company


@router.delete("/{company_id}", status_code=204)
def delete_company(company_id: int, db: Session = Depends(get_db)):
    company = _get_company(db, company_id)
    db.delete(company)
    db.commit()


# --- AI pipeline actions ------------------------------------------------------


@router.post("/{company_id}/research", response_model=ResearchOut)
def research_company(company_id: int, db: Session = Depends(get_db)):
    """Run AI research & enrichment from public information."""
    company = _get_company(db, company_id)
    return pipeline.run_research(db, company)


@router.post("/{company_id}/qualify", response_model=QualificationOut)
def qualify_company(company_id: int, db: Session = Depends(get_db)):
    """Run AI lead qualification against the configured ICP."""
    company = _get_company(db, company_id)
    return pipeline.run_qualification(db, company)


@router.post("/{company_id}/outreach", response_model=list[DraftOut])
def generate_outreach(
    company_id: int,
    payload: dict | None = None,
    db: Session = Depends(get_db),
):
    """Generate personalised email/LinkedIn drafts (awaiting human review).

    Body (optional): ``{"channels": ["email", "linkedin"], "tone": "consultative"}``
    """
    company = _get_company(db, company_id)
    channels = None
    tone = "consultative"
    if payload:
        channels = [Channel(c) for c in payload.get("channels", [])] or None
        tone = payload.get("tone") or tone
    return pipeline.generate_outreach(db, company, channels=channels, tone=tone)


@router.post("/{company_id}/run-pipeline", response_model=dict)
def run_full_pipeline(company_id: int, db: Session = Depends(get_db)):
    """One-click demo: research -> qualify -> generate drafts for both channels."""
    company = _get_company(db, company_id)
    research = pipeline.run_research(db, company)
    qualification = pipeline.run_qualification(db, company)
    drafts = pipeline.generate_outreach(
        db, company, channels=[Channel.EMAIL, Channel.LINKEDIN]
    )
    return {
        "company_id": company.id,
        "status": company.status.value,
        "research": ResearchOut.model_validate(research),
        "qualification": QualificationOut.model_validate(qualification),
        "drafts": [DraftOut.model_validate(d) for d in drafts],
    }
