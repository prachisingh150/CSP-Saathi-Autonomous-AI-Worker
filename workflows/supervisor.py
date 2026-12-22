"""CSP Saathi | Local simulation supervisor. Run from a synchronous CLI."""
import argparse  # Terminal se optional run ID lenge.
import asyncio  # Async MCP diagnosis ko sync node se chalata hai.
import json  # Final report readable JSON mein dikhata hai.
from typing import TypedDict  # Graph ke shared fields define karta hai.
from uuid import UUID  # Run ID ka format validate karta hai.

from langgraph.graph import START, END, StateGraph  # Graph ke building blocks.
from agents import human_review, executor, escalation  # Existing checks reuse karenge.
from agents.diagnosis import diagnose  # MCP se current numbers laata hai.
from agents.evaluator import evaluate  # Current values aur targets compare karta hai.
from agents.state import create_initial_state  # Diagnosis ke liye fresh state banata hai.
from database.connection import get_connection  # PostgreSQL connection deta hai.


class Report(TypedDict, total=False):  # Har stage sirf apne fields update karegi.
    run_id: str | None  # Resume karne ke liye saved ID.
    status: str  # Isi value se graph next node choose karega.
    execution_results: list[dict]  # Sirf simulated actions.
    evaluation_results: dict  # Goal progress ki summary.
    message: str  # Block ya escalation ka reason.


def review_plan(state):  # Naya plan banata hai ya saved plan kholta hai.
    try:  # Existing review code SystemExit se rok sakta hai.
        saved = state.get("run_id")  # Resume ID optional hai.
        rid = UUID(saved) if saved else human_review.start_review()  # Naye run par business graph chalega.
        if rid is None:  # Koi action propose nahi hua.
            return {"status": "EVALUATING", "execution_results": []}  # Seedha metrics dekho.
        human_review.review(rid)  # Human input lo ya existing decision preserve karo.
    except (SystemExit, ValueError) as exc:  # Invalid ID ya blocked plan.
        return {"status": "BLOCKED", "message": str(exc)}  # Execution yahin rukegi.

    with get_connection() as db:  # Review save hone ke baad DB se padho.
        row = db.execute(
            "SELECT decision FROM plan_reviews WHERE run_id = %s",  # Sirf isi run ka decision.
            (rid,),  # Parameter ko SQL se alag pass karo.
        ).fetchone()  # Ek row ya None milega.
    routes = {None: "WAITING_FOR_APPROVAL", "REJECT": "REJECTED", "APPROVE": "EXECUTING"}
    status = routes.get(row[0], "BLOCKED") if row else "BLOCKED"  # Missing row ko allow mat karo.
    return {"run_id": str(rid), "status": status}  # ID ko JSON-friendly string banao.


def simulate_plan(state):  # Sirf recorded approval par yahan aayenge.
    try:  # Executor approval aur policy dobara verify karega.
        results = executor.simulate(UUID(state["run_id"]))  # Existing retry aur audit logic reuse karo.
    except TimeoutError:  # Result uncertain hai, automatic retry mat karo.
        return {"status": "UNCERTAIN", "message": "Check history before retrying."}
    except ValueError as exc:  # Retry limit aur policy failure alag rakho.
        status = "REVIEW_REQUIRED" if str(exc).startswith("REVIEW_REQUIRED:") else "BLOCKED"
        return {"status": status, "message": str(exc)}  # Failure ka reason dikhao.
    return {"status": "EVALUATING", "execution_results": results}  # Success par metrics padho.


def check_escalation(state):  # Retry limit par human follow-up check karo.
    rid = UUID(state["run_id"])  # Database UUID se match karenge.
    with get_connection() as db:  # Pending queue read karo.
        if any(row[0] == rid for row in escalation.pending_reviews(db)):  # Isi run ko dhundo.
            return {"message": f"python -m agents.escalation {rid}"}  # Human ke liye command.
    return {"status": "BLOCKED", "message": "No pending escalation. Original run stays blocked."}


def measure(state):  # Latest metrics alag se fetch karo.
    fresh = create_initial_state("Measure business goal progress.")  # Purana snapshot preserve karo.
    try:  # Evaluation fail ho toh simulation dobara mat chalao.
        fresh.update(asyncio.run(diagnose(fresh)))  # MCP response se numbers bharo.
        metrics = evaluate(fresh)  # Goal gaps calculate karo.
    except Exception as exc:  # Reporting failure ko execution se alag dikhao.
        return {"status": "EVALUATION_FAILED", "message": str(exc)}
    return {**metrics, "status": "COMPLETED"}  # Workflow complete hua, impact abhi unmeasured hai.


def route(state):  # Status ke hisaab se next node choose karo.
    return {"EXECUTING": "simulate", "EVALUATING": "measure",
            "REVIEW_REQUIRED": "escalate"}.get(state["status"], END)  # Baaki states par stop.


builder = StateGraph(Report)  # Shared report graph mein register karo.
builder.add_node("review", review_plan)  # Human decision ka node.
builder.add_node("simulate", simulate_plan)  # Controlled simulation ka node.
builder.add_node("escalate", check_escalation)  # Retry limit ka node.
builder.add_node("measure", measure)  # Evaluation ka node.
builder.add_edge(START, "review")  # Har invocation review se shuru hoti hai.
builder.add_conditional_edges("review", route, ["simulate", "measure", END])  # Approval gate.
builder.add_conditional_edges("simulate", route, ["measure", "escalate", END])  # Result gate.
builder.add_edge("escalate", END)  # Escalation ke baad automatic execution nahi hogi.
builder.add_edge("measure", END)  # Report ready hone par stop.
supervisor = builder.compile()  # Graph ko runnable banao.


if __name__ == "__main__":  # Import karne par prompt nahi aayega.
    parser = argparse.ArgumentParser()  # CLI arguments read karne ka parser.
    parser.add_argument("run_id", nargs="?", type=UUID)  # ID optional hai, format check hoga.
    rid = parser.parse_args().run_id  # Terminal se ID nikalo.
    report = supervisor.invoke({"run_id": str(rid) if rid else None})  # Graph ek baar chalao.
    print(json.dumps(report, indent=2))  # Final report display karo.
    if report["status"] == "WAITING_FOR_APPROVAL":  # Pause ke baad resume command dikhao.
        print("Resume with python -m workflows.supervisor", report["run_id"])
    if report["status"] in {"BLOCKED", "UNCERTAIN", "REVIEW_REQUIRED", "EVALUATION_FAILED"}:
        raise SystemExit(1)  # Terminal ko batao ki follow-up chahiye.
