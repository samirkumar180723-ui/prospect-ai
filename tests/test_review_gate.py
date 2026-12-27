"""The human-review gate: nothing is sent without an explicit human approval.

Also asserts that no bulk-send endpoint exists, by design.
"""
from __future__ import annotations

import pytest
from fastapi.routing import APIRoute


def _drafts(client):
    company_id = client.post(
        "/api/companies",
        json={
            "name": "Brightline Analytics",
            "website": "https://brightline.example.com",
            "industry": "SaaS",
            "size": "51-200",
            "location": "Austin, United States",
        },
    ).json()["id"]
    client.post(f"/api/companies/{company_id}/run-pipeline")
    return client.get(f"/api/companies/{company_id}").json()["drafts"], company_id


def test_send_refuses_unapproved_draft(client):
    drafts, _ = _drafts(client)
    email = next(d for d in drafts if d["channel"] == "email")

    blocked = client.post(f"/api/outreach/{email['id']}/send")
    assert blocked.status_code == 409
    assert "approve" in blocked.json()["detail"].lower()


def test_approve_then_send_marks_contacted_and_schedules_followup(client):
    drafts, company_id = _drafts(client)
    email = next(d for d in drafts if d["channel"] == "email")

    approved = client.post(f"/api/outreach/{email['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_at"]

    sent = client.post(f"/api/outreach/{email['id']}/send")
    assert sent.status_code == 200
    body = sent.json()
    assert body["status"] == "sent"
    assert body["sent_at"]

    detail = client.get(f"/api/companies/{company_id}").json()
    assert detail["status"] == "contacted"

    followups = [f for f in detail["follow_ups"] if f["status"] == "pending"]
    assert len(followups) == 1
    assert followups[0]["draft_id"] == email["id"]

    # double send is rejected
    again = client.post(f"/api/outreach/{email['id']}/send")
    assert again.status_code == 409

    # sent drafts can no longer be edited
    edit = client.patch(
        f"/api/outreach/{email['id']}", json={"body": "rewritten"}
    )
    assert edit.status_code == 409


def test_reject_flow(client):
    drafts, _ = _drafts(client)
    linkedin = next(d for d in drafts if d["channel"] == "linkedin")

    rejected = client.post(f"/api/outreach/{linkedin['id']}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    send = client.post(f"/api/outreach/{linkedin['id']}/send")
    assert send.status_code == 409
    assert "Rejected" in send.json()["detail"]


def test_human_edit_marks_draft(client):
    drafts, _ = _drafts(client)
    email = next(d for d in drafts if d["channel"] == "email")

    edited = client.patch(
        f"/api/outreach/{email['id']}",
        json={"subject": "A sharper subject", "body": email["body"] + "\n— edited"},
    )
    assert edited.status_code == 200
    assert edited.json()["edited_by_human"] is True
    assert edited.json()["subject"] == "A sharper subject"


def test_no_bulk_send_endpoint_exists():
    """Bulk unsolicited sending is out of scope by design (COMPLIANCE.md)."""
    from app.main import app

    bulk_routes = [
        route.path
        for route in app.routes
        if isinstance(route, APIRoute) and "bulk" in route.path.lower()
    ]
    assert bulk_routes == []

    send_routes = [
        route.path
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.endswith("/send")
    ]
    assert send_routes == ["/api/outreach/{draft_id}/send"]  # per-draft only
