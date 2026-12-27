"""Ideal Customer Profile (ICP) & product configuration.

This is the single place to describe **what you sell and to whom**. Both the
AI prompts and the deterministic mock provider read from here, so changing this
file changes research, qualification and outreach behaviour everywhere.

The default configuration is a self-referential demo: ProspectAI describing
itself selling an AI prospecting platform to mid-market B2B companies.
"""
from __future__ import annotations

ICP_VERSION = "1.1"

SELLER = {
    "name": "Aisha Chen",
    "role": "Account Executive",
    "company": "ProspectAI",
    "product": "an AI-powered B2B sales prospecting & outreach platform",
}

#: What the product does, in one sentence (used in outreach prompts).
PRODUCT_CONTEXT = (
    "ProspectAI researches prospective customers from public information, "
    "scores lead fit against the ICP, drafts personalised email/LinkedIn "
    "outreach for human review, and tracks the pipeline with follow-up "
    "reminders and conversion analytics."
)

#: Value propositions used by the AI when drafting outreach (max 3 recommended).
VALUE_PROPS = [
    "cuts manual prospect research from ~2 hours per lead to under 5 minutes",
    "scores every lead against a versioned ICP so reps stop guessing which accounts deserve attention",
    "keeps outreach personalised and human-reviewed, with a full audit trail per lead",
]

TARGET_INDUSTRIES = [
    "SaaS",
    "Fintech",
    "Logistics & Supply Chain",
    "Manufacturing",
    "E-commerce & Retail",
    "Healthtech",
]

TARGET_SIZE_BANDS = ["51-200", "201-500", "501-1000", "1001-5000"]

GEOGRAPHIES = [
    "United States",
    "Canada",
    "United Kingdom",
    "Germany",
    "Netherlands",
    "Singapore",
    "Australia",
]

DISQUALIFIERS = [
    "B2C-only company (no B2B buyer journey)",
    "fewer than 20 employees (below the size band we can serve profitably)",
    "public sector / defence (long procurement, out of scope for now)",
    "no evidence of an outbound sales motion",
]

PAIN_THEMES = [
    "reps spend more time researching accounts than talking to buyers",
    "lead quality varies wildly because qualification is gut-feel, not scored",
    "outreach is generic, so reply rates are low",
    "follow-ups are forgotten because reminders live in nobody's head",
]

#: Guardrails baked into every outreach prompt (see COMPLIANCE.md).
OUTREACH_GUARDRAILS = [
    "never invent metrics, case studies, customer names or mutual connections",
    "never claim the recipient did something or showed interest they did not",
    "keep the email body under 120 words and the LinkedIn connection note under 280 characters",
    "write as one human to another; no spam patterns, no fake urgency, no 'just following up' filler",
    "the greeting is generic ('Hi there') because personal contact data is intentionally not auto-scraped; the reviewer personalises it before sending",
]
