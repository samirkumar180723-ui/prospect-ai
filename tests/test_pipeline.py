"""End-to-end pipeline tests through the service layer (mock LLM)."""
from __future__ import annotations

import pytest

from app.ai import pipeline
from app.enums import Channel, DraftStatus, LeadStatus
from app.errors import WorkflowError
from app.models import Company


def _company(db, **overrides) -> Company:
    fields = dict(
        name="Brightline Analytics",
        website="https://brightline.example.com",
        industry="SaaS",
        size="51-200",
        location="Austin, United States",
        business_model="Product analytics SaaS",
    )
    fields.update(overrides)
    company = Company(**fields)
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def test_research_enriches_and_moves_status(db):
    company = _company(db)
    report = pipeline.run_research(db, company)

    assert company.status == LeadStatus.RESEARCHING
    assert "Brightline Analytics" in report.summary
    assert report.offerings
    assert report.model == "mock"
    assert report.prompt_version == "1.3.0"
    activity_types = [a.type.value for a in company.activities]
    assert "research_completed" in activity_types


def test_qualify_requires_research_first(db):
    company = _company(db, name="CoreEdge Security")
    with pytest.raises(WorkflowError, match="research"):
        pipeline.run_qualification(db, company)


def test_qualify_scores_and_sets_status(db):
    company = _company(db)
    pipeline.run_research(db, company)
    qualification = pipeline.run_qualification(db, company)

    assert company.status == LeadStatus.QUALIFIED
    assert qualification.fit_score >= 75
    assert qualification.fit_category.value == "hot"
    assert len(qualification.pain_points) >= 2
    assert qualification.icp_version


def test_outreach_requires_qualification(db):
    company = _company(db)
    pipeline.run_research(db, company)
    with pytest.raises(WorkflowError, match="[Qq]ualify"):
        pipeline.generate_outreach(db, company)


def test_generate_outreach_creates_human_review_drafts(db):
    company = _company(db)
    pipeline.run_research(db, company)
    pipeline.run_qualification(db, company)
    drafts = pipeline.generate_outreach(db, company)

    assert {d.channel for d in drafts} == {Channel.EMAIL, Channel.LINKEDIN}
    assert all(d.status == DraftStatus.DRAFT for d in drafts)

    email = next(d for d in drafts if d.channel == Channel.EMAIL)
    assert email.subject
    assert email.body.startswith("Hi there,")
    linkedin = next(d for d in drafts if d.channel == Channel.LINKEDIN)
    assert "[Connection note]" in linkedin.body
    assert "[Follow-up message after connecting]" in linkedin.body

    activity_types = [a.type.value for a in company.activities]
    assert activity_types.count("draft_generated") == 2
    assert "qualified" in activity_types


def test_disqualification_path(db):
    company = _company(db, name="TerraFarm", industry="Agriculture", size="11-50")
    pipeline.run_research(db, company)
    pipeline.run_qualification(db, company)

    assert company.status == LeadStatus.DISQUALIFIED
    activity_types = [a.type.value for a in company.activities]
    assert "disqualified" in activity_types
