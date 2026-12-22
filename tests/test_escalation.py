from unittest.mock import patch
from uuid import uuid4

import pytest

from psycopg.errors import LockNotAvailable

from agents import escalation, executor
from test_retry import approved, pending, saved_review


@pytest.mark.parametrize(
    "choice",
    ["STOP", "REPLAN"]
)
def test_escalation(approved, choice):

    db, run_id = approved

    assert escalation.pending_reviews(db) == []

    with patch.object(executor, "sleep"), patch.object(
        executor,
        "save_results",
        side_effect=LockNotAvailable()
    ) as save:

        with pytest.raises(
            ValueError,
            match="REVIEW_REQUIRED"
        ):
            executor.simulate(run_id)

        rows = escalation.pending_reviews(db)

        assert len(rows) == 1

        assert rows[0][:3] == (
            run_id,
            4,
            "LockNotAvailable"
        )

        assert not escalation.resolve(
            db, uuid4(), choice
        )

        with pytest.raises(ValueError):
            escalation.resolve(
                db, run_id, "APPROVE"
            )

        assert escalation.resolve(
            db, run_id, choice
        )

        assert not escalation.resolve(
            db, run_id, "STOP"
        )

        assert escalation.pending_reviews(db) == []

        with pytest.raises(
            ValueError,
            match="REVIEW_REQUIRED"
        ):
            executor.simulate(run_id)

        assert save.call_count == 4