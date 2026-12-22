"""
CSP SAATHI - HUMAN REVIEW AGENT

Responsibilities:
- Start the business workflow.
- Save the proposed business plan.
- Allow human approval or rejection.
- Support pause and resume.
- Verify policy evidence before approval.
- Preserve the reviewed snapshot.
- Prevent duplicate decisions.

Simulation mode only.
No business actions are executed here.
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

import asyncio
import json
import sys

from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from workflows.business_graph import business_graph

from agents.policy_agent import validate_plan

from agents.state import create_initial_state

from database.connection import get_connection


# ============================================================
# 2. START HUMAN REVIEW
# ============================================================

def start_review():

    state = create_initial_state(
        "Review performance against business goals."
    )

    state = asyncio.run(
        business_graph.ainvoke(state)
    )

    print("Graph result:", state["status"])

    if state["status"] == "COMPLETED":

        print("No proposed actions. No review needed.")

        return None

    if state["status"] != "WAITING_FOR_APPROVAL":

        raise SystemExit(
            state["errors"][-1]
            if state["errors"]
            else "Review blocked."
        )

    run_id = UUID(state["run_id"])

    with get_connection() as db:

        db.execute("""

            CREATE TABLE IF NOT EXISTS plan_reviews (

                run_id UUID PRIMARY KEY,

                snapshot JSONB NOT NULL,

                created_at TIMESTAMPTZ
                NOT NULL DEFAULT now(),

                decision TEXT CHECK (
                    decision IN ('APPROVE', 'REJECT')
                ),

                decision_id UUID UNIQUE,

                decided_at TIMESTAMPTZ,

                reviewed_snapshot JSONB

            )

        """)

        db.execute("""

            ALTER TABLE plan_reviews

            ADD COLUMN IF NOT EXISTS
            reviewed_snapshot JSONB

        """)

        db.execute("""

            INSERT INTO plan_reviews (
                run_id,
                snapshot
            )

            VALUES (%s, %s)

        """, (
            run_id,
            Jsonb(state)
        ))

    print("Saved run:", run_id)

    return run_id


# ============================================================
# 3. LOAD SAVED REVIEW
# ============================================================

def review(run_id):

    with get_connection() as db:

        row = db.execute("""

            SELECT snapshot, decision

            FROM plan_reviews

            WHERE run_id = %s

        """, (run_id,)).fetchone()

    if row is None:

        raise SystemExit(
            "Unknown run ID."
        )

    state, decision = row

    if decision is not None:

        print("Already recorded:", decision)

        return


    # ========================================================
    # 4. VALIDATE SAVED STATE
    # ========================================================

    if (
        state["run_id"] != str(run_id)
        or state["simulation_mode"] is not True
        or state["status"] != "WAITING_FOR_APPROVAL"
        or state["approval_granted"] is not False
    ):

        raise SystemExit(
            "Invalid review state."
        )


    # ========================================================
    # 5. REVALIDATE POLICY EVIDENCE
    # ========================================================

    checked = validate_plan({

        **state,

        "status": "VALIDATING"

    })

    if (
        checked["status"] != "WAITING_FOR_APPROVAL"
        or checked["policy_context"] != state["policy_context"]
    ):

        raise SystemExit(
            "Plan or policy check failed. "
            "Start a new review."
        )


    # ========================================================
    # 6. DISPLAY PROPOSED ACTIONS
    # ========================================================

    print(
        "\nInternal simulation plan only. "
        "No customer contact or execution."
    )

    print(

        json.dumps(
            state["proposed_actions"],
            indent=2
        )

    )


    # ========================================================
    # 7. HUMAN INPUT
    # ========================================================

    choice = input(
        "\nAPPROVE / REJECT / Enter to pause: "
    ).strip().upper()

    if choice not in {"APPROVE", "REJECT"}:

        print(

            "Still pending. Resume with: "
            "python -m agents.human_review",

            run_id

        )

        return


    # ========================================================
    # 8. GENERATE UNIQUE DECISION ID
    # ========================================================

    decision_id = uuid4()


    # ========================================================
    # 9. SAVE HUMAN DECISION
    # ========================================================

    with get_connection() as db:

        db.execute("""

            ALTER TABLE plan_reviews

            ADD COLUMN IF NOT EXISTS
            reviewed_snapshot JSONB

        """)

        result = db.execute("""

            UPDATE plan_reviews

            SET decision = %s,

                decision_id = %s,

                decided_at = now(),

                reviewed_snapshot = snapshot

            WHERE run_id = %s

            AND decision IS NULL

            AND snapshot = %s

        """, (

            choice,

            decision_id,

            run_id,

            Jsonb(state)

        ))

        if result.rowcount != 1:

            raise SystemExit(

                "Review changed. "
                "Decision was not saved."

            )


    # ========================================================
    # 10. DISPLAY DECISION RESULT
    # ========================================================

    print("Recorded:", choice, decision_id)

    print("Actions executed: 0")


# ============================================================
# 11. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    run_id = (

        UUID(sys.argv[1])

        if len(sys.argv) > 1

        else start_review()

    )

    if run_id is not None:

        review(run_id)