"""SQLAlchemy ORM models (SQLite-compatible, JSON columns for AI output)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import (
    ActivityType,
    Channel,
    CompanySource,
    DraftStatus,
    FitCategory,
    FollowUpStatus,
    LeadStatus,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def db_enum(enum_cls) -> Enum:
    """VARCHAR-backed enum that stores member *values* (portable, readable in raw SQL)."""
    return Enum(
        enum_cls,
        values_callable=lambda e: [member.value for member in e],
        native_enum=False,
        length=40,
    )


DB_COMPANY_SOURCE = db_enum(CompanySource)
DB_LEAD_STATUS = db_enum(LeadStatus)
DB_FIT_CATEGORY = db_enum(FitCategory)
DB_DRAFT_STATUS = db_enum(DraftStatus)
DB_FOLLOWUP_STATUS = db_enum(FollowUpStatus)
DB_CHANNEL = db_enum(Channel)
DB_ACTIVITY_TYPE = db_enum(ActivityType)


class Company(Base):
    """A researched B2B lead company (public information only)."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    website: Mapped[str | None] = mapped_column(String(300))
    industry: Mapped[str | None] = mapped_column(String(120), index=True)
    size: Mapped[str | None] = mapped_column(String(60))  # e.g. "201-500"
    location: Mapped[str | None] = mapped_column(String(200))
    business_model: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)

    source: Mapped[str] = mapped_column(
        DB_COMPANY_SOURCE, default=CompanySource.MANUAL
    )
    status: Mapped[LeadStatus] = mapped_column(
        DB_LEAD_STATUS, default=LeadStatus.NEW, index=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    research_reports: Mapped[list["ResearchReport"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    qualifications: Mapped[list["Qualification"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    drafts: Mapped[list["OutreachDraft"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    follow_ups: Mapped[list["FollowUp"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    activities: Mapped[list["ActivityLog"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class ResearchReport(Base):
    """Output of the AI company-research step, versioned per prompt."""

    __tablename__ = "research_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)

    summary: Mapped[str] = mapped_column(Text)
    offerings: Mapped[list] = mapped_column(JSON, default=list)
    target_customers: Mapped[str | None] = mapped_column(Text)
    business_model: Mapped[str | None] = mapped_column(String(300))
    recent_signals: Mapped[list] = mapped_column(JSON, default=list)  # [{type, detail}]
    sources: Mapped[list] = mapped_column(JSON, default=list)  # suggested source URLs

    model: Mapped[str] = mapped_column(String(80))  # which LLM produced this
    prompt_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    company: Mapped[Company] = relationship(back_populates="research_reports")


class Qualification(Base):
    """AI lead-fit assessment against the configured ICP."""

    __tablename__ = "qualifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)

    fit_score: Mapped[int] = mapped_column(Integer)  # 0-100
    fit_category: Mapped[FitCategory] = mapped_column(DB_FIT_CATEGORY, index=True)
    pain_points: Mapped[list] = mapped_column(JSON, default=list)  # [{title, detail}]
    buying_signals: Mapped[list] = mapped_column(JSON, default=list)  # [str]
    recommended_angle: Mapped[str | None] = mapped_column(Text)
    disqualify_reason: Mapped[str | None] = mapped_column(Text)
    rationale: Mapped[str | None] = mapped_column(Text)

    icp_version: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    company: Mapped[Company] = relationship(back_populates="qualifications")


class OutreachDraft(Base):
    """A generated outreach message, gated behind human review before sending."""

    __tablename__ = "outreach_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    channel: Mapped[Channel] = mapped_column(DB_CHANNEL)

    subject: Mapped[str | None] = mapped_column(String(300))  # email only
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[DraftStatus] = mapped_column(
        DB_DRAFT_STATUS, default=DraftStatus.DRAFT, index=True
    )
    edited_by_human: Mapped[bool] = mapped_column(Boolean, default=False)

    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped[Company] = relationship(back_populates="drafts")
    follow_ups: Mapped[list["FollowUp"]] = relationship(back_populates="draft")


class FollowUp(Base):
    """A scheduled reminder to continue the conversation with a lead."""

    __tablename__ = "follow_ups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    draft_id: Mapped[int | None] = mapped_column(
        ForeignKey("outreach_drafts.id"), nullable=True
    )

    title: Mapped[str] = mapped_column(String(300))
    note: Mapped[str | None] = mapped_column(Text)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[FollowUpStatus] = mapped_column(
        DB_FOLLOWUP_STATUS, default=FollowUpStatus.PENDING, index=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped[Company] = relationship(back_populates="follow_ups")
    draft: Mapped[OutreachDraft | None] = relationship(back_populates="follow_ups")


class ActivityLog(Base):
    """Append-only audit trail of everything that happened to a lead."""

    __tablename__ = "activity_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[ActivityType] = mapped_column(DB_ACTIVITY_TYPE)
    message: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    company: Mapped[Company | None] = relationship(back_populates="activities")
