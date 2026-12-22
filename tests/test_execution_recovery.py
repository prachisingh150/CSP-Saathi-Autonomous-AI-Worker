"""
CSP SAATHI - EXECUTION RECOVERY TESTS

Verify:
- Transaction rollback
- Interrupted simulation recovery
- Successful retry
- Duplicate record prevention
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

from contextlib import nullcontext

from unittest.mock import patch

import pytest

from psycopg.types.json import Jsonb

from agents import executor, human_review

from test_human_review import saved_review, pending


# ============================================================
# 2. TEST ROLLBACK AND RETRY
# ============================================================

def test_rollback_and_retry(pending, monkeypatch):

    db, run_id = pending

    monkeypatch.setattr(

        executor,

        "get_connection",

        lambda: nullcontext(db)

    )


    # ========================================================
    # 3. SIMULATE HUMAN APPROVAL
    # ========================================================

    with patch(

        "builtins.input",

        return_value="APPROVE"

    ):

        human_review.review(run_id)


    # ========================================================
    # 4. FETCH EXECUTION HISTORY
    # ========================================================

    def history():

        return db.execute("""

            SELECT idempotency_key,

                   result,

                   created_at

            FROM simulation_history

            WHERE run_id = %s

            ORDER BY idempotency_key

        """, (run_id,)).fetchall()


    # ========================================================
    # 5. SIMULATE EXECUTION INTERRUPTION
    # ========================================================

    def interrupt_second_write(result):

        if len(history()) == 1:

            raise RuntimeError(

                "Simulated interruption"

            )

        return Jsonb(result)


    # ========================================================
    # 6. INJECT CONTROLLED FAILURE
    # ========================================================

    with patch.object(

        executor,

        "Jsonb",

        side_effect=interrupt_second_write

    ):

        with pytest.raises(

            RuntimeError,

            match="Simulated interruption"

        ):

            executor.simulate(run_id)


    # ========================================================
    # 7. VERIFY TRANSACTION ROLLBACK
    # ========================================================

    table = db.execute("""

        SELECT to_regclass('simulation_history')

    """).fetchone()[0]

    assert table is None or history() == []


    # ========================================================
    # 8. RETRY EXECUTION
    # ========================================================

    report = executor.simulate(run_id)

    first = history()

    assert len(first) == len(report) == 3


    # ========================================================
    # 9. VERIFY IDEMPOTENCY
    # ========================================================

    assert executor.simulate(run_id) == report

    assert history() == first