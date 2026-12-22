# """CSP Saathi local interview demo. Only synthetic simulation is supported."""
# from functools import wraps
# from pathlib import Path
# from typing import Literal
# from uuid import UUID, uuid4

# from fastapi import APIRouter, Depends, HTTPException
# from fastapi.responses import FileResponse, RedirectResponse
# from psycopg.types.json import Jsonb
# from pydantic import BaseModel, ConfigDict, Field

# from api.server import app, require_key
# from agents import human_review, executor
# from agents.policy_agent import validate_plan
# from database.connection import get_connection


# # The Step 83 dashboard enables its backend workflow controls at this exact path.
# @app.get("/", include_in_schema=False)
# def home():
#     return RedirectResponse("/studio", status_code=307)


# @app.get("/studio", include_in_schema=False)
# def studio():
#     return FileResponse(Path(__file__).with_name("saathi.html"), headers={
#         "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
#         "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
#         "form-action 'none'; base-uri 'none'",
#         "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
#     })


# router = APIRouter(prefix="/runs", dependencies=[Depends(require_key)], tags=["Simulation"])


# def guarded(fn):
#     """Keep database details private and never automatically retry uncertain writes."""
#     @wraps(fn)
#     def call(*args, **kwargs):
#         try:
#             return fn(*args, **kwargs)
#         except HTTPException:
#             raise
#         except (SystemExit, ValueError):
#             raise HTTPException(409, "Blocked. Check approval, policy evidence and retry history.") from None
#         except Exception:
#             # A write may have committed before connectivity was lost.
#             raise HTTPException(503, "Outcome uncertain. Reload saved runs and check the audit before retrying.") from None
#     return call


# class Decision(BaseModel):
#     model_config = ConfigDict(extra="forbid")
#     choice: Literal["APPROVE", "REJECT"]
#     revision: str = Field(pattern=r"^[0-9]{1,10}$")


# def exists(db, name):
#     return db.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0] is not None


# def load(db, rid):
#     if exists(db, "plan_reviews"):
#         row = db.execute("""SELECT snapshot, decision, xmin::text, created_at, decided_at,
#                             decision_id, snapshot = (to_jsonb(p) -> 'reviewed_snapshot')
#                             FROM plan_reviews p WHERE run_id=%s""", (rid,)).fetchone()
#         if row:
#             return row
#     raise HTTPException(404, "Unknown run.")


# def verify(state, rid):
#     if (state.get("run_id") != str(rid) or state.get("simulation_mode") is not True
#             or state.get("approval_granted") is not False or state.get("status") != "WAITING_FOR_APPROVAL"):
#         raise HTTPException(409, "Invalid simulation snapshot.")
#     checked = validate_plan({**state, "status": "VALIDATING"})
#     if checked["status"] != "WAITING_FOR_APPROVAL" or checked["policy_context"] != state.get("policy_context"):
#         raise HTTPException(409, "Policy or plan changed. Create a fresh plan.")


# @router.post("")
# @guarded
# def start():
#     # The existing graph reads MCP summaries, plans and checks evidence.
#     rid = human_review.start_review()
#     return {"run_id": rid, "status": "WAITING_FOR_APPROVAL" if rid else "NO_ACTIONS"}


# @router.get("")
# @guarded
# def recent():
#     with get_connection() as db:
#         if not exists(db, "plan_reviews"):
#             return []
#         rows = db.execute("""SELECT run_id, created_at, decision FROM plan_reviews
#                              ORDER BY created_at DESC LIMIT 30""").fetchall()
#         return [dict(run_id=r, created_at=t, decision=d) for r, t, d in rows]


