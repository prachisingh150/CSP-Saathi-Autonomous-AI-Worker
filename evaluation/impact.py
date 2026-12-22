"""30-day synthetic what-if study. Does not execute a plan or modify business records."""
import argparse  # Optional saved run ID aur seed padho.
import csv  # Synthetic CSV files read karo.
import json  # Report print karo.
from decimal import Decimal  # INR ki precision maintain karo.
from pathlib import Path  # Project folder se input path banao.
from random import Random  # Repeatable simulated events banao.
from uuid import UUID  # Run ID ka format check karo.

from agents.evaluator import evaluate  # Existing target checks reuse karo.
from inference.brief import brief  # Rule-based priority nikalo.
from memory.progress import compare  # Same targets par trend compare karo.

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"  # Input folder.
TASKS = {"REVIEW_BACKLOG", "REVIEW_REACTIVATION", "REVIEW_SERVICE_INCOME"}  # What-if switches.


def read(name):  # CSV ki rows dictionaries banengi.
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))  # File close hone se pehle rows load karo.


def checked_tasks(db, rid):  # Existing approved simulation ka read-only evidence check.
    from agents.executor import validated_actions  # Executor ke policy checks reuse karo.
    row = db.execute("""
        SELECT snapshot, decision, decision_id, decided_at,
               snapshot = (to_jsonb(r) -> 'reviewed_snapshot')
        FROM plan_reviews r WHERE run_id = %s
    """, (rid,)).fetchone()  # Sirf requested run ka review lo.
    decision, actions = validated_actions(row, rid)  # Missing approval ya changed plan par stop.
    rows = db.execute("""
        SELECT h.idempotency_key, h.result, a.action_id, a.task
        FROM simulation_history h LEFT JOIN execution_audit a
          ON a.run_id=h.run_id AND a.decision_id=h.decision_id
         AND a.action_id=h.idempotency_key AND a.decision='APPROVE'
         AND a.outcome='SIMULATED'
        WHERE h.run_id=%s AND h.decision_id=%s
    """, (rid, decision)).fetchall()  # Original simulated entries count karo, REUSED ignore karo.
    expected = {a["action_id"]: a for a in actions}  # Approved IDs lookup ke liye.
    if not actions or len(expected) != len(actions) or len(rows) != len(actions):
        raise ValueError("Incomplete or duplicate simulation evidence.")
    seen = set()  # Har action ko ek baar allow karo.
    for key, result, audit_id, task in rows:
        action = expected.get(key)  # History ko approved plan se match karo.
        if not action or key in seen or audit_id != key or task != action["task"] or task not in TASKS:
            raise ValueError("Missing, duplicate or mismatched audit event.")
        if result != {k: action[k] for k in ("task", "gap", "unit")} | {"status": "SIMULATED"}:
            raise ValueError("Unexpected history result.")
        seen.add(key)  # Verified ID yaad rakho.
    return {a["task"] for a in actions}  # Sirf verified task names scenario mein jaayenge.


def inputs():  # Dono scenarios same synthetic data se start honge.
    history = read("service_history")
    month = [r for r in history if r["period"] == "P3"]  # November ko December ke 30 days par replay karo.
    completed = [r for r in month if r["status"] == "COMPLETED"]  # Failed income zero hai.
    active = {r["customer_id"] for r in completed}  # Unique active customers.
    older = {r["customer_id"] for r in history if r["period"] in ("P1", "P2") and r["status"] == "COMPLETED"}
    consent = {r["customer_id"] for r in read("customers") if r["followup_consent"] == "GRANTED"}
    eligible = sorted((older - active) & consent)  # Pehle active, ab inactive, consent granted.
    fees = {r["service_id"]: Decimal(r["commission"]) for r in read("services")}  # Service fee lookup.
    requests = read("service_requests")
    pending = sorted((r["due_date"], r["request_id"]) for r in requests if r["status"] == "PENDING")
    escalated = sum(r["status"] == "ESCALATED" for r in requests)  # Human queue ko untouched rakho.
    goals = read("business_goals")
    income = sum(Decimal(r["commission"]) for r in completed)  # Actual P3 commission sum.
    base = {g["metric"]: Decimal(g["baseline_value"]) for g in goals}
    if base != dict(monthly_income=income, active_customers=len(active), unresolved_requests=len(pending)+escalated):
        raise ValueError("CSV baseline and goals differ. Check synthetic data.")
    if len({r["history_id"] for r in month}) != len(month) or len({r["request_id"] for r in requests}) != len(requests):
        raise ValueError("Duplicate synthetic event ID.")
    return month, eligible, fees, pending, escalated, goals


