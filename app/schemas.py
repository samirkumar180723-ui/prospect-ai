"""Pydantic schemas for the REST API (request/response contracts)."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.enums import (
    ActivityType,
    Channel,
    CompanySource,
    DraftStatus,
    FitCategory,
    FollowUpStatus,
    LeadStatus,
)


# --- Companies ---------------------------------------------------------------


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website: str | None = None
    industry: str | None = None
    size: str | None = None
    location: str | None = None
    business_model: str | None = None
    description: str | None = None


class CompanyUpdate(BaseModel):
    website: str | None = None
    industry: str | None = None
    size: str | None = None
    location: str | None = None
    business_model: str | None = None
    description: str | None = None
    status: LeadStatus | None = None


class ResearchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    summary: str
    offerings: list = []
    target_customers: str | None = None
    business_model: str | None = None
    recent_signals: list = []
    sources: list = []
    model: str
    prompt_version: str
    created_at: datetime


class QualificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fit_score: int
    fit_category: FitCategory
    pain_points: list = []
    buying_signals: list = []
    recommended_angle: str | None = None
    disqualify_reason: str | None = None
    rationale: str | None = None
    icp_version: str
    model: str
    created_at: datetime


class DraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    channel: Channel
    subject: str | None
    body: str
    status: DraftStatus
    edited_by_human: bool
    model: str
    created_at: datetime
    approved_at: datetime | None
    sent_at: datetime | None


class FollowUpOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    draft_id: int | None
    title: str
    note: str | None
    due_date: date
    status: FollowUpStatus
    created_at: datetime
    completed_at: datetime | None


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int | None
    type: ActivityType
    message: str
    meta: dict = {}
    created_at: datetime


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    website: str | None
    industry: str | None
    size: str | None
    location: str | None
    business_model: str | None
    description: str | None
    source: CompanySource
    status: LeadStatus
    created_at: datetime
    updated_at: datetime


class CompanyListItem(CompanyOut):
    latest_fit_score: int | None = None
    latest_fit_category: FitCategory | None = None
    open_follow_ups: int = 0


class CompanyDetail(CompanyOut):
    research_reports: list[ResearchOut] = []
    qualifications: list[QualificationOut] = []
    drafts: list[DraftOut] = []
    follow_ups: list[FollowUpOut] = []
    activities: list[ActivityOut] = []


class CompanyPage(BaseModel):
    items: list[CompanyListItem]
    total: int
    page: int
    page_size: int


# --- Outreach ----------------------------------------------------------------


class OutreachRequest(BaseModel):
    channels: list[Channel] = [Channel.EMAIL, Channel.LINKEDIN]
    tone: str = "consultative"


class DraftUpdate(BaseModel):
    subject: str | None = None
    body: str | None = Field(default=None, min_length=1)


# --- Follow-ups --------------------------------------------------------------


class FollowUpCreate(BaseModel):
    company_id: int
    title: str = Field(min_length=1, max_length=300)
    note: str | None = None
    due_date: date
    draft_id: int | None = None


# --- Import / analytics ------------------------------------------------------


class ImportResult(BaseModel):
    created: int
    updated: int
    skipped: list[str] = []


class AnalyticsOverview(BaseModel):
    totals: dict[str, int]
    funnel: dict[str, int]
    conversion: dict[str, float]
    avg_fit_by_industry: list[dict]
    drafts_by_status: dict[str, int]
    follow_ups: dict[str, int]
    weekly_activity: list[dict]


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
    llm_provider: str
    database: str
