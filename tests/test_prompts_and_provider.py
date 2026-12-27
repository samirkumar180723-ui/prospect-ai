"""Prompt library & provider unit tests."""
from __future__ import annotations

import pytest

from app.ai import provider as provider_module
from app.ai.prompts import PROMPT_LIBRARY, prompt_library_summary
from app.ai.provider import LLMError, MockLLMProvider, extract_json, generate_structured
from app.config import get_settings


def test_library_has_all_tasks():
    assert set(PROMPT_LIBRARY) == {
        "company_research",
        "lead_qualification",
        "outreach_email",
        "outreach_linkedin",
    }
    summary = prompt_library_summary()
    assert all(row["version"] for row in summary)
    assert all(row["variables"] for row in summary)


def test_render_rejects_missing_and_extra_variables():
    template = PROMPT_LIBRARY["company_research"]
    with pytest.raises(ValueError, match="missing"):
        template.render(name="Acme", website="acme.com")
    with pytest.raises(ValueError, match="unexpected"):
        template.render(
            name="Acme",
            website="acme.com",
            industry="SaaS",
            size="51-200",
            location="Austin",
            nonsense="x",
        )


def test_render_fills_every_placeholder():
    from app.ai.prompts import _PLACEHOLDER_RE

    template = PROMPT_LIBRARY["company_research"]
    rendered = template.render(
        name="Acme Corp",
        website="https://acme.example.com",
        industry="SaaS",
        size="51-200",
        location="Austin, United States",
    )
    assert "Acme Corp" in rendered
    assert "Austin, United States" in rendered
    # No unfilled {placeholder} left behind (the JSON example braces are
    # doubled in the template, so they render as literal braces).
    assert not _PLACEHOLDER_RE.search(rendered)


def test_mock_research_returns_valid_structured_output():
    provider = MockLLMProvider()
    result, label = generate_structured(
        PROMPT_LIBRARY["company_research"],
        provider,
        name="Brightline Analytics",
        website="https://brightline.example.com",
        industry="SaaS",
        size="51-200",
        location="Austin, United States",
    )
    assert "Brightline Analytics" in result.summary
    assert result.offerings
    assert result.sources
    assert label == "mock"


def test_mock_qualification_scores_icp_match_hot():
    result, _ = generate_structured(
        PROMPT_LIBRARY["lead_qualification"],
        MockLLMProvider(),
        icp_version="1.1",
        product_context="an AI prospecting platform",
        target_industries="SaaS, Fintech",
        target_size_bands="51-200, 201-500",
        geographies="United States",
        disqualifiers="B2C-only",
        name="Brightline Analytics",
        industry="SaaS",
        size="51-200",
        location="Austin, United States",
        research_summary="Brightline sells product analytics to SaaS teams.",
        pain_themes="- manual research",
    )
    assert result.fit_score >= 75
    assert result.fit_category == "hot"
    assert len(result.pain_points) >= 2
    assert result.disqualify_reason == ""


def test_mock_qualification_disqualifies_off_icp():
    result, _ = generate_structured(
        PROMPT_LIBRARY["lead_qualification"],
        MockLLMProvider(),
        icp_version="1.1",
        product_context="an AI prospecting platform",
        target_industries="SaaS, Fintech",
        target_size_bands="51-200, 201-500",
        geographies="United States",
        disqualifiers="B2C-only",
        name="TerraFarm",
        industry="Agriculture",
        size="11-50",
        location="Ames, United States",
        research_summary="TerraFarm sells soil sensors to farms.",
        pain_themes="- manual research",
    )
    assert result.fit_category == "cold"
    assert result.disqualify_reason


def test_mock_outreach_outputs():
    common = dict(
        sender_name="Aisha Chen",
        sender_company="ProspectAI",
        product_context="an AI prospecting platform",
        value_props="- cut research time",
        name="Brightline Analytics",
        industry="SaaS",
        location="Austin, United States",
        pain_points="- Long research time per account: reps spend hours per account",
        angle="the research bottleneck",
        guardrails="- never invent metrics",
        tone="consultative",
    )
    email, _ = generate_structured(
        PROMPT_LIBRARY["outreach_email"],
        MockLLMProvider(),
        **common,
        research_summary="Brightline sells product analytics to SaaS teams.",
    )
    assert email.subject and email.body.startswith("Hi there,")
    assert "Brightline" in email.body

    linkedin, _ = generate_structured(
        PROMPT_LIBRARY["outreach_linkedin"], MockLLMProvider(), **common
    )
    assert len(linkedin.connection_note) <= 300
    assert linkedin.follow_up_message


def test_extract_json_strips_markdown_fences():
    fenced = '```json\n{"subject": "Hi", "body": "Hello there"}\n```'
    assert extract_json(fenced)["subject"] == "Hi"
    with pytest.raises(LLMError):
        extract_json("no json here at all")


def test_unknown_provider_raises():
    settings = get_settings()
    original = settings.llm_provider
    settings.llm_provider = "gpt-9000"
    try:
        with pytest.raises(LLMError, match="Unknown LLM_PROVIDER"):
            provider_module.get_provider()
    finally:
        settings.llm_provider = original
