# Compliance & responsible-use policy

ProspectAI automates *research* and *drafting*, never unsolicited bulk
communication. This document is the contract the code enforces.

## Data collection

- **Public information only.** The research step works from a company's
  public footprint (website, press pages, job postings, public announcements).
- **No personal contact scraping.** The system intentionally does not harvest
  email addresses, phone numbers or LinkedIn profiles. Drafts open with a
  generic greeting; the human reviewer personalises the recipient before
  sending. This keeps you clear of scraping-driven GDPR/CCPA exposure and
  platform ToS violations.
- **Right to erasure.** `DELETE /api/companies/{id}` cascades every stored
  row (research, qualifications, drafts, follow-ups, activity log) for that
  lead. If someone asks to be forgotten, one call removes them entirely.

## Outreach guardrails (enforced in code, not just policy)

| Guardrail | Where it lives |
| --- | --- |
| Every draft starts as `draft` and is invisible to "send" | `app/enums.py`, `OutreachDraft.status` |
| `send` refuses anything not explicitly approved by a human | `app/routers/outreach.py::mark_sent` |
| **No bulk-send endpoint exists** — one reviewed draft at a time | asserted in `tests/test_review_gate.py` |
| The API never transmits a message; it records a human-sent one | no SMTP/LI client anywhere in the codebase |
| Prompts forbid invented metrics, customers or connections | `app/ai/icp.py::OUTREACH_GUARDRAILS` |
| Model output is validated against a schema before storage | `app/ai/provider.py::generate_structured` |
| Sample/mock output is labelled as such | every generated row stores its `model` |

## Legal context for outbound (know before you send)

- **CAN-SPAM (US):** honest subject lines, your real identity, a working
  opt-out, and no harvested addresses — the drafts' honest framing and the
  human review step exist to keep you compliant.
- **GDPR / ePrivacy (EU):** rely on legitimate interest for B2B outreach
  to corporate role addresses, respect objections immediately, and keep the
  audit trail this system produces. When in doubt, get consent first.
- **LinkedIn ToS:** automated messaging on LinkedIn is against their terms.
  The LinkedIn drafts here are copy-paste material for a human — that is why
  there is no LinkedIn integration, only a clipboard button.

## If you fork this

Keep the review gate. Removing `mark_sent`'s approval check is the single
change that turns this from "AI-assisted selling" into "a spam machine", and
it is the change you must not make.
