"""LLM providers: OpenAI-compatible HTTP client + deterministic offline mock.

Set ``LLM_PROVIDER=mock`` for tests and offline demos (no API key, no
network, clearly-labelled heuristic output), or ``LLM_PROVIDER=openai`` with
any OpenAI-compatible endpoint: OpenAI GPT, Zhipu GLM, DeepSeek, Ollama,
LM Studio, vLLM, ... (see .env.example).
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import ClassVar

import httpx
from pydantic import BaseModel, ValidationError

from app.ai import icp, mock_knowledge, prompts
from app.config import get_settings


class LLMError(Exception):
    """Raised when a provider fails or returns unparseable output."""


# ---------------------------------------------------------------------------
# Provider interface
# ---------------------------------------------------------------------------


class BaseLLMProvider(ABC):
    """A chat-completion provider: one system prompt in, one text out."""

    name: ClassVar[str] = "base"

    @property
    def model_label(self) -> str:
        """String recorded on generated rows (which model produced this)."""
        return self.name

    @abstractmethod
    def complete(self, system: str, user: str) -> str: ...


# ---------------------------------------------------------------------------
# OpenAI-compatible provider (works with GPT, GLM, DeepSeek, Ollama, ...)
# ---------------------------------------------------------------------------


class OpenAICompatibleProvider(BaseLLMProvider):
    name = "openai"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        temperature: float = 0.4,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.temperature = temperature

    @property
    def model_label(self) -> str:
        return self.model

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        url = f"{self.base_url}/chat/completions"
        last_error = ""
        for attempt in (1, 2):  # one retry on transient failures
            try:
                response = httpx.post(url, json=payload, headers=headers, timeout=self.timeout)
            except httpx.HTTPError as exc:
                last_error = f"connection error: {exc}"
                continue
            if response.status_code < 400:
                try:
                    return response.json()["choices"][0]["message"]["content"]
                except (KeyError, IndexError, ValueError) as exc:
                    raise LLMError(f"unexpected response shape: {exc}") from exc
            last_error = f"HTTP {response.status_code}: {response.text[:300]}"
            if response.status_code < 500 and response.status_code != 429:
                break  # client error — retrying will not help
        raise LLMError(f"LLM API call failed after {attempt} attempt(s): {last_error}")


# ---------------------------------------------------------------------------
# Deterministic mock provider (offline tests & demos)
# ---------------------------------------------------------------------------


def _labeled(text: str, label: str) -> str:
    """Extract 'Label: value' from a rendered prompt's INPUT section."""
    match = re.search(rf"^{re.escape(label)}:\s*(.*)$", text, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def _pretty(value: str | None, fallback: str = "") -> str:
    value = (value or "").strip()
    return value if value and value.lower() not in ("n/a", "none", "unknown") else fallback


class MockLLMProvider(BaseLLMProvider):
    """Offline, deterministic stand-in for a real LLM.

    Output is heuristic (keyword-driven industry profiles) — never presented
    as real research; every row it generates is labelled model='mock'.
    """

    name = "mock"

    def complete(self, system: str, user: str) -> str:
        task_match = re.search(r"TASK:\s*(\w+)", system)
        task = task_match.group(1) if task_match else ""
        builders = {
            "company_research": self._research,
            "lead_qualification": self._qualification,
            "outreach_email": self._email,
            "outreach_linkedin": self._linkedin,
        }
        builder = builders.get(task)
        if builder is None:
            raise LLMError(f"mock provider has no builder for task {task!r}")
        return json.dumps(builder(user))

    # -- research ----------------------------------------------------------

    def _research(self, user: str) -> dict:
        name = _pretty(_labeled(user, "Company name"), "The company")
        industry = _pretty(_labeled(user, "Industry"), "B2B services")
        size = _pretty(_labeled(user, "Size band"), "")
        location = _pretty(_labeled(user, "Location"), "")
        website = _pretty(_labeled(user, "Website"), "")
        profile = mock_knowledge.match_profile(industry)

        size_desc = f"a {size}-employee company" if size else "a mid-sized company"
        where = f" based in {location}" if location else ""
        summary = (
            f"{name} is {size_desc}{where}, operating in the {industry} sector. "
            f"Its offering centres on {profile.offerings[0]}, sold primarily to "
            f"{profile.target_customers}. "
            f"Public activity suggests a commercial team investing in growth."
        )
        signals = []
        for raw in profile.signals[:3]:
            signal_type = "hiring" if "hir" in raw.lower() or "posted" in raw.lower() else "expansion"
            signals.append({"type": signal_type, "detail": raw})
        base = website or f"https://www.{re.sub(r'[^a-z0-9]+', '', name.lower())}.com"
        sources = [base, f"{base.rstrip('/')}/about", f"{base.rstrip('/')}/careers"]
        return {
            "summary": summary,
            "offerings": profile.offerings,
            "target_customers": profile.target_customers,
            "business_model": f"{profile.offerings[0].capitalize()} sold to {profile.target_customers}.",
            "recent_signals": signals,
            "sources": sources,
        }

    # -- qualification ------------------------------------------------------

    def _qualification(self, user: str) -> dict:
        industry = _pretty(_labeled(user, "Industry"), "B2B services")
        size = _pretty(_labeled(user, "Size band"), "")
        location = _pretty(_labeled(user, "Location"), "")
        profile = mock_knowledge.match_profile(industry)

        score = 78 if profile.icp_match else 48
        if mock_knowledge.match_size_band(size):
            score += 8
        if any(geo.split()[0].lower() in location.lower() for geo in icp.GEOGRAPHIES if location):
            score += 4
        score = min(score, 92)

        if profile.icp_match:
            category = "hot" if score >= 75 else "warm"
            disqualify_reason = ""
        else:
            category = "cold"
            disqualify_reason = (
                f"{industry} falls outside the current ICP target industries for "
                f"{icp.SELLER['company']}; nurture until the ICP is widened."
            )
        pains = [
            {"title": p["title"], "detail": p["detail"]} for p in profile.pains[:3]
        ]
        rationale = (
            f"Industry {'matches' if profile.icp_match else 'does not match'} the ICP "
            f"target list; size band '{size or 'unknown'}' "
            f"{'is' if mock_knowledge.match_size_band(size) else 'is not'} in the "
            "mid-market range; signals are moderately strong."
        )
        return {
            "fit_score": score,
            "fit_category": category,
            "pain_points": pains,
            "buying_signals": profile.signals[:3],
            "recommended_angle": profile.angle,
            "disqualify_reason": disqualify_reason,
            "rationale": rationale,
        }

    # -- outreach -----------------------------------------------------------

    def _sender(self, user: str) -> tuple[str, str]:
        return (
            _pretty(_labeled(user, "Name"), icp.SELLER["name"]),
            _pretty(_labeled(user, "Company"), icp.SELLER["company"]),
        )

    def _pains(self, user: str) -> list[dict]:
        section = re.search(
            r"=== LIKELY PAIN POINTS ===\n(.*?)(?:\n===|\nTone:)", user, flags=re.DOTALL
        )
        if not section:
            return []
        pains = []
        for line in section.group(1).strip().splitlines():
            line = line.strip().lstrip("-").strip()
            if not line:
                continue
            title, _, detail = line.partition(":")
            pains.append({"title": title.strip(), "detail": detail.strip()})
        return pains or [{"title": "manual prospect research", "detail": ""}]

    def _email(self, user: str) -> dict:
        name = _pretty(_labeled(user, "Company name"), "your company")
        industry = _pretty(_labeled(user, "Industry"), "B2B")
        sender_name, sender_company = self._sender(user)
        pains = self._pains(user)
        pain = pains[0]
        pain_topic = pain["title"].rstrip(".").lower()
        value_prop = icp.VALUE_PROPS[0]

        subject = f"{name}: {pain_topic}?"
        body = (
            f"Hi there,\n\n"
            f"I came across {name} while researching {industry} companies, and one "
            f"thing stood out: {pain_topic} tends to slow teams at exactly your stage."
            + (f" {pain['detail']}" if pain.get("detail") else "")
            + f"\n\nWe built {sender_company} for that — it {value_prop}, with every "
            "message still reviewed by a human before it goes out.\n\n"
            f"Would it be worth a 15-minute look next week?\n\n"
            f"Best,\n{sender_name}\n{sender_company}"
        )
        return {"subject": subject, "body": body}

    def _linkedin(self, user: str) -> dict:
        name = _pretty(_labeled(user, "Company name"), "your team")
        industry = _pretty(_labeled(user, "Industry"), "B2B")
        sender_name, sender_company = self._sender(user)
        pains = self._pains(user)
        pain_topic = pains[0]["title"].rstrip(".").lower()
        value_prop = icp.VALUE_PROPS[0]

        connection_note = (
            f"Hi — I've been researching how {industry} teams handle {pain_topic}. "
            f"We built {sender_company} to help with exactly that ({value_prop}). "
            "Would love to connect and trade notes."
        )
        follow_up = (
            f"Thanks for connecting! Quick context: we help {industry} teams with "
            f"{pain_topic}. Happy to share a couple of observations from our research "
            "— no pitch attached. If it's relevant, a 15-minute call next week works "
            "for me too."
        )
        return {
            "connection_note": connection_note[:280],
            "follow_up_message": follow_up,
        }


# ---------------------------------------------------------------------------
# Factory + structured generation
# ---------------------------------------------------------------------------


def get_provider() -> BaseLLMProvider:
    settings = get_settings()
    if settings.llm_provider == "mock":
        return MockLLMProvider()
    if settings.llm_provider == "openai":
        if not settings.llm_api_key and "api.openai.com" in settings.llm_base_url:
            raise LLMError(
                "LLM_PROVIDER=openai but LLM_API_KEY is empty "
                "(set it in .env, or use LLM_PROVIDER=mock for offline demos)"
            )
        return OpenAICompatibleProvider(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout=settings.llm_timeout,
        )
    raise LLMError(
        f"Unknown LLM_PROVIDER {settings.llm_provider!r} (expected 'mock' or 'openai')"
    )


def extract_json(raw: str) -> dict:
    """Parse the provider's answer as a JSON object, tolerating code fences."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise LLMError(f"no JSON object found in response: {raw[:200]!r}") from None
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError(f"invalid JSON in response: {exc}: {raw[:200]!r}") from exc


def generate_structured(
    template: prompts.PromptTemplate,
    provider: BaseLLMProvider | None = None,
    **fields,
) -> tuple[BaseModel, str]:
    """Render a prompt, call the provider and validate the structured output.

    Returns ``(validated_result, model_label)`` so callers can record which
    model produced the row.
    """
    provider = provider or get_provider()
    user_prompt = template.render(**fields)
    raw = provider.complete(template.system, user_prompt)
    data = extract_json(raw)
    try:
        return template.output_model.model_validate(data), provider.model_label
    except ValidationError as exc:
        raise LLMError(
            f"prompt {template.key} v{template.version} returned invalid data: {exc}"
        ) from exc