# @router.get("/{rid}")
# @guarded
# def detail(rid: UUID):
#     with get_connection() as db:
#         state, decision, revision, created, decided, decision_id, unchanged = load(db, rid)
#         audit, results = [], []
#         if exists(db, "execution_audit"):
#             audit = [dict(attempt=a, task=t, outcome=o, retry=r, reason=e, time=when)
#                      for a,t,o,r,e,when in db.execute("""SELECT attempt,task,outcome,retry_decision,
#                      reason,recorded_at FROM execution_audit WHERE run_id=%s
#                      ORDER BY attempt,recorded_at""", (rid,)).fetchall()]
#         if exists(db, "simulation_history"):
#             results = [row[0] for row in db.execute("""SELECT result FROM simulation_history
#                        WHERE run_id=%s ORDER BY idempotency_key""", (rid,)).fetchall()]
#         try:
#             verify(state, rid)
#             valid = decision is None or unchanged is True
#         except (HTTPException, ValueError, KeyError, TypeError):
#             valid = False
#         actions = state["proposed_actions"] if valid else []
#         evidence = [dict(id=c["chunk_id"], title=c["metadata"]["title"],
#                          source=c["metadata"]["source"], text=c["document"])
#                     for c in state["policy_context"]] if valid else []
#         status = {None:"PENDING", "APPROVE":"APPROVED", "REJECT":"REJECTED"}[decision]
#         if results:
#             status = "SIMULATED"
#         if audit and audit[-1]["retry"] == "REVIEW_REQUIRED":
#             status = "REVIEW_REQUIRED"
#         if not valid:
#             status = "BLOCKED"
#         return dict(run_id=rid, status=status, revision=revision, created=created, decided=decided,
#                     decision=decision, decision_id=decision_id, actions=actions, evidence=evidence,
#                     audit=audit, results=results)


# @router.post("/{rid}/decision")
# @guarded
# def decide(rid: UUID, body: Decision):
#     with get_connection() as db:
#         state, decision, revision, *_ = load(db, rid)
#         if decision is not None or body.revision != revision:
#             raise HTTPException(409, "Already decided or changed. Reload this run.")
#         verify(state, rid)
#         db.execute("ALTER TABLE plan_reviews ADD COLUMN IF NOT EXISTS reviewed_snapshot JSONB")
#         # Bind the decision to exactly the version displayed by the browser.
#         changed = db.execute("""UPDATE plan_reviews SET decision=%s, decision_id=%s,
#             decided_at=now(), reviewed_snapshot=snapshot
#             WHERE run_id=%s AND decision IS NULL AND xmin::text=%s AND snapshot=%s""",
#             (body.choice, uuid4(), rid, revision, Jsonb(state)))
#         if changed.rowcount != 1:
#             raise HTTPException(409, "Concurrent change. Reload this run.")
#     return {"decision": body.choice, "actions_executed": 0}


# @router.post("/{rid}/simulate")
# @guarded
# def simulate(rid: UUID):
#     with get_connection() as db:
#         state, decision, _, _, _, _, unchanged = load(db, rid)
#         if decision != "APPROVE" or unchanged is not True:
#             raise HTTPException(409, "An unchanged, approved plan is required.")
#         verify(state, rid)
#     # The executor also locks and rechecks approval inside its own transaction.
#     return {"results": executor.simulate(rid)}


# @router.get("/{rid}/impact")
# def run_impact(rid: UUID):
#     """Read an approved simulation and compare two synthetic scenarios."""
#     from evaluation.impact import checked_tasks, study

#     try:
#         with get_connection() as db:
#             db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
#             state, decision, _, _, _, _, unchanged = load(db, rid)
#             if decision != "APPROVE" or unchanged is not True:
#                 raise HTTPException(409, "Select an approved, unchanged simulation.")
#             if not all(exists(db, table) for table in ("simulation_history", "execution_audit")):
#                 raise HTTPException(409, "No verified simulation history yet.")
#             tasks = checked_tasks(db, rid)
#     except HTTPException:
#         raise
#     except (ValueError, KeyError, TypeError):
#         raise HTTPException(409, "Simulation evidence is incomplete or invalid.") from None
#     except Exception:
#         raise HTTPException(503, "Could not verify the saved run.") from None

#     try:
#         report = study(tasks, seed=71)
#         control = report["control"]["evaluation"]["metrics"]
#         assisted = report["assisted"]["evaluation"]
#         # Do not compare a saved plan against different goal settings or baseline data.
#         for goal in state["business_goals"]:
#             metric = control[goal["metric"]]
#             if (Decimal(metric["target"]) != Decimal(str(goal["target_value"]))
#                     or Decimal(metric["baseline"]) != Decimal(str(goal["baseline_value"]))):
#                 raise HTTPException(409, "Saved goals differ from the study data.")
#         return {
#             "run_id": rid, "seed": report["seed"], "tasks": report["tasks"],
#             "control": control, "assisted": assisted["metrics"],
#             "targets_met": assisted["targets_met"], "next_focus": report["next_focus"],
#             "difference_inr": report["difference_inr"],
#             "interpretation": report["interpretation"],
#         }
#     except HTTPException:
#         raise
#     except Exception:
#         raise HTTPException(503, "Check the synthetic evaluation files.") from None


# app.include_router(router)


