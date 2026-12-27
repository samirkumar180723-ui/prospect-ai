"""ProspectAI — Streamlit analytics dashboard.

Run from the repository root:
    streamlit run dashboard/app.py

Reads the same SQLite database as the FastAPI backend.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # allow `streamlit run dashboard/app.py`
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.enums import DraftStatus, FollowUpStatus, LeadStatus  # noqa: E402
from app.models import Company, FollowUp, OutreachDraft, Qualification  # noqa: E402
from app.services.analytics import overview  # noqa: E402

st.set_page_config(
    page_title="ProspectAI — Pipeline Analytics",
    page_icon="🎯",
    layout="wide",
)

FUNNEL_ORDER = [
    ("total", "Total leads"),
    ("researched", "Researched"),
    ("qualified", "Qualified"),
    ("contacted", "Contacted"),
    ("engaged", "Engaged"),
    ("meeting_booked", "Meetings"),
    ("won", "Won"),
]


@st.cache_data(ttl=60)
def load_overview() -> dict:
    init_db()
    with SessionLocal() as db:
        return overview(db)


@st.cache_data(ttl=60)
def load_leads() -> pd.DataFrame:
    with SessionLocal() as db:
        from sqlalchemy import select

        rows = db.execute(
            select(
                Company.id,
                Company.name,
                Company.industry,
                Company.size,
                Company.location,
                Company.status,
                Qualification.fit_score,
                Qualification.fit_category,
                OutreachDraft.status.label("outreach"),
            )
            .join(Qualification, Qualification.company_id == Company.id, isouter=True)
            .join(OutreachDraft, OutreachDraft.company_id == Company.id, isouter=True)
            .order_by(Company.id, Qualification.created_at, OutreachDraft.created_at)
        ).all()
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame = frame.drop_duplicates(subset=["id"], keep="last")
    return frame


@st.cache_data(ttl=60)
def load_followups() -> pd.DataFrame:
    import datetime as dt

    with SessionLocal() as db:
        from sqlalchemy import select

        rows = db.execute(
            select(FollowUp).where(FollowUp.status == FollowUpStatus.PENDING)
        ).scalars().all()
    today = dt.date.today()
    data = [
        {
            "due_date": row.due_date,
            "company_id": row.company_id,
            "title": row.title,
            "note": row.note,
            "overdue": row.due_date < today,
        }
        for row in rows
    ]
    return pd.DataFrame(data)


def main() -> None:
    settings = get_settings()
    st.title("🎯 ProspectAI — Pipeline Analytics")
    st.caption(
        "AI-powered B2B prospecting: research → qualification → human-reviewed outreach → follow-ups. "
        f"LLM provider: **{settings.llm_provider}** · database: `{settings.db_url.split('///')[-1]}`"
    )

    data = load_overview()
    funnel, conversion, follow_ups = data["funnel"], data["conversion"], data["follow_ups"]

    if funnel["total"] == 0:
        st.info(
            "No data yet. Start the backend (`uvicorn app.main:app`), add or import leads "
            "(or run `python -m app.seed` for the demo dataset), then refresh."
        )
        return

    # --- KPI row ------------------------------------------------------------
    kpis = [
        ("Leads in pipeline", funnel["total"], f"{funnel['researched']} researched"),
        ("AI-qualified", funnel["qualified"], f"{conversion['qualified']}% of researched"),
        ("Contacted", funnel["contacted"], f"{conversion['contacted']}% of qualified"),
        ("Engaged", funnel["engaged"], f"{conversion['engaged']}% of contacted"),
        ("Meetings booked", funnel["meeting_booked"], f"{funnel['won']} won"),
        ("Overdue follow-ups", follow_ups["overdue"], f"{follow_ups['pending']} pending"),
    ]
    columns = st.columns(6)
    for column, (label, value, hint) in zip(columns, kpis):
        column.metric(label, value, hint)

    # --- Funnel ---------------------------------------------------------------
    left, right = st.columns([2, 3])

    with left:
        st.subheader("Conversion funnel")
        funnel_frame = pd.DataFrame(
            [(label, funnel[key]) for key, label in FUNNEL_ORDER],
            columns=["Stage", "Companies"],
        ).set_index("Stage")
        st.bar_chart(funnel_frame, use_container_width=True, height=300)
        st.dataframe(
            funnel_frame.assign(
                conversion=[
                    "—",
                    f"{conversion['researched']}%",
                    f"{conversion['qualified']}%",
                    f"{conversion['contacted']}%",
                    f"{conversion['engaged']}%",
                    "—",
                    f"{conversion['won']}% of contacted",
                ]
            ),
            use_container_width=True,
        )

    with right:
        st.subheader("Pipeline by status")
        active = {k: v for k, v in data["totals"].items() if v > 0}
        status_frame = pd.DataFrame(
            [(k.replace("_", " "), v) for k, v in active.items()],
            columns=["Status", "Leads"],
        ).set_index("Status")
        st.bar_chart(status_frame, use_container_width=True, height=300, color="#4f46e5")

        st.subheader("Outreach drafts by status")
        drafts = data["drafts_by_status"]
        draft_frame = pd.DataFrame(
            [(k.replace("_", " "), v) for k, v in drafts.items()],
            columns=["Status", "Drafts"],
        ).set_index("Status")
        st.bar_chart(draft_frame, use_container_width=True, height=240, color="#10b981")
        st.caption(
            f"{drafts.get('sent', 0)} sent — every one of them explicitly approved by a human first "
            "(no bulk sending, by design)."
        )

    # --- Industry fit & weekly trend ------------------------------------------
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Average AI fit score by industry")
        industry = data["avg_fit_by_industry"]
        if industry:
            industry_frame = pd.DataFrame(industry).set_index("industry")[
                ["avg_fit_score", "companies"]
            ]
            st.bar_chart(industry_frame["avg_fit_score"], use_container_width=True, height=300)
            st.dataframe(industry_frame, use_container_width=True)
        else:
            st.info("No qualifications yet.")

    with col_b:
        st.subheader("Weekly activity — leads created & messages sent")
        weekly_frame = pd.DataFrame(data["weekly_activity"]).set_index("week")
        st.area_chart(weekly_frame, use_container_width=True, height=300, color=["#4f46e5", "#10b981"])
        st.caption("Purple: new leads added · Green: outreach messages sent")

    # --- Follow-up desk --------------------------------------------------------
    st.subheader("🔔 Follow-up desk (pending reminders)")
    followup_frame = load_followups()
    if followup_frame.empty:
        st.success("Nothing pending — the pipeline is fully caught up. 🎉")
    else:
        followup_frame = followup_frame.sort_values("due_date")
        st.dataframe(
            followup_frame,
            use_container_width=True,
            hide_index=True,
            column_config={
                "due_date": st.column_config.DateColumn("Due", format="YYYY-MM-DD"),
                "company_id": st.column_config.NumberColumn("Company ID"),
                "title": "Reminder",
                "note": "Note",
                "overdue": st.column_config.CheckboxColumn("Overdue"),
            },
        )
        st.caption(
            "This table is also served at `GET /api/followups` for the n8n daily-digest workflow, "
            "or from the CLI: `python -m app.reminders`."
        )

    # --- Lead table --------------------------------------------------------------
    st.subheader("Leads")
    leads = load_leads()
    if not leads.empty:
        status_filter = st.multiselect(
            "Filter by status",
            options=[status.value for status in LeadStatus],
            default=[],
        )
        view = leads[~leads["id"].duplicated(keep="last")]
        if status_filter:
            view = view[view["status"].isin(status_filter)]
        st.dataframe(view, use_container_width=True, hide_index=True, height=420)


main()
