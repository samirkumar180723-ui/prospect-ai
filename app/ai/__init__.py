"""AI layer: prompt library, providers and prospecting intelligence."""
from app.ai.prompts import PROMPT_LIBRARY, PromptTemplate
from app.ai.provider import (
    BaseLLMProvider,
    LLMError,
    MockLLMProvider,
    OpenAICompatibleProvider,
    generate_structured,
    get_provider,
)

__all__ = [
    "PROMPT_LIBRARY",
    "PromptTemplate",
    "BaseLLMProvider",
    "MockLLMProvider",
    "OpenAICompatibleProvider",
    "LLMError",
    "generate_structured",
    "get_provider",
]
