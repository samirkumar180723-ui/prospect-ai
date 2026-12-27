"""API tests: health, CRUD, filters and the one-click pipeline."""
from __future__ import annotations

PAYLOAD = {
    "name": "Brightline Analytics",
    "website": "https://brightline.example.com",
    "industry": "SaaS",
    "size": "51-200",
    "location": "Austin, United States",
    "business_model": "Product analytics SaaS",
    "description": "Product analytics for B2B SaaS teams.",
}


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llm_provider"] == "mock"
    assert body["database"] == "ok"


def test_company_crud_roundtrip(client):
    created = client.post("/api/companies", json=PAYLOAD)
    assert created.status_code == 201
    company_id = created.json()["id"]
    assert created.json()["status"] == "new"

    duplicate = client.post("/api/companies", json=PAYLOAD)
    assert duplicate.status_code == 409

    detail = client.get(f"/api/companies/{company_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Brightline Analytics"
    assert detail.json()["research_reports"] == []

    missing = client.get("/api/companies/99999")
    assert missing.status_code == 404

    patched = client.patch(
        f"/api/companies/{company_id}", json={"status": "qualified"}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "qualified"

    deleted = client.delete(f"/api/companies/{company_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/companies/{company_id}").status_code == 404


def test_company_list_filters(client):
    for index, industry in enumerate(("SaaS", "Fintech", "Logistics")):
        client.post(
            "/api/companies",
            json={**PAYLOAD, "name": f"Company {index}", "industry": industry},
        )

    everything = client.get("/api/companies")
    assert everything.json()["total"] == 3

    search = client.get("/api/companies", params={"q": "Fintech"})
    assert search.json()["total"] == 1

    status_filter = client.get("/api/companies", params={"status": "new"})
    assert status_filter.json()["total"] == 3
    status_none = client.get("/api/companies", params={"status": "won"})
    assert status_none.json()["total"] == 0


def test_one_click_pipeline(client):
    company_id = client.post("/api/companies", json=PAYLOAD).json()["id"]

    result = client.post(f"/api/companies/{company_id}/run-pipeline")
    assert result.status_code == 200
    body = result.json()

    assert body["status"] == "qualified"
    assert body["research"]["summary"]
    assert body["qualification"]["fit_score"] >= 75
    assert len(body["drafts"]) == 2
    assert all(draft["status"] == "draft" for draft in body["drafts"])

    detail = client.get(f"/api/companies/{company_id}").json()
    assert detail["status"] == "qualified"
    assert len(detail["research_reports"]) == 1
    assert len(detail["qualifications"]) == 1
    assert len(detail["drafts"]) == 2
    assert len(detail["activities"]) >= 4  # created + research + qualified + 2 drafts


def test_workflow_order_is_enforced_via_api(client):
    company_id = client.post("/api/companies", json=PAYLOAD).json()["id"]
    early = client.post(f"/api/companies/{company_id}/qualify")
    assert early.status_code == 409
    assert "research" in early.json()["detail"].lower()


def test_prompts_endpoint_exposes_library(client):
    listing = client.get("/api/prompts")
    assert listing.status_code == 200
    keys = {item["key"] for item in listing.json()}
    assert "company_research" in keys

    detail = client.get("/api/prompts/outreach_email")
    assert detail.status_code == 200
    assert "Guardrails" in detail.json()["user"]

    missing = client.get("/api/prompts/does_not_exist")
    assert missing.status_code == 404
