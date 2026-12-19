import json

from decimal import Decimal

import pytest

from tools import business_tools as tools


# ============================================================
# 1. INCOME SUMMARY TEST
# ============================================================

def test_income_summary():

    result = tools.get_income_summary()

    assert Decimal(result["previous_income"]) == Decimal("21000")

    assert Decimal(result["current_income"]) == Decimal("17000")

    assert Decimal(result["income_difference"]) == Decimal("4000")

    assert Decimal(result["decline_percentage"]) == Decimal("19.05")

    json.dumps(result, allow_nan=False)


# ============================================================
# 2. CUSTOMER SUMMARY TEST
# ============================================================

def test_customer_summary():

    result = tools.get_customer_summary()

    assert result["total_customers"] == 500

    assert result["active_customers"] == 350

    assert result["inactive_customers"] == 150

    assert (
        result["active_customers"]
        + result["inactive_customers"]
        == result["total_customers"]
    )


# ============================================================
# 3. SERVICE PERFORMANCE TEST
# ============================================================

def test_service_performance():

    services = tools.get_service_performance()

    assert len(services) == 5

    total_income = sum(

        Decimal(service["total_income"])

        for service in services

    )

    assert total_income == Decimal("17000")

    json.dumps(services, allow_nan=False)


# ============================================================
# 4. SERVICE REQUEST SUMMARY TEST
# ============================================================

def test_request_summary():

    result = tools.get_request_summary()

    assert result["total_requests"] == 100

    assert result["resolved_requests"] == 55

    assert result["unresolved_requests"] == 45

    assert result["overdue_requests"] == 30

    assert result["within_deadline"] == 15

    assert Decimal(result["resolution_rate"]) == Decimal("55")


# ============================================================
# 5. BUSINESS GOALS TEST
# ============================================================

def test_business_goals():

    goals = tools.get_business_goals()

    assert len(goals) == 3

    for goal in goals:

        assert goal["comparison"] in (">=", "<=")

        assert Decimal(goal["improvement_needed"]) >= 0

        assert goal["start_date"] <= goal["end_date"]

    json.dumps(goals, allow_nan=False)


# ============================================================
# 6. OVERDUE REQUESTS TEST
# ============================================================

def test_overdue_requests():

    requests = tools.get_overdue_requests(limit=100)

    assert len(requests) == 30

    for request in requests:

        assert request["days_overdue"] > 0

        assert request["status"] in (
            "PENDING",
            "ESCALATED"
        )

    expected_order = sorted(

        requests,

        key=lambda row: (

            row["status"] != "ESCALATED",

            row["due_date"],

            row["request_id"]

        )

    )

    assert requests == expected_order

    assert tools.get_overdue_requests(limit=5) == requests[:5]


# ============================================================
# 7. REACTIVATION CANDIDATES TEST
# ============================================================

def test_reactivation_candidates():

    result = tools.get_reactivation_candidates(
        limit=100
    )

    assert result["total_before_consent"] == 130

    assert result["requires_policy_review"] == 81

    candidates = result["candidates"]

    assert len(candidates) == 81

    for customer in candidates:

        assert customer["followup_consent"] == "GRANTED"

        assert (
            customer["review_status"]
            == "REQUIRES_POLICY_REVIEW"
        )

        assert customer["inactive_days"] >= 30

    json.dumps(result, allow_nan=False)


# ============================================================
# 8. CUSTOMER CONSENT TESTS
# ============================================================

@pytest.mark.parametrize(

    "stored_consent, expected_consent, expected_block",

    [

        ("GRANTED", "GRANTED", False),

        ("DENIED", "DENIED", True),

        ("UNKNOWN", "UNKNOWN", True),

        (None, "NOT_FOUND", True)

    ]

)

def test_customer_consent(
    monkeypatch,
    stored_consent,
    expected_consent,
    expected_block
):

    def fake_execute_query(query, params):

        assert params == ("CUST0405",)

        if stored_consent is None:

            return []

        return [
            {
                "followup_consent": stored_consent
            }
        ]

    monkeypatch.setattr(
        tools.db,
        "execute_query",
        fake_execute_query
    )

    result = tools.check_customer_consent(
        "CUST0405"
    )

    assert result["consent"] == expected_consent

    assert result["requires_block"] is expected_block


# ============================================================
# 9. INVALID CUSTOMER ID TEST
# ============================================================

def test_invalid_customer_id():

    with pytest.raises(
        ValueError,
        match="Invalid customer ID"
    ):

        tools.check_customer_consent("   ")


# ============================================================
# 10. INVALID LIMIT TESTS
# ============================================================

@pytest.mark.parametrize(
    "invalid_limit",
    [0, -1, 101, True]
)

def test_invalid_overdue_limit(invalid_limit):

    with pytest.raises(ValueError):

        tools.get_overdue_requests(
            limit=invalid_limit
        )


@pytest.mark.parametrize(
    "invalid_limit",
    [0, -1, 101, True]
)

def test_invalid_reactivation_limit(invalid_limit):

    with pytest.raises(ValueError):

        tools.get_reactivation_candidates(
            limit=invalid_limit
        )


# ============================================================
# 11. POLICY RETRIEVAL TEST
# ============================================================

def test_policy_context():

    results = tools.get_policy_context(

        query="What should happen if a tool fails during execution?",

        top_k=5

    )

    assert 1 <= len(results) <= 5

    for result in results:

        assert (
            result["validation_status"]
            == "SOURCE_VALIDATED"
        )

        assert result["metadata"]["status"] == "APPROVED"

        assert result["document"].strip()

    retrieved_policy_ids = {

        result["metadata"]["policy_id"]

        for result in results

    }

    assert "POL006" in retrieved_policy_ids

    json.dumps(results, allow_nan=False)