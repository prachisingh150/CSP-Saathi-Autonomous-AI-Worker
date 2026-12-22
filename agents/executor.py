import argparse
from agents.audit import log_attempt
from time import sleep
from psycopg.errors import DeadlockDetected, LockNotAvailable
import json
from uuid import UUID
from psycopg.types.json import Jsonb

from agents.policy_agent import validate_plan
from database.connection import get_connection


def validated_actions(row, run_id):
    if row is None:
        raise ValueError("Unknown run ID.")
    state, decision, decision_id, decided_at, unchanged = row
    if decision != "APPROVE" or not decision_id or not decided_at:
        raise ValueError("No recorded approval.")
    if unchanged is not True or state["run_id"] != str(run_id):
        raise ValueError("Missing or changed review snapshot. Start a new review.")
    if state["simulation_mode"] is not True or state["status"] != "WAITING_FOR_APPROVAL":
        raise ValueError("Invalid simulation state.")

    checked = validate_plan({**state, "status": "VALIDATING"})
    if checked["status"] != "WAITING_FOR_APPROVAL" or checked["policy_context"] != state["policy_context"]:
        raise ValueError("Plan or policy evidence changed.")

    return decision_id, state["proposed_actions"]


MAX_RETRIES = 3


def simulate(run_id: UUID) -> list[dict]:
    while True:
        with get_connection() as db, db.transaction():
            row = db.execute("""
                SELECT snapshot, decision, decision_id, decided_at,
                       snapshot = (to_jsonb(r) -> 'reviewed_snapshot')
                FROM plan_reviews AS r WHERE run_id = %s FOR UPDATE
            """, (run_id,)).fetchone()
            decision_id, actions = validated_actions(row, run_id)

            db.execute("""
                CREATE TABLE IF NOT EXISTS simulation_failures (
                    run_id UUID REFERENCES plan_reviews(run_id),
                    attempt INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT now(),
                    PRIMARY KEY (run_id, attempt)
                )
            """)
            failures = db.execute("""
                SELECT COUNT(*) FROM simulation_failures WHERE run_id = %s
            """, (run_id,)).fetchone()[0]
            if failures > MAX_RETRIES:
                raise ValueError("REVIEW_REQUIRED: retry limit reached.")

            events = {}
            failure = None
            retry = "NOT_NEEDED"
            try:
                with db.transaction():
                    report = save_results(db, run_id, decision_id, actions, events)
            except (DeadlockDetected, LockNotAvailable) as error:
                failure = error
                attempt = failures + 1
                retry = "REVIEW_REQUIRED" if attempt > MAX_RETRIES else "RETRY_PENDING"
                db.execute("""
                    INSERT INTO simulation_failures (run_id, attempt, reason, outcome)
                    VALUES (%s, %s, %s, %s)
                """, (run_id, attempt, type(error).__name__, retry))
            except Exception as error:
                failure = error
                retry = "NO_RETRY"

            log_attempt(db, run_id, decision_id, actions, events, failure, retry)

        if failure is None:
            return report
        if retry == "NO_RETRY":
            raise failure
        if retry == "REVIEW_REQUIRED":
            raise ValueError("REVIEW_REQUIRED: retry limit reached.")
        sleep(2 ** (attempt - 1))


def backlog_worklist(db, run_id, key, *, create=False):
    """Persist one ordered snapshot per new backlog action, including empty lists."""
    if not create:
        # Runs completed before worklists were introduced have no snapshot.
        if db.execute("SELECT to_regclass('backlog_worklists')").fetchone()[0] is None:
            return None
        row = db.execute("""
            SELECT items FROM backlog_worklists
            WHERE run_id = %s AND idempotency_key = %s
        """, (run_id, key)).fetchone()
        return row[0] if row else None

    db.execute("""
        CREATE TABLE IF NOT EXISTS backlog_worklists (
            run_id UUID NOT NULL,
            idempotency_key TEXT NOT NULL,
            items JSONB NOT NULL CHECK (jsonb_typeof(items) = 'array'
                                       AND jsonb_array_length(items) <= 5),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (run_id, idempotency_key),
            FOREIGN KEY (run_id, idempotency_key)
                REFERENCES simulation_history(run_id, idempotency_key)
                ON DELETE CASCADE
        )
    """)
    # The demo stores synthetic business records in public. Review fixtures
    # isolate workflow writes in another schema with a restricted search path.
    # Select, rank and save in one statement. Only task results use Jsonb(result).
    return db.execute("""
        WITH shortlist AS (
            SELECT request_id, due_date
            FROM public.service_requests
            WHERE status = 'PENDING' AND resolved_date IS NULL
            ORDER BY due_date, request_id
            LIMIT 5
        ), ranked AS (
            SELECT row_number() OVER (ORDER BY due_date, request_id) AS priority,
                   request_id, due_date
            FROM shortlist
        )
        INSERT INTO backlog_worklists (run_id, idempotency_key, items)
        SELECT %s, %s, COALESCE(jsonb_agg(to_jsonb(r) ORDER BY r.priority), '[]'::jsonb)
        FROM ranked AS r
        RETURNING items
    """, (run_id, key)).fetchone()[0]


