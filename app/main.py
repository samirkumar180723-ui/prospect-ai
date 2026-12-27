"""FastAPI application: API routers + the single-page frontend.

Run locally:
    uvicorn app.main:app --reload        # API + UI at http://localhost:8000
Interactive API docs:
    http://localhost:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.ai.provider import LLMError
from app.auth import require_token
from app.config import get_settings
from app.database import engine, init_db
from app.errors import NotFoundError, WorkflowError
from app.routers import (
    analytics,
    companies,
    followups,
    import_export,
    outreach,
    prompts,
)
from app.schemas import HealthOut

DESCRIPTION = """
AI-powered B2B sales prospecting & outreach automation:

1. **Company database** - firms you want to sell to (public information only)
2. **Research & enrichment** - AI builds a structured brief per company
3. **AI qualification** - lead fit scored against a versioned ICP
4. **Personalised outreach** - email + LinkedIn drafts, **always human-reviewed**
5. **Follow-ups** - reminders with due dates, surfaced by API, CLI or n8n
6. **Analytics** - funnel, conversion and follow-up health

Set `LLM_PROVIDER=openai` (+ key/base URL) for a real model, or keep `mock`
for offline demos and tests.
"""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="ProspectAI API",
    description=DESCRIPTION,
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(WorkflowError)
async def workflow_error_handler(request, exc: WorkflowError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(NotFoundError)
async def not_found_error_handler(request, exc: NotFoundError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(LLMError)
async def llm_error_handler(request, exc: LLMError):
    return JSONResponse(status_code=502, content={"detail": f"AI provider error: {exc}"})


@app.get("/api/health", response_model=HealthOut, tags=["system"])
def health():
    settings = get_settings()
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
        database = "ok"
    return HealthOut(
        status="ok",
        app=settings.app_name,
        version=__version__,
        llm_provider=settings.llm_provider,
        database=database,
    )


api_dependencies = [Depends(require_token)] if get_settings().api_token else []

for router in (companies.router, outreach.router, followups.router,
               analytics.router, prompts.router, import_export.router):
    app.include_router(router, dependencies=api_dependencies)

# The SPA lives in app/static and uses hash routing, so no history fallback
# is needed. Mounted last so /api/* always wins.
app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "static", html=True),
    name="static",
)
