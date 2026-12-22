"""
CSP SAATHI - AUDIT LOGGING TESTS

Verify:
- Execution history reuse
- Duplicate prevention
- Transaction rollback logging
- Failure tracking
- Automatic retry logging
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

from unittest.mock import patch

import pytest

from psycopg.errors import DeadlockDetected

from agents import executor

from test_retry import (
    approved,
    pending,
    saved_review
)


# ============================================================
# 2. TEST AUDIT LOGGING FOR REUSED RESULTS
# ============================================================

def test_audit_reuse(approved):

    db, run_id = approved

    for _ in range(2):

        executor.simulate(run_id)

    rows = db.execute("""

        SELECT attempt,

               outcome,

               COUNT(*)

        FROM execution_audit

        WHERE run_id = %s

        GROUP BY attempt, outcome

        ORDER BY attempt

    """, (run_id,)).fetchall()

    assert rows == [

        (1, "SIMULATED", 3),

        (2, "REUSED", 3)

    ]

    assert db.execute("""

        SELECT COUNT(*)

        FROM simulation_history

        WHERE run_id = %s

    """, (run_id,)).fetchone() == (3,)


# ============================================================
# 3. TEST AUDIT LOGGING FOR TRANSACTION ROLLBACK
# ============================================================

def test_audit_rollback(approved):

    db, run_id = approved

    original = executor.Jsonb

    with patch.object(

        executor,

        "Jsonb"

    ) as fake:

        def write(result):

            if fake.call_count == 2:

                raise RuntimeError(
                    "secret detail"
                )

            return original(result)

        fake.side_effect = write

        with pytest.raises(RuntimeError):

            executor.simulate(run_id)

    rows = db.execute("""

        SELECT outcome,

               reason,

               retry_decision

        FROM execution_audit

        WHERE run_id = %s

    """, (run_id,)).fetchall()

    assert sorted(rows) == [

        (x, "RuntimeError", "NO_RETRY")

        for x in (

            "FAILED",

            "NOT_STARTED",

            "ROLLED_BACK"

        )

    ]


# ============================================================
# 4. TEST AUDIT LOGGING FOR AUTOMATIC RETRY
# ============================================================

def test_audit_retry(approved):

    db, run_id = approved

    real = executor.save_results

    with (

        patch.object(

            executor,

            "save_results"

        ) as save,

        patch.object(

            executor,

            "sleep"

        )

    ):

        def transient(*args):

            report = real(*args)

            if save.call_count == 1:

                raise DeadlockDetected()

            return report

        save.side_effect = transient

        executor.simulate(run_id)

    rows = db.execute("""

        SELECT attempt,

               outcome,

               retry_decision,

               COUNT(*)

        FROM execution_audit

        WHERE run_id = %s

        GROUP BY attempt,

                 outcome,

                 retry_decision

        ORDER BY attempt

    """, (run_id,)).fetchall()

    assert rows == [

        (
            1,
            "ROLLED_BACK",
            "RETRY_PENDING",
            3
        ),

        (
            2,
            "SIMULATED",
            "NOT_NEEDED",
            3
        )

    ]