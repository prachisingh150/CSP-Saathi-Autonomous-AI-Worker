"""
CSP SAATHI - AUTOMATIC RETRY TESTS

Verify:
- Recovery from temporary failures
- Automatic retry mechanism
- Exponential backoff
- Maximum retry limit
- Human review escalation
- Prevention of uncertain retries
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

from contextlib import nullcontext

from unittest.mock import patch

import pytest

from psycopg.errors import (
    DeadlockDetected,
    LockNotAvailable
)

from agents import executor, human_review

from test_human_review import saved_review, pending


# ============================================================
# 2. CREATE APPROVED WORKFLOW FIXTURE
# ============================================================

@pytest.fixture
def approved(pending, monkeypatch):

    db, run_id = pending

    monkeypatch.setattr(

        executor,

        "get_connection",

        lambda: nullcontext(db)

    )

    with patch(

        "builtins.input",

        return_value="APPROVE"

    ):

        human_review.review(run_id)

    return db, run_id


# ============================================================
# 3. TEST AUTOMATIC RETRY RECOVERY
# ============================================================

def test_retry_recovers(approved):

    db, run_id = approved

    real = executor.save_results

    def fail_once(*args):

        real(*args)

        raise DeadlockDetected()

    with (
        patch.object(
            executor,
            "save_results"
        ) as save,

        patch.object(
            executor,
            "sleep"
        ) as wait
    ):

        save.side_effect = fail_once

        def resume(seconds):

            assert db.execute("""

                SELECT to_regclass(
                    'simulation_history'
                )

            """).fetchone()[0] is None

            save.side_effect = real

        wait.side_effect = resume

        assert len(
            executor.simulate(run_id)
        ) == 3

        assert save.call_count == 2

        wait.assert_called_once_with(1)


# ============================================================
# 4. TEST MAXIMUM RETRY LIMIT
# ============================================================

def test_retry_limit(approved):

    db, run_id = approved

    with (
        patch.object(

            executor,

            "save_results",

            side_effect=LockNotAvailable()

        ) as save,

        patch.object(

            executor,

            "sleep"

        ) as wait
    ):

        for _ in range(2):

            with pytest.raises(

                ValueError,

                match="REVIEW_REQUIRED"

            ):

                executor.simulate(run_id)

        assert save.call_count == 4

        assert [

            c.args[0]

            for c in wait.call_args_list

        ] == [1, 2, 4]

        assert db.execute("""

            SELECT outcome

            FROM simulation_failures

            WHERE run_id = %s

            AND attempt = 4

        """, (run_id,)).fetchone() == (

            "REVIEW_REQUIRED",

        )


# ============================================================
# 5. TEST UNCERTAIN EXECUTION OUTCOME
# ============================================================

def test_no_retry_on_uncertain_result(approved):

    _, run_id = approved

    with patch.object(

        executor,

        "save_results",

        side_effect=TimeoutError()

    ) as save:

        with pytest.raises(TimeoutError):

            executor.simulate(run_id)

        assert save.call_count == 1