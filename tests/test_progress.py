import pytest  # Fixtures aur error assertions ke liye.
from memory.progress import remember, get_connection  # Actual memory code test karo.
from test_evaluator import sample  # Step 67 ki synthetic fixture reuse karo.


@pytest.fixture
def db():  # Tests ke liye disposable table banao.
    with get_connection() as conn:  # Project ke PostgreSQL se connect karo.
        with conn.transaction(force_rollback=True):  # Test ke writes undo honge.
            conn.execute("CREATE TEMP TABLE csp_progress (scenario TEXT, observation INT, metrics JSONB, PRIMARY KEY (scenario, observation))")
            yield conn  # Temporary table permanent history ko shadow karti hai.


def test_baseline(db, sample):  # First observation ke liye previous record nahi hota.
    sample["customer_id"] = "PRIVATE_TEST_ID"  # Extra field se privacy check karo.
    result = remember(db, "control", 1, sample)
    assert result["previous"] is None and result["trends"] == {}  # Fake trend nahi bana.
    assert "PRIVATE_TEST_ID" not in db.execute("SELECT metrics::text FROM csp_progress").fetchone()[0]


def test_repeat(db, sample):  # Same input, same identity.
    remember(db, "control", 1, sample)
    assert remember(db, "control", 1, sample)["write"] == "REUSED"  # Repeat detect hua.
    assert db.execute("SELECT COUNT(*) FROM csp_progress").fetchone()[0] == 1  # Duplicate nahi.


def test_conflict(db, sample):  # Same number par changed input reject karo.
    remember(db, "control", 1, sample)
    sample["income_summary"]["current_income"] = 18000  # Sirf fixture change ki.
    with pytest.raises(ValueError, match="different data"):
        remember(db, "control", 1, sample)  # Overwrite attempt fail hona chahiye.


def test_direction(db, sample):  # Improvement aur deterioration ek saath test karo.
    remember(db, "experiment", 1, sample)
    sample["request_summary"]["unresolved_requests"] = 35  # Backlog kam hua.
    sample["customer_summary"]["active_customers"] = 340  # Customer count gira.
    result = remember(db, "experiment", 2, sample)
    assert result["trends"]["unresolved_requests"] == "IMPROVED"
    assert result["trends"]["monthly_income"] == "UNCHANGED"
    assert result["review_next"] == ["active_customers"]  # Sirf decline flag hua.
    assert result["business_impact"] == "NOT_MEASURED"  # Causation claim nahi kiya.


def test_separate(db, sample):  # Control aur experiment independent rakho.
    remember(db, "control", 1, sample)
    assert remember(db, "experiment", 2, sample)["previous"] is None


def test_goal_change(db, sample):  # Target badla toh trend misleading ho sakta hai.
    remember(db, "control", 1, sample)
    sample["business_goals"][0]["target_value"] = 22000
    assert remember(db, "control", 2, sample)["trends"]["monthly_income"] == "GOAL_CHANGED"


def test_invalid(db, sample):  # Negative numbers ko store mat karo.
    with pytest.raises(ValueError, match="positive"):
        remember(db, "control", -1, sample)