# # Step 84.10 — read the saved evaluation without invoking any model.
# REPORT_PATH = Path(__file__).resolve().parents[1] / "evaluation" / "benchmark_results.json"


# @app.get("/benchmark", dependencies=[Depends(require_key)], tags=["Evaluation"])
# def benchmark_summary():
#     import json
#     from math import isfinite

#     try:
#         report = json.loads(REPORT_PATH.read_text(encoding="utf-8-sig"))
#         total = report["cases"]
#         if type(total) is not int or total < 1:
#             raise ValueError
#         summary = {"cases": total, "methods": []}
#         for key in ("scope", "cost", "privacy", "routing"):
#             if not isinstance(report[key], str):
#                 raise ValueError
#             summary[key] = report[key]

#         for name in ("rules", "ollama"):
#             if name not in report and name == "ollama":
#                 continue
#             score = report[name]
#             n, correct, errors = (score[k] for k in ("attempted", "correct", "errors"))
#             if (not all(type(v) is int for v in (n, correct, errors))
#                     or not 0 < n <= total or not 0 <= errors <= n
#                     or not 0 <= correct <= n - errors):
#                 raise ValueError
#             latency = score["median_success_ms"]
#             if n == errors:
#                 if latency is not None:
#                     raise ValueError
#             elif type(latency) not in (float, int) or not isfinite(latency) or latency < 0:
#                 raise ValueError
#             label = "Python rules"
#             if name == "ollama":
#                 if not isinstance(report["model"], str):
#                     raise ValueError
#                 label = "Ollama · " + report["model"]
#             summary["methods"].append(dict(
#                 label=label, attempted=n, correct=correct, errors=errors,
#                 accuracy=round(100 * correct / n, 2), median_ms=latency,
#                 complete=n == total and errors == 0,
#             ))
#         return summary
#     except FileNotFoundError:
#         raise HTTPException(404, "No saved report. Run python -m evaluation.benchmark --local --out evaluation/benchmark_results.json") from None
#     except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
#         raise HTTPException(503, "Cannot read the saved benchmark. Regenerate the report.") from None


# # Step 84.11 — compare completed-service commission across synthetic 30-day periods.
# from decimal import Decimal, ROUND_HALF_UP
# from api.server import read
# from database import analytics


# def income_trend(periods, goals):
#     by_period = {p["period"]: p["monthly_income"] for p in periods}
#     if len(periods) != 3 or set(by_period) != {"P1", "P2", "P3"}:
#         raise ValueError("Incomplete period history")
#     goal, = [g for g in goals if g["metric"] == "monthly_income"]
#     if goal["unit"] != "INR" or goal["comparison"] != ">=":
#         raise ValueError("Invalid income goal")

#     def money(value):
#         amount = Decimal(str(value))
#         if not amount.is_finite() or amount < 0:
#             raise ValueError("Invalid income")
#         return amount

#     def percent(delta, base):
#         if base == 0:
#             return None
#         return str((100 * delta / base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

#     history = []
#     previous = None
#     for period in ("P1", "P2", "P3"):
#         amount = money(by_period[period])
#         change = None if previous is None else amount - previous
#         history.append(dict(period=period, income=str(amount),
#                             change_inr=None if change is None else str(change),
#                             change_pct=None if previous is None else percent(change, previous)))
#         previous = amount

#     target = money(goal["target_value"])
#     remaining = max(target - previous, Decimal(0))
#     return dict(history=history, target=str(target), gap=str(remaining),
#                 growth_needed_pct=percent(remaining, previous),
#                 goal_start=goal["start_date"], goal_end=goal["end_date"])


# @app.get("/income-growth", dependencies=[Depends(require_key)], tags=["Business"])
# def income_growth():
#     return read(lambda: income_trend(analytics.get_monthly_performance(),
#                                      analytics.get_goal_analysis()))
"""CSP Saathi local interview demo. Only synthetic simulation is supported."""
from functools import wraps
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from api.server import app, require_key
from agents import human_review, executor
from agents.policy_agent import validate_plan
from database.connection import get_connection


# The Step 83 dashboard enables its backend workflow controls at this exact path.
@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/studio", status_code=307)


@app.get("/studio", include_in_schema=False)
def studio():
    return FileResponse(Path(__file__).with_name("saathi.html"), headers={
        "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
        "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
        "form-action 'none'; base-uri 'none'",
        "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
    })


router = APIRouter(prefix="/runs", dependencies=[Depends(require_key)], tags=["Simulation"])


