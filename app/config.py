"""Central configuration, loaded from environment variables (see .env.example)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

#: Repository root (the parent of the ``app`` package).
REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ProspectAI"
    app_version: str = "1.0.0"

    # -- Database ---------------------------------------------------------
    # Relative sqlite paths are resolved against the repository root so the
    # app behaves the same regardless of the current working directory.
    db_url: str = f"sqlite:///{REPO_ROOT / 'data' / 'app.db'}"

    # -- LLM ---------------------------------------------------------------
    # ``mock`` is a deterministic offline provider used for tests and demos.
    # ``openai`` works with any OpenAI-compatible chat-completions API:
    # OpenAI GPT, Zhipu GLM, DeepSeek, Ollama, LM Studio, vLLM, ...
    llm_provider: str = "mock"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_timeout: float = 60.0

    # -- Security ----------------------------------------------------------
    # When set, every /api/* request must carry the header ``X-API-Token``.
    # Leave empty for local development (default).
    api_token: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


def resolve_db_url(url: str | None = None) -> str:
    """Make relative sqlite paths absolute (relative to the repo root)."""
    url = url or get_settings().db_url
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        # sqlite:///relative/path -> anchor at the repo root
        path = url[len("sqlite:///"):]
        return f"sqlite:///{(REPO_ROOT / path).resolve()}"
    return url
