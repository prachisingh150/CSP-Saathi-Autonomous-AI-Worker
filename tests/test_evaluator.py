import pytest

from agents.evaluator import evaluate


# Create controlled testing data

@pytest.fixture
def sample():

    return {

        "income_summary": {
            "current_income": 17000
        },

        "customer_summary": {
            "active_customers": 350
        },

        "request_summary": {
            "unresolved_requests": 45
        },

        "business_goals": [

            dict(
                metric="monthly_income",
                baseline_value=17000,
                target_value=19550,
                comparison=">=",
                unit="INR"
            ),

            dict(
                metric="active_customers",
                baseline_value=350,
                target_value=400,
                comparison=">=",
                unit="COUNT"
            ),

            dict(
                metric="unresolved_requests",
                baseline_value=45,
                target_value=15,
                comparison="<=",
                unit="COUNT"
            )

        ]

    }


# Test 1 - Baseline evaluation

def test_baseline(sample):

    sample["execution_results"] = [
        {"status": "SIMULATED"}
    ]

    report = evaluate(sample)["evaluation_results"]

    assert report["targets_met"] == 0

    assert report["business_impact"] == "NOT_MEASURED"

    assert [

        m["gap"]

        for m in report["metrics"].values()

    ] == ["2550", "50", "30"]


# Test 2 - Successful goal achievement

def test_targets(sample):

    sample["income_summary"]["current_income"] = 19550

    sample["customer_summary"]["active_customers"] = 401

    sample["request_summary"]["unresolved_requests"] = 10

    report = evaluate(sample)["evaluation_results"]

    assert report["targets_met"] == 3

    assert (
        report["metrics"]["monthly_income"]["growth_pct"]
        == "15.00"
    )

    assert (
        report["metrics"]["unresolved_requests"]["gap"]
        == "0"
    )


# Test 3 - Zero baseline handling

def test_zero_baseline(sample):

    sample["business_goals"][0]["baseline_value"] = 0

    assert (
        evaluate(sample)["evaluation_results"]
        ["metrics"]["monthly_income"]["growth_pct"]
        is None
    )


# Test 4 - Duplicate business goals

def test_duplicate_goals(sample):

    sample["business_goals"][1] = (
        sample["business_goals"][0]
    )

    with pytest.raises(ValueError):

        evaluate(sample)


# Test 5 - Incorrect comparison operator

def test_wrong_operator(sample):

    sample["business_goals"][2]["comparison"] = ">="

    with pytest.raises(ValueError):

        evaluate(sample)


# Tests 6-10 - Invalid customer counts

@pytest.mark.parametrize(

    "bad",

    [-1, 1.5, "NaN", "Infinity", None]

)
def test_bad_count(sample, bad):

    sample["customer_summary"]["active_customers"] = bad

    with pytest.raises(ValueError):

        evaluate(sample)