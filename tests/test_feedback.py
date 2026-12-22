"""Use the same temporary PostgreSQL table and synthetic fixture as progress tests."""
import pytest
from memory.feedback import feedback
from test_progress import db, sample


def test_baseline_feedback(db, sample):
    sample["customer_id"] = "PRIVATE_TEST_ID"
    result = feedback(db, "control", 1, sample)
    assert result["focus"] == "unresolved_requests"
    assert result["feedback"]["monthly_income"]["trend"] == "BASELINE"
    assert result["advisory_only"] is True
    assert result["business_impact"] == "NOT_MEASURED"
    assert "PRIVATE_TEST_ID" not in str(result)


def test_replay_and_conflict(db, sample):
    feedback(db, "control", 1, sample)
    assert feedback(db, "control", 1, sample)["write"] == "REUSED"
    sample["income_summary"]["current_income"] = 18000
    with pytest.raises(ValueError, match="different data"):
        feedback(db, "control", 1, sample)


def test_unchanged(db, sample):
    feedback(db, "control", 1, sample)
    result = feedback(db, "control", 2, sample)
    assert result["previous"] == 1
    assert all(item["trend"] == "UNCHANGED" for item in result["feedback"].values())
    assert "Review" in result["feedback"]["monthly_income"]["message"]


@pytest.mark.parametrize("pending,trend", [(20, "IMPROVED"), (50, "WORSENED")])
def test_backlog_direction(db, sample, pending, trend):
    feedback(db, "experiment", 1, sample)
    sample["request_summary"]["unresolved_requests"] = pending
    result = feedback(db, "experiment", 2, sample)
    assert result["feedback"]["unresolved_requests"]["trend"] == trend
    assert ("unresolved_requests" in result["review_next"]) == (pending == 50)


def test_changed_target(db, sample):
    feedback(db, "control", 1, sample)
    sample["business_goals"][0]["target_value"] = 22000
    result = feedback(db, "control", 2, sample)
    assert "Verify" in result["feedback"]["monthly_income"]["message"]
    assert "monthly_income" in result["review_next"]


def test_scenario_isolation(db, sample):
    feedback(db, "control", 1, sample)
    assert feedback(db, "experiment", 2, sample)["previous"] is None


def test_all_met(db, sample):
    sample["income_summary"]["current_income"] = 19550
    sample["customer_summary"]["active_customers"] = 400
    sample["request_summary"]["unresolved_requests"] = 15
    result = feedback(db, "control", 1, sample)
    assert result["focus"] is None
    assert all("Goal met" in row["message"] for row in result["feedback"].values())