def guarded(fn):
    """Keep database details private and never automatically retry uncertain writes."""
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except HTTPException:
            raise
        except (SystemExit, ValueError):
            raise HTTPException(409, "Blocked. Check approval, policy evidence and retry history.") from None
        except Exception:
            # A write may have committed before connectivity was lost.
            raise HTTPException(503, "Outcome uncertain. Reload saved runs and check the audit before retrying.") from None
    return call


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choice: Literal["APPROVE", "REJECT"]
    revision: str = Field(pattern=r"^[0-9]{1,10}$")


def exists(db, name):
    return db.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0] is not None


def load(db, rid):
    if exists(db, "plan_reviews"):
        row = db.execute("""SELECT snapshot, decision, xmin::text, created_at, decided_at,
                            decision_id, snapshot = (to_jsonb(p) -> 'reviewed_snapshot')
                            FROM plan_reviews p WHERE run_id=%s""", (rid,)).fetchone()
        if row:
            return row
    raise HTTPException(404, "Unknown run.")


def verify(state, rid):
    if (state.get("run_id") != str(rid) or state.get("simulation_mode") is not True
            or state.get("approval_granted") is not False or state.get("status") != "WAITING_FOR_APPROVAL"):
        raise HTTPException(409, "Invalid simulation snapshot.")
    checked = validate_plan({**state, "status": "VALIDATING"})
    if checked["status"] != "WAITING_FOR_APPROVAL" or checked["policy_context"] != state.get("policy_context"):
        raise HTTPException(409, "Policy or plan changed. Create a fresh plan.")


@router.post("")
@guarded
def start():
    # The existing graph reads MCP summaries, plans and checks evidence.
    rid = human_review.start_review()
    return {"run_id": rid, "status": "WAITING_FOR_APPROVAL" if rid else "NO_ACTIONS"}


@router.get("")
@guarded
def recent():
    with get_connection() as db:
        if not exists(db, "plan_reviews"):
            return []
        rows = db.execute("""SELECT run_id, created_at, decision FROM plan_reviews
                             ORDER BY created_at DESC LIMIT 30""").fetchall()
        return [dict(run_id=r, created_at=t, decision=d) for r, t, d in rows]


@router.get("/{rid}")
@guarded
def detail(rid: UUID):
    with get_connection() as db:
        state, decision, revision, created, decided, decision_id, unchanged = load(db, rid)
        audit, results = [], []
        if exists(db, "execution_audit"):
            audit = [dict(attempt=a, task=t, outcome=o, retry=r, reason=e, time=when)
                     for a,t,o,r,e,when in db.execute("""SELECT attempt,task,outcome,retry_decision,
                     reason,recorded_at FROM execution_audit WHERE run_id=%s
                     ORDER BY attempt,recorded_at""", (rid,)).fetchall()]
        if exists(db, "simulation_history"):
            results = [row[0] for row in db.execute("""SELECT result FROM simulation_history
                       WHERE run_id=%s ORDER BY idempotency_key""", (rid,)).fetchall()]
        try:
            verify(state, rid)
            valid = decision is None or unchanged is True
        except (HTTPException, ValueError, KeyError, TypeError):
            valid = False
        actions = state["proposed_actions"] if valid else []
        evidence = [dict(id=c["chunk_id"], title=c["metadata"]["title"],
                         source=c["metadata"]["source"], text=c["document"])
                    for c in state["policy_context"]] if valid else []
        status = {None:"PENDING", "APPROVE":"APPROVED", "REJECT":"REJECTED"}[decision]
        if results:
            status = "SIMULATED"
        if audit and audit[-1]["retry"] == "REVIEW_REQUIRED":
            status = "REVIEW_REQUIRED"
        if not valid:
            status = "BLOCKED"
        # Read only the snapshot saved with each approved action.
        # Opening a historical run must never generate a new worklist.
        worklist = None
        customer_worklist = None
        service_income_review = None
        if status == "SIMULATED" and decision == "APPROVE" and decision_id:
            backlog = next((a for a in actions if a["task"] == "REVIEW_BACKLOG"), None)
            if backlog and exists(db, "backlog_worklists"):
                saved = db.execute("""
                    SELECT w.items
                    FROM backlog_worklists w
                    JOIN simulation_history h USING (run_id, idempotency_key)
                    WHERE w.run_id = %s AND w.idempotency_key = %s
                      AND h.decision_id = %s
                      AND h.result->>'task' = 'REVIEW_BACKLOG'
                      AND h.result->>'status' = 'SIMULATED'
                """, (rid, backlog["idempotency_key"], decision_id)).fetchone()
                if saved:
                    worklist = [{"priority": item["priority"], "request_id": item["request_id"],
                                 "due_date": item["due_date"]} for item in saved[0]]
            review = next((a for a in actions if a["task"] == "REVIEW_REACTIVATION"), None)
            if review and exists(db, "reactivation_worklists"):
                snapshot = db.execute("""
                    SELECT w.items
                    FROM reactivation_worklists w
                    JOIN simulation_history h USING (run_id, idempotency_key)
                    WHERE w.run_id = %s AND w.idempotency_key = %s
                      AND h.decision_id = %s
                      AND h.result->>'task' = 'REVIEW_REACTIVATION'
                      AND h.result->>'status' = 'SIMULATED'
                """, (rid, review["idempotency_key"], decision_id)).fetchone()
                if snapshot:
                    fields = ("priority", "customer_id", "last_service_date",
                              "inactive_days", "review_status")
                    customer_worklist = [{k: row[k] for k in fields} for row in snapshot[0]]
            income = next((a for a in actions if a["task"] == "REVIEW_SERVICE_INCOME"), None)
            if income and exists(db, "service_income_reviews"):
                saved_income = db.execute("""
                    SELECT r.report
                    FROM service_income_reviews r
                    JOIN simulation_history h USING (run_id, idempotency_key)
                    WHERE r.run_id = %s AND r.idempotency_key = %s
                      AND h.decision_id = %s
                      AND h.result->>'task' = 'REVIEW_SERVICE_INCOME'
                      AND h.result->>'status' = 'SIMULATED'
                """, (rid, income["idempotency_key"], decision_id)).fetchone()
                if saved_income:
                    report = saved_income[0]
                    fields = ("priority", "service_id", "service_name", "P2", "P3",
                              "P2_completed", "P3_completed", "decline")
                    service_income_review = {
                        "P2": report["P2"], "P3": report["P3"],
                        "net_change": report["net_change"],
                        "items": [{k: row[k] for k in fields} for row in report["items"]],
                    }
        return dict(run_id=rid, status=status, revision=revision, created=created, decided=decided,
                    service_income_review=service_income_review,
                    worklist=worklist, customer_worklist=customer_worklist,
                    decision=decision, decision_id=decision_id, actions=actions, evidence=evidence,
                    audit=audit, results=results)


