"""Prompt-library endpoints: every prompt the AI layer sends is inspectable."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.ai.prompts import PROMPT_LIBRARY, prompt_library_summary

router = APIRouter(prefix="/api/prompts", tags=["prompts"])


@router.get("")
def list_prompts():
    return prompt_library_summary()


@router.get("/{key}")
def get_prompt(key: str):
    template = PROMPT_LIBRARY.get(key)
    if template is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown prompt {key!r}. Available: {sorted(PROMPT_LIBRARY)}",
        )
    return {
        "key": template.key,
        "version": template.version,
        "description": template.description,
        "variables": list(template.variables),
        "output_model": template.output_model.__name__,
        "system": template.system,
        "user": template.user,
    }
