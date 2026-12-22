from contextlib import nullcontext

from unittest.mock import patch

from uuid import uuid4

import pytest

from psycopg import sql

from agents import human_review as hr


# ============================================================
# 1. CREATE ISOLATED TEST DATABASE SCHEMA
# ============================================================

@pytest.fixture(scope="module")
def saved_review():

    schema = sql.Identifier(
        "review_test_" + uuid4().hex
    )

    with hr.get_connection() as db:

        with db.transaction(force_rollback=True):

            db.execute(
                sql.SQL(
                    "CREATE SCHEMA {}"
                ).format(schema)
            )

            db.execute(
                sql.SQL(
                    "SET LOCAL search_path TO {}"
                ).format(schema)
            )

            with patch.object(

                hr,

                "get_connection",

                side_effect=lambda: nullcontext(db)

            ):

                run_id = hr.start_review()

                assert run_id is not None

                yield db, run_id


# ============================================================
# 2. CREATE A FRESH PENDING REVIEW FOR EACH TEST
# ============================================================

@pytest.fixture
def pending(saved_review):

    db, run_id = saved_review

    with db.transaction(force_rollback=True):

        yield db, run_id


# ============================================================
# 3. READ HUMAN DECISION
# ============================================================

def read_decision(db, run_id):

    return db.execute(

        """
        SELECT
            decision,
            decision_id,
            decided_at

        FROM plan_reviews

        WHERE run_id = %s
        """,

        (run_id,)

    ).fetchone()


# ============================================================
# 4. TEST APPROVAL AND REJECTION
# ============================================================

@pytest.mark.parametrize(
    "choice",
    ["APPROVE", "REJECT"]
)

def test_pause_resume_and_lock(
    pending,
    choice
):

    db, run_id = pending

    with patch(
        "builtins.input",
        return_value=""
    ):

        hr.review(run_id)

    assert read_decision(
        db,
        run_id
    ) == (None, None, None)

    with patch(
        "builtins.input",
        return_value=choice
    ):

        hr.review(run_id)

    saved = read_decision(
        db,
        run_id
    )

    assert saved[0] == choice

    assert saved[1] is not None

    assert saved[2] is not None

    with patch("builtins.input") as prompt:

        hr.review(run_id)

        prompt.assert_not_called()

    assert read_decision(
        db,
        run_id
    ) == saved


# ============================================================
# 5. TEST INVALID INPUT
# ============================================================

def test_invalid_input_stays_pending(
    pending
):

    db, run_id = pending

    with patch(
        "builtins.input",
        return_value="maybe"
    ):

        hr.review(run_id)

    assert read_decision(
        db,
        run_id
    ) == (None, None, None)


# ============================================================
# 6. TEST UNKNOWN RUN ID
# ============================================================

def test_unknown_run(pending):

    with pytest.raises(

        SystemExit,

        match="Unknown run ID"

    ):

        hr.review(uuid4())


# ============================================================
# 7. TEST MODIFIED POLICY EVIDENCE
# ============================================================

def test_changed_evidence_blocks_review(
    pending
):

    db, run_id = pending

    db.execute(

        """
        UPDATE plan_reviews

        SET snapshot = jsonb_set(

            snapshot,

            '{policy_context}',

            '[]'::jsonb

        )

        WHERE run_id = %s
        """,

        (run_id,)

    )

    with patch("builtins.input") as prompt:

        with pytest.raises(

            SystemExit,

            match="Plan or policy check failed"

        ):

            hr.review(run_id)

        prompt.assert_not_called()

    assert read_decision(
        db,
        run_id
    ) == (None, None, None)