@router.post("/{rid}/decision")
@guarded
def decide(rid: UUID, body: Decision):
    with get_connection() as db:
        state, decision, revision, *_ = load(db, rid)
        if decision is not None or body.revision != revision:
            raise HTTPException(409, "Already decided or changed. Reload this run.")
        verify(state, rid)
        db.execute("ALTER TABLE plan_reviews ADD COLUMN IF NOT EXISTS reviewed_snapshot JSONB")
        # Bind the decision to exactly the version displayed by the browser.
        changed = db.execute("""UPDATE plan_reviews SET decision=%s, decision_id=%s,
            decided_at=now(), reviewed_snapshot=snapshot
            WHERE run_id=%s AND decision IS NULL AND xmin::text=%s AND snapshot=%s""",
            (body.choice, uuid4(), rid, revision, Jsonb(state)))
        if changed.rowcount != 1:
            raise HTTPException(409, "Concurrent change. Reload this run.")
    return {"decision": body.choice, "actions_executed": 0}


@router.post("/{rid}/simulate")
@guarded
def simulate(rid: UUID):
    with get_connection() as db:
        state, decision, _, _, _, _, unchanged = load(db, rid)
        if decision != "APPROVE" or unchanged is not True:
            raise HTTPException(409, "An unchanged, approved plan is required.")
        verify(state, rid)
    # The executor also locks and rechecks approval inside its own transaction.
    return {"results": executor.simulate(rid)}


