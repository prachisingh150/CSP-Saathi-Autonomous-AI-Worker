"""
CSP SAATHI - EXECUTION AUDIT LOGGER

Records:
- Workflow ID
- Attempt number
- Action ID
- Tool name
- Human decision
- Execution outcome
- Failure reason
- Retry decision
- Timestamp
"""


# ============================================================
# 1. CREATE AUDIT LOG FUNCTION
# ============================================================

def log_attempt(

    db,

    run_id,

    decision_id,

    actions,

    events,

    error,

    retry

):


    # ========================================================
    # 2. CREATE AUDIT TABLE
    # ========================================================

    db.execute("""

        CREATE TABLE IF NOT EXISTS execution_audit (

            run_id UUID
            REFERENCES plan_reviews(run_id),

            attempt INTEGER NOT NULL,

            action_id TEXT NOT NULL,

            tool_name TEXT NOT NULL,

            task TEXT NOT NULL,

            decision_id UUID NOT NULL,

            decision TEXT NOT NULL,

            outcome TEXT NOT NULL,

            reason TEXT,

            retry_decision TEXT NOT NULL,

            recorded_at TIMESTAMPTZ
            NOT NULL DEFAULT clock_timestamp(),

            PRIMARY KEY (
                run_id,
                attempt,
                action_id
            )

        )

    """)


    # ========================================================
    # 3. CALCULATE ATTEMPT NUMBER
    # ========================================================

    attempt = db.execute("""

        SELECT COALESCE(
            MAX(attempt),
            0
        ) + 1

        FROM execution_audit

        WHERE run_id = %s

    """, (run_id,)).fetchone()[0]


    # ========================================================
    # 4. EXTRACT FAILURE REASON
    # ========================================================

    reason = (

        type(error).__name__

        if error is not None

        else None

    )


    # ========================================================
    # 5. PROCESS INDIVIDUAL ACTIONS
    # ========================================================

    for action in actions:

        key = action["action_id"]

        outcome = events.get(

            key,

            "NOT_STARTED"

        )

        if (
            error is not None
            and outcome == "SIMULATED"
        ):

            outcome = "ROLLED_BACK"


        # ====================================================
        # 6. INSERT AUDIT RECORD
        # ====================================================

        db.execute("""

            INSERT INTO execution_audit (

                run_id,

                attempt,

                action_id,

                tool_name,

                task,

                decision_id,

                decision,

                outcome,

                reason,

                retry_decision

            )

            VALUES (

                %s,

                %s,

                %s,

                'executor.save_results',

                %s,

                %s,

                'APPROVE',

                %s,

                %s,

                %s

            )

        """, (

            run_id,

            attempt,

            key,

            action["task"],

            decision_id,

            outcome,

            reason,

            retry

        ))