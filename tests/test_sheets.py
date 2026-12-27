"""Google Sheets / CSV bridge tests (incl. HTTP round-trip + HubSpot export)."""
from __future__ import annotations

import csv
import io

from app.services import sheets


def _csv(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def test_template_imports_and_upserts(client):
    template = client.get("/api/import/template")
    assert template.status_code == 200
    assert template.headers["content-type"].startswith("text/csv")

    import_one = client.post(
        "/api/import/companies",
        files={"file": ("leads.csv", template.text.encode("utf-8"), "text/csv")},
    )
    assert import_one.status_code == 200
    assert import_one.json()["created"] == 2  # template ships two example rows
    assert import_one.json()["updated"] == 0

    import_again = client.post(
        "/api/import/companies",
        files={"file": ("leads.csv", template.text.encode("utf-8"), "text/csv")},
    )
    assert import_again.json()["created"] == 0
    assert import_again.json()["updated"] == 2


def test_import_reports_bad_rows(client):
    csv_text = (
        "name,industry\n"
        "Brightline Analytics,SaaS\n"
        ",MissingName\n"
    )
    result = client.post(
        "/api/import/companies",
        files={"file": ("leads.csv", csv_text.encode("utf-8"), "text/csv")},
    ).json()
    assert result["created"] == 1
    assert len(result["skipped"]) == 1
    assert "missing 'name'" in result["skipped"][0]


def test_import_without_file_is_rejected(client):
    response = client.post("/api/import/companies")
    assert response.status_code == 400


def test_export_round_trip_via_sheets_endpoint(client):
    # Create one company with a full pipeline state.
    company_id = client.post(
        "/api/companies",
        json={"name": "Brightline Analytics", "industry": "SaaS", "size": "51-200"},
    ).json()["id"]
    client.post(f"/api/companies/{company_id}/run-pipeline")

    exported = client.get("/api/export/companies")
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    rows = _csv(exported.text.lstrip("\ufeff"))
    assert len(rows) == 1

    row = rows[0]
    assert row["name"] == "Brightline Analytics"
    assert row["status"] == "qualified"
    assert int(row["fit_score"]) >= 75
    assert row["outreach_status"] == "draft"

    # Re-importing the export must not duplicate the company.
    reimport = client.post(
        "/api/import/companies",
        files={"file": ("export.csv", exported.text.encode("utf-8"), "text/csv")},
    ).json()
    assert reimport["created"] == 0
    assert reimport["updated"] == 1


def test_hubspot_export_uses_hubspot_columns(client):
    client.post("/api/companies", json={"name": "Brightline Analytics", "industry": "SaaS"})

    exported = client.get("/api/export/hubspot")
    assert exported.status_code == 200
    rows = _csv(exported.text.lstrip("\ufeff"))
    assert list(rows[0].keys()) == sheets.HUBSPOT_COLUMNS
    assert rows[0]["Company Name"] == "Brightline Analytics"
    assert rows[0]["Lead Status"] == "New"