def scenario(data, tasks, seed):  # Same seed se dono arms ko same chances milte hain.
    month, eligible, fees, pending, escalated, goals = data
    rng = Random(seed)  # Global random state change nahi hogi.
    income, active, closed = Decimal(0), set(), 0  # Monthly counters reset karo.
    daily = []  # Aggregate daily trace, customer IDs nahi.
    for day in range(1, 31):  # December 1 se 30 tak.
        recovered = returned = 0  # Aaj ke extra completions.
        for row in month:  # Previous period ki daily activity replay karo.
            if int(row["service_date"][-2:]) != day:
                continue  # Sirf matching day lo.
            if row["status"] == "COMPLETED":
                income += Decimal(row["commission"])  # Original completed service.
            elif row["status"] == "FAILED" and rng.random() < (0.30 if "REVIEW_SERVICE_INCOME" in tasks else 0.10):
                income += fees[row["service_id"]]  # Hypothetical successful recovery par ek commission.
                recovered += 1
            else:
                continue  # Abhi bhi failed hai, koi income nahi.
            active.add(row["customer_id"])  # Ek customer ko sirf ek baar count karo.
        for customer in eligible[day-1::30]:  # Har eligible candidate ko ek opportunity.
            chance = rng.random()  # Dono arms mein same draw.
            service = rng.choice(month)["service_id"]  # Same historical service mix.
            if customer not in active and chance < (0.35 if "REVIEW_REACTIVATION" in tasks else 0.10):
                income += fees[service]  # Ek hypothetical completed return service.
                active.add(customer)
                returned += 1
        for slot in range(2):  # Dono arms mein har din do draws consume karo.
            evidence = rng.random() < 0.65  # Hypothetical resolution evidence milne ki chance.
            if evidence and (slot == 0 or "REVIEW_BACKLOG" in tasks) and closed < len(pending):
                closed += 1  # Earliest due pending request first, resolution se extra income nahi.
        daily.append(dict(day=day, income=str(income), active=len(active), returned=returned,
                          recovered=recovered, unresolved=len(pending)+escalated-closed))
    state = dict(income_summary={"current_income": income}, customer_summary={"active_customers": len(active)},
                 request_summary={"unresolved_requests": daily[-1]["unresolved"]}, business_goals=goals)
    result = evaluate(state)["evaluation_results"]  # Existing evaluator se gaps aur growth lo.
    return {"evaluation": result, "daily": daily}  # Report mein summary aur trace dono milenge.


def study(tasks, seed=71):  # Two-arm comparison.
    data = inputs()
    control = scenario(data, set(), seed)  # Review ka koi extra effect nahi.
    assisted = scenario(data, tasks, seed)  # Assumed effects sirf selected reviews ke liye.
    a, b = [arm["evaluation"]["metrics"] for arm in (control, assisted)]
    difference = Decimal(b["monthly_income"]["current"]) - Decimal(a["monthly_income"]["current"])
    priority = brief({"status": "COMPLETED", "evaluation_results": assisted["evaluation"]})["focus"]
    return dict(seed=seed, tasks=sorted(tasks), control=control, assisted=assisted,
                difference_inr=str(difference), trends=compare(a, b), next_focus=priority,
                interpretation="Synthetic assumptions only. Real business impact not measured.")


if __name__ == "__main__":  # Import par automatic simulation nahi.
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", type=UUID)  # Optional existing approved simulation.
    parser.add_argument("--seed", type=int, default=71)  # Repeatable experiment.
    parser.add_argument("--daily", action="store_true")  # Daily trace optional hai.
    args = parser.parse_args()
    tasks = TASKS  # Preview mein sab review effects hypothetical hain.
    if args.run_id:
        from database.connection import get_connection
        from psycopg import Error
        try:
            with get_connection() as db:
                db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                tasks = checked_tasks(db, args.run_id)  # No approval prompt, no execution.
        except (ValueError, Error) as exc:
            raise SystemExit(f"Evidence check blocked. {exc}") from None
    report = study(tasks, args.seed)
    report["source"] = str(args.run_id) if args.run_id else "WHAT_IF_PREVIEW"
    if not args.daily:
        for arm in ("control", "assisted"):
            del report[arm]["daily"]  # Terminal par compact summary rakho.
    print(json.dumps(report, indent=2))