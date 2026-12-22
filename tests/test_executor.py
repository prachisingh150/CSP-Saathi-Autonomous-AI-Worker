from contextlib import nullcontext
from unittest.mock import patch
import pytest
from agents import executor, human_review
from test_human_review import saved_review, pending


@pytest.mark.parametrize("choice", ["", "REJECT", "APPROVE"])
def test_simulation(pending, choice, monkeypatch):
    db, run_id = pending
    monkeypatch.setattr(executor, "get_connection", lambda: nullcontext(db))
    with patch("builtins.input", return_value=choice):
        human_review.review(run_id)
    if choice != "APPROVE":
        with pytest.raises(ValueError, match="No recorded approval"):
            executor.simulate(run_id)
        return
    report = executor.simulate(run_id)
    assert report and all(x["status"] == "SIMULATED" for x in report)
    assert executor.simulate(run_id) == report
    db.execute("UPDATE plan_reviews SET snapshot = snapshot - 'business_goal' WHERE run_id=%s", (run_id,))
    with pytest.raises(ValueError, match="changed review snapshot"):
        executor.simulate(run_id)
