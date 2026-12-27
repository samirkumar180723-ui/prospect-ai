"""Versioned prompt library — the system's source of truth for AI behaviour.

Every AI capability is a :class:`PromptTemplate` with:
  * a stable ``key`` and semantic ``version`` (bumped whenever the wording
    changes, so stored results can be traced to the prompt that made them),
  * a strict ``user`` template whose variables are *validated on render*
    (missing or unexpected fields raise instead of silently producing a
    half-filled prompt),
  * a machine-readable ``TASK:`` tag the offline mock provider dispatches on.

The library is exposed via ``GET /api/prompts`` so reviewers can inspect the
exact prompts the system sends — no hidden behaviour.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai import schemas
from app.ai.icp import ICP_VERSION

_PLACEHOLDER_RE = re.compile(r"(?<!\{)\{([a-z_][a-z0-9_]*)\}(?!\})")


@dataclass(frozen=True)
class PromptTemplate:
    key: str
    version: str
    description: str
    system: str
    user: str
    output_model: type

    @property
    def variables(self) -> tuple[str, ...]:
        return tuple(sorted(set(_PLACEHOLDER_RE.findall(self.user))))

    def render(self, **fields) -> str:
        """Format the user prompt, failing loudly on wrong inputs.

        Prompt bugs are the classic silent failure mode: a missing variable
        would produce an empty section and the LLM would happily improvise.
        Here it raises instead.
        """
        expected = set(self.variables)
        provided = set(fields)
        missing = expected - provided
        if missing:
            raise ValueError(f"[{self.key}] prompt missing variables: {sorted(missing)}")
        unexpected = provided - expected
        if unexpected:
            raise ValueError(f"[{self.key}] prompt got unexpected variables: {sorted(unexpected)}")
        return self.user.format(**fields)


_RESEARCH = PromptTemplate(
    key="company_research",
    version="1.3.0",
    description="Enrich a lead from public information: what they do, how they make money, and what is changing.",
    system=(
        "TASK: company_research\n"
        "You are a meticulous B2B sales research analyst. You work only from "
        "publicly available information and you never fabricate facts, funding "
        "rounds, customers or revenue. Respond with a single JSON object and "
        "nothing else — no markdown fences, no commentary."
    ),
    user=(
        "Research the company below for a B2B sales conversation.\n"
        "\n"
        "Company name: {name}\n"
        "Website: {website}\n"
        "Industry: {industry}\n"
        "Size band: {size}\n"
        "Location: {location}\n"
        "\n"
        "Tasks:\n"
        "1. Summarise what the company does and how it makes money.\n"
        "2. List its main offerings.\n"
        "3. Describe its likely target customers.\n"
        "4. Identify 2-4 recent, publicly observable signals (product launches, "
        "hiring patterns, expansion) that could matter to a sales conversation.\n"
        "\n"
        "Return ONLY a JSON object with exactly these keys:\n"
        '{{\n'
        '  "summary": "string, under 120 words",\n'
        '  "offerings": ["string", ...],\n'
        '  "target_customers": "string",\n'
        '  "business_model": "string",\n'
        '  "recent_signals": [{{"type": "hiring|expansion|product|other", "detail": "string"}}, ...],\n'
        '  "sources": ["suggested public URL", ...]\n'
        '}}\n'
        "\n"
        "Rules:\n"
        "- Base every statement on public information (website, press releases, "
        "job postings, industry context). Never invent funding, customer names, "
        "revenue figures or partnerships.\n"
        "- If a field cannot be inferred, return an empty value for it rather "
        "than guessing.\n"
        "- Sources should be pages where such information would typically be "
        "published (company website, careers page, press page)."
    ),
    output_model=schemas.ResearchResult,
)

_QUALIFICATION = PromptTemplate(
    key="lead_qualification",
    version="1.2.0",
    description="Score lead fit against the configured ICP and surface pain points and buying signals.",
    system=(
        "TASK: lead_qualification\n"
        "You are a rigorous B2B lead-qualification analyst. You score leads "
        "honestly against the ICP and you are comfortable recommending "
        "disqualification when the fit is weak — a false positive wastes "
        "expensive sales time. Respond with a single JSON object and nothing "
        "else."
    ),
    user=(
        "Score the lead below against the Ideal Customer Profile.\n"
        "\n"
        "=== ICP (version {icp_version}) ===\n"
        "Product being sold: {product_context}\n"
        "Target industries: {target_industries}\n"
        "Target size bands: {target_size_bands}\n"
        "Target geographies: {geographies}\n"
        "Disqualifiers: {disqualifiers}\n"
        "\n"
        "=== COMPANY ===\n"
        "Company name: {name}\n"
        "Industry: {industry}\n"
        "Size band: {size}\n"
        "Location: {location}\n"
        "\n"
        "=== RESEARCH SUMMARY ===\n"
        "{research_summary}\n"
        "\n"
        "=== PAIN THEMES OUR PRODUCT SOLVES ===\n"
        "{pain_themes}\n"
        "\n"
        "Tasks:\n"
        "1. Give a fit_score from 0 to 100 and a fit_category "
        "(hot >= 75, warm >= 50, cold < 50).\n"
        "2. Identify 2-3 specific pain points this company likely experiences "
        "that our product addresses.\n"
        "3. List observable buying signals taken from the research.\n"
        "4. Recommend the single best outreach angle.\n"
        "5. If the company clearly does not fit the ICP, set fit_category to "
        "cold and explain why in disqualify_reason.\n"
        "\n"
        "Return ONLY a JSON object with exactly these keys:\n"
        '{{\n'
        '  "fit_score": 0,\n'
        '  "fit_category": "hot" | "warm" | "cold",\n'
        '  "pain_points": [{{"title": "string", "detail": "string"}}, ...],\n'
        '  "buying_signals": ["string", ...],\n'
        '  "recommended_angle": "string",\n'
        '  "disqualify_reason": "string, empty if qualified",\n'
        '  "rationale": "string"\n'
        '}}'
    ),
    output_model=schemas.QualificationResult,
)

_EMAIL = PromptTemplate(
    key="outreach_email",
    version="1.4.0",
    description="Draft a short, specific cold email grounded in research and qualification.",
    system=(
        "TASK: outreach_email\n"
        "You are an experienced B2B copywriter who writes short, specific, "
        "respectful cold emails. You never use spam patterns and never "
        "fabricate claims. Respond with a single JSON object and nothing else."
    ),
    user=(
        "Write a cold outreach email to the company below.\n"
        "\n"
        "=== SENDER ===\n"
        "Name: {sender_name}\n"
        "Company: {sender_company}\n"
        "Product: {product_context}\n"
        "\n"
        "=== VALUE PROPOSITIONS ===\n"
        "{value_props}\n"
        "\n"
        "=== RECIPIENT COMPANY ===\n"
        "Company name: {name}\n"
        "Industry: {industry}\n"
        "Location: {location}\n"
        "\n"
        "=== LIKELY PAIN POINTS ===\n"
        "{pain_points}\n"
        "\n"
        "=== RECOMMENDED ANGLE ===\n"
        "{angle}\n"
        "\n"
        "=== RESEARCH SUMMARY ===\n"
        "{research_summary}\n"
        "\n"
        "Tone: {tone}.\n"
        "\n"
        "Guardrails:\n"
        "{guardrails}\n"
        "\n"
        "Return ONLY a JSON object with exactly these keys:\n"
        '{{\n'
        '  "subject": "string, under 60 characters",\n'
        '  "body": "string, under 120 words, greeting starts with \'Hi there,\'"\n'
        '}}'
    ),
    output_model=schemas.EmailDraftResult,
)

_LINKEDIN = PromptTemplate(
    key="outreach_linkedin",
    version="1.1.0",
    description="Draft a LinkedIn connection note plus a follow-up message.",
    system=(
        "TASK: outreach_linkedin\n"
        "You are an experienced B2B social seller writing LinkedIn connection "
        "requests and follow-up messages. You sound human and specific, never "
        "promotional. Respond with a single JSON object and nothing else."
    ),
    user=(
        "Write LinkedIn outreach to the company below.\n"
        "\n"
        "=== SENDER ===\n"
        "Name: {sender_name}\n"
        "Company: {sender_company}\n"
        "Product: {product_context}\n"
        "\n"
        "=== VALUE PROPOSITIONS ===\n"
        "{value_props}\n"
        "\n"
        "=== RECIPIENT COMPANY ===\n"
        "Company name: {name}\n"
        "Industry: {industry}\n"
        "Location: {location}\n"
        "\n"
        "=== LIKELY PAIN POINTS ===\n"
        "{pain_points}\n"
        "\n"
        "=== RECOMMENDED ANGLE ===\n"
        "{angle}\n"
        "\n"
        "Tone: {tone}.\n"
        "\n"
        "Guardrails:\n"
        "{guardrails}\n"
        "\n"
        "Return ONLY a JSON object with exactly these keys:\n"
        '{{\n'
        '  "connection_note": "string, under 280 characters, no links",\n'
        '  "follow_up_message": "string, under 90 words, sent after connecting"\n'
        '}}'
    ),
    output_model=schemas.LinkedInDraftResult,
)

PROMPT_LIBRARY: dict[str, PromptTemplate] = {
    t.key: t for t in (_RESEARCH, _QUALIFICATION, _EMAIL, _LINKEDIN)
}


def prompt_library_summary() -> list[dict]:
    """Public description of every prompt (served by GET /api/prompts)."""
    return [
        {
            "key": t.key,
            "version": t.version,
            "description": t.description,
            "variables": list(t.variables),
            "output_model": t.output_model.__name__,
        }
        for t in PROMPT_LIBRARY.values()
    ]
