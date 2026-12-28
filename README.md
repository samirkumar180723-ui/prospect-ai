# 🎯 ProspectAI — AI-Powered B2B Sales Prospecting & Outreach Automation

An end-to-end system that **researches companies from public information, scores lead fit with an LLM against a versioned ICP, drafts personalised email + LinkedIn outreach for human review, schedules follow-ups, and reports conversion analytics** — with a hard human-review gate before anything can be sent.

Built with Python/FastAPI, vanilla JS, SQLite (SQLAlchemy), Streamlit and n8n. Works offline with a deterministic mock LLM (no API key needed for the demo or tests); plug in GPT / GLM / DeepSeek / Ollama via one env var.

[![CI](https://github.com/samirkumar180723-ui/prospect-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/samirkumar180723-ui/prospect-ai/actions)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/tests-38%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Screenshots

| Web app (FastAPI + vanilla JS) | Streamlit analytics |
| --- | --- |
| ![Dashboard](docs/screenshots/web-dashboard.png) | ![Streamlit dashboard](docs/screenshots/streamlit.png) |

| Lead detail: research + AI qualification + drafts | Human review gate |
| --- | --- |
| ![Lead detail](docs/screenshots/lead-detail.png) | ![Prompt library](docs/screenshots/prompts.png) |

## How it works

```mermaid
flowchart LR
    A[Company database\nSQLite via SQLAlchemy] --> B[Research & enrichment\nLLM + public info]
    B --> C[AI lead qualification\nfit score vs versioned ICP]
    C --> D[Personalised outreach\nemail + LinkedIn drafts]
    D --> E{Human review\ngate}
    E -- approve --> F[Mark sent\n+ auto follow-up]
    E -- reject --> G[Rejected, kept for audit]
    F --> H[Follow-up reminders\nAPI · CLI · n8n digest]
    H --> I[Analytics dashboard\nfunnel & conversion]
    C -. CSV .-> J[Google Sheets / HubSpot]
    A -. CSV .-> J
```

**The workflow, step by step:**

1. **Companies are added** — manually, via CSV import, or with the seeded demo data.
2. **Research & enrichment** — an LLM turns public information into a structured brief: what they do, offerings, business model, recent signals, suggested sources.
3. **AI qualification** — the lead is scored 0–100 against a *versioned* ICP (target industries, size bands, geographies, disqualifiers). Hot/warm/cold, with pain points, buying signals, a recommended angle and a rationale. Disqualified leads are parked with a reason.
4. **Outreach generation** — email and LinkedIn drafts are written from the research + qualification, under guardrails baked into the prompts (no invented metrics, no fake urgency, <120 words).
5. **Human review gate** — drafts are `draft → approved → sent`. Only an explicit per-draft approval unlocks "send", there is **no bulk-send endpoint** (asserted by a test), and the API itself never transmits a message — it records that a human sent it from their own account.
6. **Follow-ups** — sending auto-schedules a +7-day reminder; reminders are served via API (n8n digest), CLI (`python -m app.reminders`) and both dashboards.
7. **Analytics** — funnel and conversion rates computed from the activity log (so late-stage exits still count), follow-up health, weekly trend, AI fit by industry.

## Feature checklist (from the spec)

| # | Requirement | Where |
| --- | --- | --- |
| 1 | Company research & enrichment | `app/ai/pipeline.py::run_research`, prompt `company_research` |
| 2 | AI-based lead qualification | `run_qualification`, ICP in `app/ai/icp.py` |
| 3 | Structured prompts for company analysis | `app/ai/prompts.py` — versioned templates, validated variables, JSON schemas; browsable at `#/prompts` and `GET /api/prompts` |
| 4 | Personalised outreach generation | `generate_outreach` — email + LinkedIn drafts |
| 5 | Automated follow-up reminders | auto-scheduled on send, `GET /api/followups`, `python -m app.reminders`, n8n workflow |
| 6 | CRM / Google Sheets synchronisation | CSV import/export (Sheets-ready) + HubSpot company-import export |
| 7 | Lead status tracking | 9-stage lifecycle, every transition logged in an audit trail |
| 8 | Conversion analytics dashboard | `GET /api/analytics/overview`, web dashboard, Streamlit app |

## Quickstart

```bash
git clone https://github.com/samirkumar180723-ui/prospect-ai
cd prospect-ai
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m app.seed          # 19 fictional demo companies, full pipeline states
uvicorn app.main:app --reload
```

Then open:

- **http://localhost:8000** — the web app (dashboard, leads, lead detail, research/import, prompt library)
- **http://localhost:8000/docs** — interactive API docs (OpenAPI)
- **http://localhost:8501** — the Streamlit analytics dashboard: `streamlit run dashboard/app.py`

Everything works with **zero API keys**: the default `LLM_PROVIDER=mock` produces deterministic, clearly-labelled sample output, which is what the demo data and tests use.

### Using a real LLM

Copy `.env.example` to `.env` and set `LLM_PROVIDER=openai` plus any OpenAI-compatible endpoint:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | Key needed |
| --- | --- | --- | --- |
| OpenAI GPT | `https://api.openai.com/v1` | `gpt-4o-mini` | yes |
| Zhipu GLM | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` | yes |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` | yes |
| Ollama (local) | `http://localhost:11434/v1` | `llama3.1` | no |

Every generated row records which model and prompt version produced it, so results stay traceable. Model output is schema-validated before it can touch the database (`generate_structured`).

### The one-click demo

`POST /api/companies/{id}/run-pipeline` runs research → qualification → outreach drafting in one call; the "Research & Import" page has a checkbox that fires it for any company you add.

## Automation (n8n)

`n8n/followup-digest.json` is an importable workflow:

```
Every day 08:00 → GET /api/followups?within_days=7 → build digest → (anything due?) → Slack
```

Import it in n8n, point the URL at your deployment, connect Slack (or swap in Email/Teams), and your team gets every due and overdue follow-up in one message each morning. The CLI equivalent (`python -m app.reminders`, JSON output with `--format json`) covers cron and Make.com the same way.

## Google Sheets & HubSpot

- **Sheets → app**: download the import template (`GET /api/import/template`), fill rows in a shared Sheet, download/upload the CSV → `POST /api/import/companies`. Existing companies are updated (matched by name), bad rows are reported per-line.
- **App → Sheets**: `GET /api/export/companies` — the full pipeline view (firmographics, status, fit score, outreach status, next follow-up) in the same column layout, so the template and the export round-trip (tested).
- **App → HubSpot**: `GET /api/export/hubspot` produces HubSpot's company-import column format (Settings → Import → Companies). Sync is deliberately export-first: no contact data is stored, so nothing personal ever leaves the system.

## API tour

| Endpoint | Purpose |
| --- | --- |
| `POST /api/companies` / `GET /api/companies` | CRUD + search/filter (text, status, industry, fit category) |
| `POST /api/companies/{id}/research` | AI research & enrichment |
| `POST /api/companies/{id}/qualify` | AI qualification vs ICP |
| `POST /api/companies/{id}/outreach` | generate email/LinkedIn drafts |
| `POST /api/companies/{id}/run-pipeline` | all three steps in one call |
| `PATCH /api/outreach/{id}` | human edit (marks `edited_by_human`) |
| `POST /api/outreach/{id}/approve` · `/reject` · `/send` | **the review gate** |
| `GET/POST /api/followups`, `POST /api/followups/{id}/complete` | reminders |
| `GET /api/analytics/overview` | funnel, conversion, follow-up health, trends |
| `GET /api/prompts` | the exact prompts the system sends |
| `POST /api/import/companies`, `GET /api/export/*` | CSV bridge (Sheets/HubSpot) |
| `GET /api/health` | liveness + provider info |

Optional shared-secret auth: set `API_TOKEN` in `.env` and every `/api/*` call must carry `X-API-Token`.

## Testing

```bash
python -m pytest -q        # 38 tests: prompts, providers, pipeline, review gate,
                           # follow-ups, CSV round-trip, analytics math
```

Highlights worth reading in `tests/`:

- `test_review_gate.py` — proves an unapproved draft cannot be sent, that no bulk-send route exists, and that send auto-schedules the follow-up.
- `test_sheets.py` — import/export round-trip preserves data and never duplicates.
- `test_pipeline.py` — the full NEW → researching → qualified → drafts flow, including the disqualification path.

## Project structure

```
app/
  main.py            FastAPI app: routers, error mapping, static SPA mount
  config.py          env settings (.env): DB, LLM provider, optional API token
  models.py          SQLAlchemy: Company, ResearchReport, Qualification,
                     OutreachDraft, FollowUp, ActivityLog
  enums.py           pipeline statuses & labels (single source of truth)
  ai/
    prompts.py       versioned prompt library (render-validated variables)
    provider.py      OpenAI-compatible client + deterministic mock provider
    pipeline.py       research → qualification → outreach orchestration
    icp.py           the ICP & product config — edit this to re-target the system
    mock_knowledge.py industry profiles powering the offline mock
  routers/           companies, outreach (review gate), followups, analytics,
                     prompts, import_export
  services/          analytics, CSV/Sheets bridge, reminders, activity log
  static/            the vanilla JS single-page app (no build step)
dashboard/app.py     Streamlit analytics dashboard
n8n/                 importable automation workflow
tests/               pytest suite (38 tests)
```

## Compliance & responsible use

Short version: **public data only, no scraped personal contacts, explicit human approval before every message, no bulk sending.** The review gate and the absence of a bulk endpoint are enforced in code and pinned by tests. Details — including GDPR/CAN-SPAM notes and a right-to-erasure endpoint — in [COMPLIANCE.md](COMPLIANCE.md).

## Roadmap

- [ ] Web research grounding (fetch the company site / careers page before prompting)
- [ ] HubSpot write-back via their API (currently export-only, deliberately)
- [ ] A/B testing of outreach variants with reply tracking
- [ ] Postgres migration path (SQLAlchemy makes it a connection-string change)
- [ ] Multi-user auth (currently single-tenant with optional API token)

## License

[MIT](LICENSE) — built as a portfolio project. Demo data uses fictional companies; every generated row is labelled with the model (or `demo-seed`) that produced it.
