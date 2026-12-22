from unittest.mock import patch  # Test mein synthetic approval do.
import pytest  # Assertions aur fixtures ke liye.
from agents import executor, human_review
from evaluation.impact import TASKS, study, checked_tasks
from test_retry import approved, pending, saved_review  # Existing isolated test DB reuse karo.


def test_zero_effect():  # Same assumptions ke saath difference zero hona chahiye.
    report = study(set())
    assert report["control"] == report["assisted"]
    assert report["difference_inr"] == "0"


def test_daily():  # Reproducible 30-day report check karo.
    report = study(TASKS)
    assert report == study(TASKS)
    for arm in ("control", "assisted"):
        days = report[arm]["daily"]
        assert [d["day"] for d in days] == list(range(1, 31))
        assert all(d["unresolved"] >= 10 for d in days)  # Escalated cases human queue mein hain.
        assert report[arm]["evaluation"]["business_impact"] == "NOT_MEASURED"


def test_backlog_only():  # Request closure ki wajah se income add nahi honi chahiye.
    report = study({"REVIEW_BACKLOG"})
    assert report["difference_inr"] == "0"
    assert report["trends"]["active_customers"] == "UNCHANGED"


def test_verified_run(approved):  # Real simulator aur PostgreSQL audit join verify karo.
    db, rid = approved
    executor.simulate(rid)  # Synthetic test DB mein original results.
    executor.simulate(rid)  # Idempotent replay se duplicate evidence nahi banna chahiye.
    tasks = checked_tasks(db, rid)
    assert tasks == TASKS
    assert study(tasks)["assisted"]["evaluation"]["metrics"]
    db.execute("DELETE FROM execution_audit WHERE run_id=%s", (rid,))  # Temporary test schema only.
    with pytest.raises(ValueError, match="audit"):
        checked_tasks(db, rid)  # Missing audit par block karo.


@pytest.mark.parametrize("choice", ["", "REJECT"])
def test_no_permission(pending, choice):  # Pause aur reject dono par block hona chahiye.
    db, rid = pending
    with patch("builtins.input", return_value=choice):
        human_review.review(rid)
    with pytest.raises(ValueError, match="No recorded approval"):
        checked_tasks(db, rid)
