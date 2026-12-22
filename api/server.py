"""Local CSP Saathi API. These status routes never start a workflow."""
import os
import re
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.security import APIKeyHeader

from pydantic import BaseModel, ConfigDict, Field

from agents.evaluator import evaluate
from inference.assistant import ask
from inference.brief import brief
from tools import business_tools as tools


from fastapi import FastAPI, HTTPException, Query
import psycopg

from database.connection import get_connection

app = FastAPI(
    title="CSP Saathi API",
    description="Local simulation service for synthetic business data.",
    version="0.2.0",
)


@app.get("/health", tags=["Status"])
def health():
    """Check whether the API process can answer requests."""
    return {"status": "ok", "service": "CSP Saathi", "mode": "simulation"}


@app.get("/ready", tags=["Status"], responses={503: {"description": "Database unavailable"}})
def ready():
    """Check PostgreSQL connectivity only. No customer or financial records are read."""
    try:
        with get_connection() as db:
            row = db.execute("SELECT 1").fetchone()
    except (psycopg.Error, ValueError):
        # Never return driver errors, connection strings or credentials.
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    if row != (1,):
        raise HTTPException(status_code=503, detail="Database check failed")
    return {"status": "ready", "database": "connected"}


key_header = APIKeyHeader(name="X-API-Key", scheme_name="CSPKey", auto_error=False)


def require_key(request: Request, key: str | None = Depends(key_header)):
    """Fail closed when the local demo secret is missing or malformed."""
    expected = os.getenv("CSP_API_KEY", "")
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise HTTPException(status_code=503, detail="API key not configured")
    if (len(request.headers.getlist("X-API-Key")) != 1 or not key
            or not secrets.compare_digest(key.encode(), expected.encode())):
        raise HTTPException(status_code=401, detail="Invalid or missing API key",
                            headers={"WWW-Authenticate": "APIKey"})


business = APIRouter(dependencies=[Depends(require_key)])


@app.middleware("http")
async def prevent_caching(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=240, description="Synthetic business question only")
    lang: Literal["en", "hi"] = "en"
    local: bool = Field(default=False, strict=True, description="Use local Ollama for intent classification")


def read(loader):
    """Hide database and validation details from HTTP responses."""
    try:
        return loader()
    except (psycopg.Error, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
        raise HTTPException(status_code=503, detail="Business data unavailable") from None


@business.get("/income", tags=["Business"])
def income():
    return read(tools.get_income_summary)


@business.get("/customers", tags=["Business"])
def customers():
    """Return counts only."""
    return read(tools.get_customer_summary)


@business.get("/requests", tags=["Business"])
def requests_summary():
    return read(tools.get_request_summary)


@business.get("/goals", tags=["Business"])
def goals():
    return read(tools.get_business_goals)


def preview():
    # Reuse the aggregate tools directly. No review, executor or history write.
    state = {
        "income_summary": tools.get_income_summary(),
        "customer_summary": tools.get_customer_summary(),
        "request_summary": tools.get_request_summary(),
        "business_goals": tools.get_business_goals(),
    }
    return {"status": "COMPLETED", **evaluate(state)}


@business.get("/dashboard", tags=["Business"])
def dashboard():
    """Preview current synthetic metrics and the largest relative gap."""
    report = read(preview)
    return {"source": "synthetic_preview", "focus": read(lambda: brief(report))["focus"],
            **report["evaluation_results"]}


@business.post("/assistant", tags=["Business"])
def assistant(body: Question):
    """Answer an aggregate question. This endpoint cannot approve or execute actions."""
    return read(lambda: ask(preview(), body.question, lang=body.lang, local=body.local))


def history(scenario, limit):
    with get_connection() as db:
        db.execute("SET TRANSACTION READ ONLY")
        if db.execute("SELECT to_regclass('csp_progress')").fetchone()[0] is None:
            return []
        rows = db.execute("""
            SELECT observation, recorded_at, metrics FROM csp_progress
            WHERE scenario = %s ORDER BY observation DESC LIMIT %s
        """, (scenario, limit)).fetchall()
    names = ("monthly_income", "active_customers", "unresolved_requests")
    return [{"observation": n, "recorded_at": timestamp,
             "metrics": {name: {k: metrics[name][k] for k in ("current", "target", "unit")}
                         for name in names}} for n, timestamp, metrics in rows]


@business.get("/progress", tags=["Business"])
def progress(scenario: Literal["control", "experiment"] = "experiment",
             limit: int = Query(10, ge=1, le=100)):
    """Return saved observations for one scenario, newest first."""
    return {"scenario": scenario, "observations": read(lambda: history(scenario, limit))}


app.include_router(business)
