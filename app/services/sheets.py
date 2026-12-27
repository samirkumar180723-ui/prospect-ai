"""Google Sheets / HubSpot bridge via CSV import & export.

Google Sheets workflow: File > Import the exported CSV (or share a Sheet with
an n8n/Make automation), edit/add rows, download as CSV, POST it to
``/api/import/companies``. The same template doubles as a HubSpot company
import file.
"""
from __future__ import annotations

import csv
import io
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.pipeline import latest_qualification
from app.enums import CompanySource, DraftStatus, FollowUpStatus, LeadStatus
from app.models import Company, FollowUp, OutreachDraft

#: Column order shared by the import template and the export files.
IMPORT_COLUMNS = [
    "name",
    "website",
    "industry",
    "size",
    "location",
    "business_model",
    "description",
]

HUBSPOT_COLUMNS = [
    "Company Name",
    "Company Domain Name",
    "Industry",
    "City",
    "Number of Employees",
    "Description",
    "Lead Status",
]

STATUS_TO_HUBSPOT = {
    LeadStatus.NEW: "New",
    LeadStatus.RESEARCHING: "In Progress",
    LeadStatus.QUALIFIED: "Qualified",
    LeadStatus.DISQUALIFIED: "Unqualified",
    LeadStatus.CONTACTED: "Attempted Contact",
    LeadStatus.ENGAGED: "Engaged",
    LeadStatus.MEETING_BOOKED: "In Meeting",
    LeadStatus.WON: "Customer",
    LeadStatus.LOST: "Lost",
}


def import_companies_csv(db: Session, text: str) -> tuple[int, int, list[str]]:
    """Upsert companies from CSV text (headers must include ``name``).

    Returns ``(created, updated, skipped)`` where skipped holds one human-
    readable reason per bad row.
    """
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if reader.fieldnames is None or not any(f and f.strip().lower() == "name" for f in reader.fieldnames):
        return 0, 0, ["file has no header row containing a 'name' column"]

    created = updated = 0
    skipped: list[str] = []
    for row_number, row in enumerate(reader, start=2):  # 2 = first data row
        clean = {
            (key or "").strip().lower(): (value or "").strip()
            for key, value in row.items()
        }
        name = clean.get("name", "")
        if not name:
            skipped.append(f"row {row_number}: missing 'name'")
            continue

        existing = db.scalar(select(Company).where(Company.name == name))
        values = {
            field: clean.get(field) or None
            for field in IMPORT_COLUMNS
            if field != "name"
        }
        if existing is None:
            db.add(
                Company(
                    name=name,
                    source=CompanySource.IMPORT,
                    status=LeadStatus.NEW,
                    **values,
                )
            )
            created += 1
        else:
            for field, value in values.items():
                if value:  # never blank out existing data with empty cells
                    setattr(existing, field, value)
            updated += 1

    db.commit()
    return created, updated, skipped


def _next_follow_up_date(db: Session, company_id: int) -> date | None:
    return db.scalar(
        select(FollowUp.due_date)
        .where(
            FollowUp.company_id == company_id,
            FollowUp.status == FollowUpStatus.PENDING,
        )
        .order_by(FollowUp.due_date)
        .limit(1)
    )


def _latest_draft_status(db: Session, company_id: int) -> str:
    row = db.execute(
        select(OutreachDraft.status)
        .where(OutreachDraft.company_id == company_id)
        .order_by(OutreachDraft.created_at.desc(), OutreachDraft.id.desc())
        .limit(1)
    ).first()
    return row[0].value if row else ""


def export_companies_csv(db: Session) -> str:
    """Full pipeline snapshot in the same shape as the import template."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        IMPORT_COLUMNS
        + ["status", "fit_score", "fit_category", "outreach_status", "next_follow_up"]
    )
    for company in db.scalars(select(Company).order_by(Company.name)):
        qualification = latest_qualification(db, company.id)
        writer.writerow(
            [
                company.name,
                company.website or "",
                company.industry or "",
                company.size or "",
                company.location or "",
                company.business_model or "",
                (company.description or "").replace("\n", " "),
                company.status.value,
                qualification.fit_score if qualification else "",
                qualification.fit_category.value if qualification else "",
                _latest_draft_status(db, company.id),
                _next_follow_up_date(db, company.id) or "",
            ]
        )
    return buffer.getvalue()


def export_hubspot_csv(db: Session) -> str:
    """Companies in HubSpot's company-import column format."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(HUBSPOT_COLUMNS)
    for company in db.scalars(select(Company).order_by(Company.name)):
        writer.writerow(
            [
                company.name,
                (company.website or "").replace("https://", "").replace("http://", "").rstrip("/"),
                company.industry or "",
                (company.location or "").split(",")[0].strip(),
                company.size or "",
                (company.description or "").replace("\n", " "),
                STATUS_TO_HUBSPOT.get(company.status, "New"),
            ]
        )
    return buffer.getvalue()


def import_template_csv() -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(IMPORT_COLUMNS)
    writer.writerow(
        [
            "Northwind Traders",
            "https://northwindtraders.example.com",
            "Logistics & Supply Chain",
            "201-500",
            "Rotterdam, Netherlands",
            "3PL services",
            "Mid-market freight forwarder expanding into Benelux.",
        ]
    )
    writer.writerow(
        [
            "Copperline Software",
            "https://copperline.example.com",
            "SaaS",
            "51-200",
            "Austin, United States",
            "B2B SaaS",
            "Field-service management platform for equipment dealers.",
        ]
    )
    return buffer.getvalue()