@router.get("/{rid}/impact")
def run_impact(rid: UUID):
    """Read an approved simulation and compare two synthetic scenarios."""
    from evaluation.impact import checked_tasks, study

    try:
        with get_connection() as db:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            state, decision, _, _, _, _, unchanged = load(db, rid)
            if decision != "APPROVE" or unchanged is not True:
                raise HTTPException(409, "Select an approved, unchanged simulation.")
            if not all(exists(db, table) for table in ("simulation_history", "execution_audit")):
                raise HTTPException(409, "No verified simulation history yet.")
            tasks = checked_tasks(db, rid)
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError):
        raise HTTPException(409, "Simulation evidence is incomplete or invalid.") from None
    except Exception:
        raise HTTPException(503, "Could not verify the saved run.") from None

    try:
        report = study(tasks, seed=71)
        control = report["control"]["evaluation"]["metrics"]
        assisted = report["assisted"]["evaluation"]
        # Do not compare a saved plan against different goal settings or baseline data.
        for goal in state["business_goals"]:
            metric = control[goal["metric"]]
            if (Decimal(metric["target"]) != Decimal(str(goal["target_value"]))
                    or Decimal(metric["baseline"]) != Decimal(str(goal["baseline_value"]))):
                raise HTTPException(409, "Saved goals differ from the study data.")
        return {
            "run_id": rid, "seed": report["seed"], "tasks": report["tasks"],
            "control": control, "assisted": assisted["metrics"],
            "targets_met": assisted["targets_met"], "next_focus": report["next_focus"],
            "difference_inr": report["difference_inr"],
            "interpretation": report["interpretation"],
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Check the synthetic evaluation files.") from None


app.include_router(router)


# Step 84.10 — read the saved evaluation without invoking any model.
REPORT_PATH = Path(__file__).resolve().parents[1] / "evaluation" / "benchmark_results.json"


@app.get("/benchmark", dependencies=[Depends(require_key)], tags=["Evaluation"])
def benchmark_summary():
    import json
    from math import isfinite

    try:
        report = json.loads(REPORT_PATH.read_text(encoding="utf-8-sig"))
        total = report["cases"]
        if type(total) is not int or total < 1:
            raise ValueError
        summary = {"cases": total, "methods": []}
        for key in ("scope", "cost", "privacy", "routing"):
            if not isinstance(report[key], str):
                raise ValueError
            summary[key] = report[key]

        for name in ("rules", "ollama"):
            if name not in report and name == "ollama":
                continue
            score = report[name]
            n, correct, errors = (score[k] for k in ("attempted", "correct", "errors"))
            if (not all(type(v) is int for v in (n, correct, errors))
                    or not 0 < n <= total or not 0 <= errors <= n
                    or not 0 <= correct <= n - errors):
                raise ValueError
            latency = score["median_success_ms"]
            if n == errors:
                if latency is not None:
                    raise ValueError
            elif type(latency) not in (float, int) or not isfinite(latency) or latency < 0:
                raise ValueError
            label = "Python rules"
            if name == "ollama":
                if not isinstance(report["model"], str):
                    raise ValueError
                label = "Ollama · " + report["model"]
            summary["methods"].append(dict(
                label=label, attempted=n, correct=correct, errors=errors,
                accuracy=round(100 * correct / n, 2), median_ms=latency,
                complete=n == total and errors == 0,
            ))
        return summary
    except FileNotFoundError:
        raise HTTPException(404, "No saved report. Run python -m evaluation.benchmark --local --out evaluation/benchmark_results.json") from None
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        raise HTTPException(503, "Cannot read the saved benchmark. Regenerate the report.") from None


# Step 84.11 — compare completed-service commission across synthetic 30-day periods.
from decimal import Decimal, ROUND_HALF_UP
from api.server import read
from database import analytics


def income_trend(periods, goals):
    by_period = {p["period"]: p["monthly_income"] for p in periods}
    if len(periods) != 3 or set(by_period) != {"P1", "P2", "P3"}:
        raise ValueError("Incomplete period history")
    goal, = [g for g in goals if g["metric"] == "monthly_income"]
    if goal["unit"] != "INR" or goal["comparison"] != ">=":
        raise ValueError("Invalid income goal")

    def money(value):
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0:
            raise ValueError("Invalid income")
        return amount

    def percent(delta, base):
        if base == 0:
            return None
        return str((100 * delta / base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    history = []
    previous = None
    for period in ("P1", "P2", "P3"):
        amount = money(by_period[period])
        change = None if previous is None else amount - previous
        history.append(dict(period=period, income=str(amount),
                            change_inr=None if change is None else str(change),
                            change_pct=None if previous is None else percent(change, previous)))
        previous = amount

    target = money(goal["target_value"])
    remaining = max(target - previous, Decimal(0))
    return dict(history=history, target=str(target), gap=str(remaining),
                growth_needed_pct=percent(remaining, previous),
                goal_start=goal["start_date"], goal_end=goal["end_date"])


@app.get("/income-growth", dependencies=[Depends(require_key)], tags=["Business"])
def income_growth():
    return read(lambda: income_trend(analytics.get_monthly_performance(),
                                     analytics.get_goal_analysis()))