def save_reactivation_worklist(db, run_id, key):
    """Save an internal review snapshot only. This never authorizes contact."""
    from database.analytics import REFERENCE_DATE, PERIOD_DAYS

    db.execute("""
        CREATE TABLE IF NOT EXISTS reactivation_worklists (
            run_id UUID NOT NULL,
            idempotency_key TEXT NOT NULL,
            items JSONB NOT NULL CHECK (jsonb_typeof(items) = 'array'
                                        AND jsonb_array_length(items) <= 5),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (run_id, idempotency_key),
            FOREIGN KEY (run_id, idempotency_key)
                REFERENCES simulation_history(run_id, idempotency_key)
                ON DELETE CASCADE
        )
    """)
    # Read consent and completed activity together in the same transaction.
    # Use the same simulated day and inclusive window as database.analytics.
    db.execute("""
        WITH settings AS (
            SELECT %s::date AS as_of, %s::integer AS days
        ), eligible AS (
            SELECT c.customer_id, MAX(h.service_date) AS last_service_date,
                   s.as_of - MAX(h.service_date) AS inactive_days
            FROM public.customers c
            JOIN public.service_history h ON h.customer_id = c.customer_id
            CROSS JOIN settings s
            WHERE c.followup_consent = 'GRANTED'
              AND h.status = 'COMPLETED' AND h.service_date <= s.as_of
            GROUP BY c.customer_id, s.as_of, s.days
            HAVING s.as_of - MAX(h.service_date) >= s.days
            ORDER BY inactive_days DESC, c.customer_id
            LIMIT 5
        ), ranked AS (
            SELECT row_number() OVER (ORDER BY inactive_days DESC, customer_id) AS priority,
                   customer_id, last_service_date, inactive_days,
                   'REQUIRES_POLICY_REVIEW'::text AS review_status
            FROM eligible
        )
        INSERT INTO reactivation_worklists (run_id, idempotency_key, items)
        SELECT %s, %s, COALESCE(jsonb_agg(to_jsonb(r) ORDER BY r.priority), '[]'::jsonb)
        FROM ranked r
    """, (REFERENCE_DATE, PERIOD_DAYS, run_id, key))


def save_service_income_review(db, run_id, key):
    """Keep the P2/P3 comparison in the same transaction as the task."""
    from agents.service_income_review import QUERY, diagnose_income

    cursor = db.execute(QUERY)
    columns = [column.name for column in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    totals, declines = diagnose_income(rows)

    # Store exact decimal strings for money. Counts and priorities stay integers.
    items = []
    for rank, service in enumerate(declines, 1):
        items.append({
            **service, "priority": rank,
            "P2": str(service["P2"]), "P3": str(service["P3"]),
            "decline": str(service["decline"]),
        })
    report = {
        "P2": str(totals["P2"]), "P3": str(totals["P3"]),
        "net_change": str(totals["P3"] - totals["P2"]),
        "items": items,
    }
    db.execute("""
        CREATE TABLE IF NOT EXISTS service_income_reviews (
            run_id UUID NOT NULL,
            idempotency_key TEXT NOT NULL,
            report JSONB NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (run_id, idempotency_key),
            FOREIGN KEY (run_id, idempotency_key)
                REFERENCES simulation_history(run_id, idempotency_key)
                ON DELETE CASCADE
        )
    """)
    db.execute("""
        INSERT INTO service_income_reviews (run_id, idempotency_key, report)
        VALUES (%s, %s, %s::jsonb)
    """, (run_id, key, json.dumps(report)))


def save_results(db, run_id, decision_id, actions, events):
    db.execute("""
        CREATE TABLE IF NOT EXISTS simulation_history (
            run_id UUID REFERENCES plan_reviews(run_id),
            idempotency_key TEXT NOT NULL,
            decision_id UUID NOT NULL,
            result JSONB NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (run_id, idempotency_key)
        )
    """)
    report = []
    for action in actions:
        events[action["action_id"]] = "FAILED"
        key = action["idempotency_key"]
        result = {
            "task": action["task"], "gap": action["gap"],
            "unit": action["unit"], "status": "SIMULATED"
        }
        saved = db.execute("""
            SELECT decision_id, result FROM simulation_history
            WHERE run_id = %s AND idempotency_key = %s
        """, (run_id, key)).fetchone()
        reused = saved is not None
        if saved is None:
            inserted = db.execute("""
                INSERT INTO simulation_history
                    (run_id, idempotency_key, decision_id, result)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (run_id, idempotency_key) DO NOTHING
            """, (run_id, key, decision_id, Jsonb(result)))

            reused = inserted.rowcount == 0
            saved = db.execute("""
                SELECT decision_id, result FROM simulation_history
                WHERE run_id = %s AND idempotency_key = %s
            """, (run_id, key)).fetchone()
        if saved != (decision_id, result):
            raise ValueError("Simulation history mismatch.")
        output = dict(saved[1])
        if action["task"] == "REVIEW_BACKLOG":
            # Same savepoint as history. A failed worklist write rolls back both.
            items = backlog_worklist(db, run_id, key, create=not reused)
            if items is not None:
                output["worklist"] = items
        elif action["task"] == "REVIEW_REACTIVATION" and not reused:
            # Replays leave the original snapshot (or legacy absence) untouched.
            save_reactivation_worklist(db, run_id, key)
        elif action["task"] == "REVIEW_SERVICE_INCOME" and not reused:
            save_service_income_review(db, run_id, key)
        events[action["action_id"]] = "REUSED" if reused else "SIMULATED"
        report.append(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", type=UUID)
    args = parser.parse_args()
    try:
        print(json.dumps(simulate(args.run_id), indent=2))
    except ValueError as error:
        raise SystemExit(f"[BLOCKED] {error}") from None
