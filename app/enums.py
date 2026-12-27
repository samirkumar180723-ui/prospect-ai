"""Pipeline enums shared across the backend, AI layer and frontend."""
from __future__ import annotations

import enum


class LeadStatus(str, enum.Enum):
    """Lifecycle stage of a company in the pipeline.

    The happy path is: NEW -> RESEARCHING -> QUALIFIED -> CONTACTED ->
    ENGAGED -> MEETING_BOOKED -> WON. Companies can exit to DISQUALIFIED or
    LOST at any point.
    """

    NEW = "new"
    RESEARCHING = "researching"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"
    CONTACTED = "contacted"
    ENGAGED = "engaged"
    MEETING_BOOKED = "meeting_booked"
    WON = "won"
    LOST = "lost"

    @classmethod
    def terminal(cls) -> set["LeadStatus"]:
        return {cls.WON, cls.LOST, cls.DISQUALIFIED}


#: Ordered stages used by the analytics funnel (matches LeadStatus values).
FUNNEL_STAGES = [
    LeadStatus.RESEARCHING,
    LeadStatus.QUALIFIED,
    LeadStatus.CONTACTED,
    LeadStatus.ENGAGED,
    LeadStatus.MEETING_BOOKED,
    LeadStatus.WON,
]

#: Human labels for the frontend.
STATUS_LABELS = {
    LeadStatus.NEW: "New",
    LeadStatus.RESEARCHING: "Researching",
    LeadStatus.QUALIFIED: "Qualified",
    LeadStatus.DISQUALIFIED: "Disqualified",
    LeadStatus.CONTACTED: "Contacted",
    LeadStatus.ENGAGED: "Engaged",
    LeadStatus.MEETING_BOOKED: "Meeting booked",
    LeadStatus.WON: "Won",
    LeadStatus.LOST: "Lost",
}


class FitCategory(str, enum.Enum):
    """AI lead-fit bucket derived from the qualification score."""

    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class DraftStatus(str, enum.Enum):
    """Human-review workflow for an outreach draft.

    ``DRAFT`` -> (approve | reject); only ``APPROVED`` drafts can be marked
    ``SENT``. There is deliberately no bulk-send endpoint: every message
    requires an explicit, per-draft human action (see COMPLIANCE.md).
    """

    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"


class FollowUpStatus(str, enum.Enum):
    PENDING = "pending"
    DONE = "done"
    CANCELLED = "cancelled"


class Channel(str, enum.Enum):
    EMAIL = "email"
    LINKEDIN = "linkedin"


class ActivityType(str, enum.Enum):
    """Activity log event kinds."""

    CREATED = "created"
    STATUS_CHANGED = "status_changed"
    RESEARCH_COMPLETED = "research_completed"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"
    DRAFT_GENERATED = "draft_generated"
    DRAFT_EDITED = "draft_edited"
    DRAFT_APPROVED = "draft_approved"
    DRAFT_REJECTED = "draft_rejected"
    DRAFT_SENT = "draft_sent"
    FOLLOWUP_CREATED = "followup_created"
    FOLLOWUP_COMPLETED = "followup_completed"
    NOTE = "note"


class CompanySource(str, enum.Enum):
    MANUAL = "manual"
    IMPORT = "csv_import"
    DEMO = "demo_seed"
