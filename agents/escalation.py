"""
CSP SAATHI - HUMAN ESCALATION AGENT

Responsibilities:
- Identify exhausted workflows
- Display pending escalations
- Accept human recovery decisions
- Prevent duplicate decisions
- Preserve recovery history
- Keep failed workflows blocked
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

import argparse

from uuid import UUID

from database.connection import get_connection


# ============================================================
# 2. PREPARE ESCALATION TABLE
# ============================================================

def prepare(db):

    if db.execute("""

        SELECT to_regclass('simulation_failures')

    """).fetchone()[0] is None:

        return False

    db.execute("""

        CREATE TABLE IF NOT EXISTS escalation_reviews (

            run_id UUID PRIMARY KEY
            REFERENCES plan_reviews(run_id),

            decision TEXT NOT NULL

            CHECK (
                decision IN ('STOP', 'REPLAN')
            ),

            reviewed_at TIMESTAMPTZ
            NOT NULL DEFAULT now()

        )

    """)

    return True


# ============================================================
# 3. FETCH PENDING ESCALATIONS
# ============================================================

def pending_reviews(db):

    if not prepare(db):

        return []

    return db.execute("""

        SELECT f.run_id,

               f.attempt,

               f.reason,

               f.created_at

        FROM simulation_failures AS f

        LEFT JOIN escalation_reviews AS r

        ON r.run_id = f.run_id

        WHERE f.outcome = 'REVIEW_REQUIRED'

        AND r.run_id IS NULL

        ORDER BY f.created_at

    """).fetchall()


# ============================================================
# 4. RESOLVE HUMAN ESCALATION
# ============================================================

def resolve(db, run_id, decision):

    if decision not in {"STOP", "REPLAN"}:

        raise ValueError(

            "Choose STOP or REPLAN."

        )

    if not prepare(db):

        return False

    result = db.execute("""

        INSERT INTO escalation_reviews (

            run_id,

            decision

        )

        SELECT run_id, %s

        FROM simulation_failures

        WHERE run_id = %s

        AND outcome = 'REVIEW_REQUIRED'

        ON CONFLICT (run_id)

        DO NOTHING

    """, (

        decision,

        run_id

    ))

    return result.rowcount == 1


# ============================================================
# 5. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "run_id",

        type=UUID,

        nargs="?"

    )

    args = parser.parse_args()

    with get_connection() as db:

        rows = pending_reviews(db)


    # ========================================================
    # 6. DISPLAY ALL PENDING REVIEWS
    # ========================================================

    if args.run_id is None:

        print("Pending reviews:", len(rows))

        for row in rows:

            print(*row)


    # ========================================================
    # 7. REVIEW SPECIFIC WORKFLOW
    # ========================================================

    else:

        match = next(

            (
                r for r in rows

                if r[0] == args.run_id
            ),

            None

        )

        if match is None:

            raise SystemExit(

                "No pending escalation for this run."

            )

        print(*match)

        choice = input(

            "STOP / REPLAN / Enter to pause: "

        ).strip().upper()


        # ====================================================
        # 8. VALIDATE HUMAN INPUT
        # ====================================================

        if choice not in {"STOP", "REPLAN"}:

            print("Still pending.")

        else:

            with get_connection() as db:

                saved = resolve(

                    db,

                    args.run_id,

                    choice

                )

            if not saved:

                raise SystemExit(

                    "Review already handled or unavailable."

                )

            print(

                "Recorded:",

                choice,

                "| Original run remains blocked."

            )

            if choice == "REPLAN":

                print(

                    "After fixing the cause, run: "
                    "python -m agents.human_review"

                )