"""Pipeline steps: research -> qualification -> outreach generation.

Each function takes an ORM ``Company`` plus a live DB session, calls the AI
layer with the right prompt, persists the structured result and logs an
activity entry. Workflow order is enforced with :class:`WorkflowError`.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import PROMPT_LIBRARY, generate_structured
from app.ai.icp import (
    DISQUALIFIERS,
    GEOGRAPHIES,
    ICP_VERSION,
    OUTREACH_GUARDRAILS,
    PAIN_THEMES,
    PRODUCT_CONTEXT,
    SELLER,
    TARGET_INDUSTRIES,
    TARGET_SIZE_BANDS,
    VALUE_PROPS,
)
from app.enums import ActivityType, Channel, DraftStatus, FitCategory, LeadStatus
from app.errors import WorkflowError
from app.models import Company, OutreachDraft, Qualification, ResearchReport
from app.services.activity import log_activity


def latest_research(db: Session, company_id: int) -> ResearchReport | None:
    return db.scalar(
        select(ResearchReport)
        .where(ResearchReport.company_id == company_id)
        .order_by(ResearchReport.created_at.desc(), ResearchReport.id.desc())
        .limit(1)
    )


def latest_qualification(db: Session, company_id: int) -> Qualification | None:
    return db.scalar(
        select(Qualification)
        .where(Qualification.company_id == company_id)
        .order_by(Qualification.created_at.desc(), Qualification.id.desc())
        .limit(1)
    )


# --- 1. Research & enrichment ------------------------------------------------


def run_research(
    db: Session, company: Company, provider=None
) -> ResearchReport:
    """Enrich a company from public information and store the structured brief."""
    template = PROMPT_LIBRARY["company_research"]
    result, model = generate_structured(
        template,
        provider,
        name=company.name,
        website=company.website or "n/a",
        industry=company.industry or "n/a",
        size=company.size or "n/a",
        location=company.location or "n/a",
    )
    report = ResearchReport(
        company_id=company.id,
        summary=result.summary,
        offerings=result.offerings,
        target_customers=result.target_customers,
        business_model=result.business_model,
        recent_signals=result.recent_signals,
        sources=result.sources,
        model=model,
        prompt_version=template.version,
    )
    db.add(report)
    if company.status == LeadStatus.NEW:
        company.status = LeadStatus.RESEARCHING
    log_activity(
        db,
        company.id,
        ActivityType.RESEARCH_COMPLETED,
        f"Research completed ({model}, prompt v{template.version}).",
        {"model": model, "prompt_version": template.version},
    )
    db.commit()
    db.refresh(report)
    return report


# --- 2. AI qualification -------------------------------------------------------


def run_qualification(
    db: Session, company: Company, provider=None
) -> Qualification:
    """Score lead fit against the ICP; requires a research report first."""
    research = latest_research(db, company.id)
    if research is None:
        raise WorkflowError(
            "Run company research before qualification (POST /api/companies/{id}/research)."
        )

    template = PROMPT_LIBRARY["lead_qualification"]
    signals = "; ".join(
        s.get("detail", "") for s in (research.recent_signals or []) if s.get("detail")
    )
    research_summary = research.summary + (f" Signals: {signals}" if signals else "")

    result, model = generate_structured(
        template,
        provider,
        icp_version=ICP_VERSION,
        product_context=PRODUCT_CONTEXT,
        target_industries=", ".join(TARGET_INDUSTRIES),
        target_size_bands=", ".join(TARGET_SIZE_BANDS),
        geographies=", ".join(GEOGRAPHIES),
        disqualifiers="; ".join(DISQUALIFIERS),
        name=company.name,
        industry=company.industry or "n/a",
        size=company.size or "n/a",
        location=company.location or "n/a",
        research_summary=research_summary,
        pain_themes="\n".join(f"- {theme}" for theme in PAIN_THEMES),
    )

    disqualified = bool(result.disqualify_reason.strip()) or result.fit_category == "cold"
    qualification = Qualification(
        company_id=company.id,
        fit_score=result.fit_score,
        fit_category=FitCategory(result.fit_category),
        pain_points=[point.model_dump() for point in result.pain_points],
        buying_signals=result.buying_signals,
        recommended_angle=result.recommended_angle,
        disqualify_reason=result.disqualify_reason.strip() or None,
        rationale=result.rationale,
        icp_version=ICP_VERSION,
        model=model,
    )
    db.add(qualification)
    company.status = LeadStatus.DISQUALIFIED if disqualified else LeadStatus.QUALIFIED

    if disqualified:
        message = (
            f"Lead disqualified by AI ({result.fit_score}/100, {result.fit_category}): "
            f"{result.disqualify_reason or 'fit below threshold'}"
        )
        log_activity(
            db, company.id, ActivityType.DISQUALIFIED, message,
            {"fit_score": result.fit_score, "model": model},
        )
    else:
        log_activity(
            db,
            company.id,
            ActivityType.QUALIFIED,
            f"Lead qualified by AI: {result.fit_score}/100 ({result.fit_category}).",
            {"fit_score": result.fit_score, "fit_category": result.fit_category, "model": model},
        )
    db.commit()
    db.refresh(qualification)
    return qualification


# --- 3. Outreach generation ---------------------------------------------------


def _pain_points_block(qualification: Qualification) -> str:
    points = qualification.pain_points or [{"title": "manual prospect research", "detail": ""}]
    return "\n".join(f"- {p['title']}: {p.get('detail', '')}".rstrip(": ") for p in points)


def generate_outreach(
    db: Session,
    company: Company,
    channels: list[Channel] | None = None,
    tone: str = "consultative",
    provider=None,
) -> list[OutreachDraft]:
    """Generate personalised email/LinkedIn drafts; requires qualification."""
    research = latest_research(db, company.id)
    if research is None:
        raise WorkflowError("Run company research before generating outreach.")
    qualification = latest_qualification(db, company.id)
    if qualification is None:
        raise WorkflowError("Qualify the lead before generating outreach.")

    channels = channels or [Channel.EMAIL, Channel.LINKEDIN]
    drafts: list[OutreachDraft] = []
    pain_block = _pain_points_block(qualification)
    value_props = "\n".join(f"- {vp}" for vp in VALUE_PROPS)
    guardrails = "\n".join(f"- {rule}" for rule in OUTREACH_GUARDRAILS)
    common = {
        "sender_name": SELLER["name"],
        "sender_company": SELLER["company"],
        "product_context": PRODUCT_CONTEXT,
        "value_props": value_props,
        "guardrails": guardrails,
        "name": company.name,
        "industry": company.industry or "n/a",
        "location": company.location or "n/a",
        "pain_points": pain_block,
        "angle": qualification.recommended_angle or "the cost of unqualified outbound effort",
        "tone": tone,
    }

    for channel in channels:
        if channel == Channel.EMAIL:
            template = PROMPT_LIBRARY["outreach_email"]
            result, model = generate_structured(
                template, provider, **common, research_summary=research.summary
            )
            draft = OutreachDraft(
                company_id=company.id,
                channel=Channel.EMAIL,
                subject=result.subject,
                body=result.body,
                status=DraftStatus.DRAFT,
                model=model,
            )
        elif channel == Channel.LINKEDIN:
            template = PROMPT_LIBRARY["outreach_linkedin"]
            result, model = generate_structured(template, provider, **common)
            body = (
                f"[Connection note]\n{result.connection_note}\n\n"
                f"[Follow-up message after connecting]\n{result.follow_up_message}"
            )
            draft = OutreachDraft(
                company_id=company.id,
                channel=Channel.LINKEDIN,
                subject=None,
                body=body,
                status=DraftStatus.DRAFT,
                model=model,
            )
        else:  # pragma: no cover - Channel is a closed enum
            raise WorkflowError(f"Unsupported channel {channel!r}")
        db.add(draft)
        drafts.append(draft)
        log_activity(
            db,
            company.id,
            ActivityType.DRAFT_GENERATED,
            f"{channel.value} draft generated ({model}, prompt v{template.version}). Awaiting human review.",
            {"channel": channel.value, "model": model},
        )

    db.commit()
    for draft in drafts:
        db.refresh(draft)
    return drafts
