"""Structured outputs the AI layer is required to produce.

Every prompt template is paired with one of these models, so an LLM response
is validated before it can touch the database — malformed output is rejected
at the boundary instead of leaking into the pipeline.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ResearchResult(BaseModel):
    """Output of the ``company_research`` prompt."""

    summary: str = Field(min_length=1)
    offerings: list[str] = []
    target_customers: str = ""
    business_model: str = ""
    recent_signals: list[dict] = []
    sources: list[str] = []


class PainPoint(BaseModel):
    title: str
    detail: str = ""


class QualificationResult(BaseModel):
    """Output of the ``lead_qualification`` prompt."""

    fit_score: int = Field(ge=0, le=100)
    fit_category: Literal["hot", "warm", "cold"]
    pain_points: list[PainPoint] = []
    buying_signals: list[str] = []
    recommended_angle: str = ""
    disqualify_reason: str = ""
    rationale: str = ""


class EmailDraftResult(BaseModel):
    """Output of the ``outreach_email`` prompt."""

    subject: str = Field(min_length=3, max_length=250)
    body: str = Field(min_length=20)


class LinkedInDraftResult(BaseModel):
    """Output of the ``outreach_linkedin`` prompt."""

    connection_note: str = Field(max_length=300)
    follow_up_message: str = ""
