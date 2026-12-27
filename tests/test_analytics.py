"""Analytics endpoint tests: funnel consistency and conversion math."""
from __future__ import annotations


def test_empty_analytics_are_well_formed(client):
    body = client.get("/api/analytics/overview").json()
    assert body["funnel"]["total"] == 0
    assert body["conversion"] == {
        "researched": 0.0,
        "qualified": 0.0,
        "contacted": 0.0,
        "engaged": 0.0,
        "won": 0.0,
    }
    assert body["weekly_activity"]  # 12 zero-filled weeks
    assert body["follow_ups"]["pending"] == 0


def test_funnel_counts_after_pipeline_runs(client):
    # Three companies; one goes the full way to 'sent'.
    ids = []
    for index in range(3):
        ids.append(
            client.post(
                "/api/companies",
                json={
                    "name": f"Company {index}",
                    "industry": "SaaS",
                    "size": "51-200",
                    "location": "Austin, United States",
                },
            ).json()["id"]
        )
    for company_id in ids[:2]:
        client.post(f"/api/companies/{company_id}/run-pipeline")

    # Company 0: approve + send the email draft.
    drafts = client.get(f"/api/companies/{ids[0]}").json()["drafts"]
    email = next(d for d in drafts if d["channel"] == "email")
    client.post(f"/api/outreach/{email['id']}/approve")
    client.post(f"/api/outreach/{email['id']}/send")

    body = client.get("/api/analytics/overview").json()
    funnel = body["funnel"]
    assert funnel["total"] == 3
    assert funnel["researched"] == 2
    assert funnel["qualified"] == 2
    assert funnel["contacted"] == 1
    assert funnel["engaged"] == 0

    conversion = body["conversion"]
    assert conversion["researched"] == round(200 / 3, 1)
    assert conversion["qualified"] == 100.0
    assert conversion["contacted"] == 50.0

    assert body["drafts_by_status"]["sent"] == 1
    assert body["drafts_by_status"]["draft"] == 3  # 1 email + 1 li per company, 1 sent

    assert body["follow_ups"]["pending"] == 1  # auto-scheduled on send
    assert body["follow_ups"]["due"] == 0  # due in 7 days, not today

    industries = {row["industry"] for row in body["avg_fit_by_industry"]}
    assert industries == {"SaaS"}
    assert body["weekly_activity"][-1]["created"] == 3


def test_pipeline_totals_by_status(client):
    client.post("/api/companies", json={"name": "A", "industry": "SaaS"})
    client.post("/api/companies", json={"name": "B", "industry": "SaaS"})
    body = client.get("/api/analytics/overview").json()
    assert body["totals"]["new"] == 2
    assert sum(body["totals"].values()) == 2
    assert body["sources"]["manual"] == 2
