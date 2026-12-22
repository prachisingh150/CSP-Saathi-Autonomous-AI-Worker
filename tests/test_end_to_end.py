"""Exercise the synthetic workflow inside the rollback-only review fixture."""
from contextlib import nullcontext
from unittest.mock import patch

import pytest

from inference import assistant
from memory.feedback import feedback
from test_human_review import pending, read_decision, saved_review
from workflows import supervisor as app


@pytest.fixture
def resume(pending, monkeypatch):
    db, run_id = pending
    # Keep review, audit, history and feedback writes in the isolated schema.
    for module in (app, app.executor, app.human_review):
        monkeypatch.setattr(module, "get_connection", lambda: nullcontext(db))

    def invoke(choice=None):
        with patch("builtins.input", return_value=choice) as prompt:
            report = app.supervisor.invoke({"run_id": str(run_id)})
            if choice is None:
                prompt.assert_not_called()
            return report
    return invoke


def test_pause_approve_replay_and_feedback(pending, resume):
    db, rid = pending
    with patch.object(app.executor, "simulate") as simulate:
        assert resume("")["status"] == "WAITING_FOR_APPROVAL"
        simulate.assert_not_called()
    assert read_decision(db, rid) == (None, None, None)

    # Observe the real evaluation input without changing its results.
    with patch.object(app, "evaluate", wraps=app.evaluate) as evaluate:
        first = resume("APPROVE")
        assert first["status"] == "COMPLETED"
        before = feedback(db, "experiment", 1, evaluate.call_args.args[0])
        assert before["previous"] is None
        decision = read_decision(db, rid)
        assert decision[0] == "APPROVE"
        results = first["execution_results"]
        assert results and all(row["status"] == "SIMULATED" for row in results)

        def history():
            return db.execute(
                "SELECT * FROM simulation_history WHERE run_id = %s ORDER BY idempotency_key",
                (rid,),
            ).fetchall()

        original = history()
        assert len(original) == len(results)
        second = resume()
        assert second["status"] == "COMPLETED"
        assert second["execution_results"] == results
        assert read_decision(db, rid) == decision
        assert history() == original
        audit = db.execute(
            "SELECT outcome FROM execution_audit WHERE run_id = %s AND attempt = 2",
            (rid,),
        ).fetchall()
        assert audit == [("REUSED",)] * len(results)
        assert evaluate.call_count == 2
        after = feedback(db, "experiment", 2, evaluate.call_args.args[0])

    assert after["previous"] == 1
    assert set(after["trends"].values()) == {"UNCHANGED"}
    assert after["business_impact"] == "NOT_MEASURED"
    assert after["advisory_only"] is True
    answer = assistant.ask(second, "What should I review first?")
    assert answer["topic"] == after["focus"] == "unresolved_requests"


@pytest.mark.parametrize("case,status", [("reject", "REJECTED"), ("missing_policy", "BLOCKED")])
def test_stop_before_execution(pending, resume, case, status):
    db, rid = pending
    if case == "missing_policy":
        db.execute("""UPDATE plan_reviews SET snapshot =
            jsonb_set(snapshot, '{policy_context}', '[]'::jsonb) WHERE run_id = %s""", (rid,))
    with patch.object(app.executor, "simulate") as simulate:
        report = resume("REJECT" if case == "reject" else None)
        assert report["status"] == status
        simulate.assert_not_called()
    assert read_decision(db, rid)[0] == ("REJECT" if case == "reject" else None)
    assert assistant.ask(report, "Income?", local=True)["mode"] == "SKIPPED"


def test_timeout_stops_and_skips_model(resume):
    with patch.object(app.executor, "simulate", side_effect=TimeoutError) as simulate:
        report = resume("APPROVE")
        simulate.assert_called_once()
    assert report["status"] == "UNCERTAIN"
    with patch.object(assistant, "classify") as model:
        assert assistant.ask(report, "Income?", local=True)["mode"] == "SKIPPED"
        model.assert_not_called()
