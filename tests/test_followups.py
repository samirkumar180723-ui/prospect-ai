"""Follow-up reminder tests: API + CLI."""
from __future__ import annotations

from datetime import date, timedelta


def _setup_company_with_followup(client, due_in_days):
    import uuid

    unique = uuid.uuid4().hex[:8]
    company_id = client.post(
        "/api/companies",
        json={"name": f"Lead {unique}", "industry": "SaaS"},
    ).json()["id"]
    created = client.post(
        "/api/followups",
        json={
            "company_id": company_id,
            "title": "Nudge if no reply",
            "due_date": (date.today() + timedelta(days=due_in_days)).isoformat(),
            "note": "Standard cadence.",
        },
    )
    assert created.status_code == 201
    assert created.json()["company_name"] == f"Lead {unique}"
    return company_id, created.json()["id"]


def test_due_followups_listing(client):
    _setup_company_with_followup(client, due_in_days=3)
    _setup_company_with_followup(client, due_in_days=30)  # outside the window

    within_week = client.get("/api/followups", params={"within_days": 7})
    assert within_week.status_code == 200
    rows = within_week.json()
    assert len(rows) == 1
    assert rows[0]["title"] == "Nudge if no reply"
    assert rows[0]["overdue"] is False

    wide = client.get("/api/followups", params={"within_days": 31})
    assert len(wide.json()) == 2


def test_overdue_flag_and_completion(client):
    _setup_company_with_followup(client, due_in_days=-2)  # overdue

    overdue = client.get("/api/followups", params={"within_days": 7})
    assert overdue.json()[0]["overdue"] is True

    followup_id = overdue.json()[0]["id"]
    completed = client.post(f"/api/followups/{followup_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["status"] == "done"
    assert completed.json()["completed_at"]

    again = client.post(f"/api/followups/{followup_id}/complete")
    assert again.status_code == 409

    remaining = client.get("/api/followups", params={"within_days": 7})
    assert remaining.json() == []


def test_followup_requires_existing_company(client):
    response = client.post(
        "/api/followups",
        json={
            "company_id": 9999,
            "title": "Ghost company",
            "due_date": date.today().isoformat(),
        },
    )
    assert response.status_code == 404


def test_reminders_cli(client, capsys):
    """``python -m app.reminders`` must run against the same database."""
    from app import reminders as reminders_cli

    _setup_company_with_followup(client, due_in_days=1)
    assert reminders_cli.main(["--within-days", "7"]) == 0
    out = capsys.readouterr().out
    assert "Nudge if no reply" in out

    assert reminders_cli.main(["--format", "json"]) == 0
    assert '"title": "Nudge if no reply"' in capsys.readouterr().out
