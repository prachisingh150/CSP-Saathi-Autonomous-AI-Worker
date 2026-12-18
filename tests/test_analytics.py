from decimal import Decimal

import pytest

from database.analytics import (
    get_monthly_performance,
    get_income_analysis,
    get_customer_summary,
    get_reactivation_opportunities,
    get_service_performance,
    get_request_summary,
    get_overdue_requests,
    get_goal_analysis
)


# ============================================================
# 1. BUSINESS PERFORMANCE TESTS
# ============================================================

def test_business_periods():

    result = get_monthly_performance()

    assert len(result) == 3


def test_previous_income():

    result = get_income_analysis()

    assert result["previous_income"] == 21000


def test_current_income():

    result = get_income_analysis()

    assert result["current_income"] == 17000


def test_income_decline():

    result = get_income_analysis()

    assert result["decline_percentage"] == Decimal("19.05")


def test_income_difference():

    result = get_income_analysis()

    assert result["income_difference"] == 4000


# ============================================================
# 2. CUSTOMER ACTIVITY TESTS
# ============================================================

def test_total_customers():

    result = get_customer_summary()

    assert result["total_customers"] == 500


def test_active_customers():

    result = get_customer_summary()

    assert result["active_customers"] == 350


def test_inactive_customers():

    result = get_customer_summary()

    assert result["inactive_customers"] == 150


def test_customer_count_consistency():

    result = get_customer_summary()

    assert (
        result["active_customers"]
        + result["inactive_customers"]
        == result["total_customers"]
    )


# ============================================================
# 3. REACTIVATION TESTS
# ============================================================

def test_reactivation_candidates():

    result = get_reactivation_opportunities()

    assert len(result) == 130


def test_reactivation_inactivity_period():

    result = get_reactivation_opportunities()

    assert result

    for customer in result:

        assert customer["inactive_days"] >= 30


def test_denied_consent():

    result = get_reactivation_opportunities()

    denied_customers = [
        customer
        for customer in result
        if customer["followup_consent"] == "DENIED"
    ]

    assert denied_customers

    for customer in denied_customers:

        assert customer["review_status"] == "BLOCKED"


def test_unknown_consent():

    result = get_reactivation_opportunities()

    unknown_customers = [
        customer
        for customer in result
        if customer["followup_consent"] == "UNKNOWN"
    ]

    assert unknown_customers

    for customer in unknown_customers:

        assert (
            customer["review_status"]
            == "NEEDS_CLARIFICATION"
        )


def test_granted_consent_requires_review():

    result = get_reactivation_opportunities()

    granted_customers = [
        customer
        for customer in result
        if customer["followup_consent"] == "GRANTED"
    ]

    assert granted_customers

    for customer in granted_customers:

        assert (
            customer["review_status"]
            == "REQUIRES_POLICY_REVIEW"
        )


# ============================================================
# 4. SERVICE PERFORMANCE TESTS
# ============================================================

def test_service_count():

    result = get_service_performance()

    assert len(result) == 5


def test_service_income_reconciliation():

    result = get_service_performance()

    total_income = sum(
        service["total_income"]
        for service in result
    )

    assert total_income == 17000


def test_completed_service_count():

    result = get_service_performance()

    completed = sum(
        service["completed_services"]
        for service in result
    )

    assert completed == 1870


# ============================================================
# 5. SERVICE REQUEST TESTS
# ============================================================

def test_total_requests():

    result = get_request_summary()

    assert result["total_requests"] == 100


def test_resolved_requests():

    result = get_request_summary()

    assert result["resolved_requests"] == 55


def test_unresolved_requests():

    result = get_request_summary()

    assert result["unresolved_requests"] == 45


def test_overdue_requests():

    result = get_request_summary()

    assert result["overdue_requests"] == 30


def test_resolution_rate():

    result = get_request_summary()

    assert result["resolution_rate"] == Decimal("55.00")


def test_request_consistency():

    result = get_request_summary()

    assert (
        result["resolved_requests"]
        + result["unresolved_requests"]
        == result["total_requests"]
    )


# ============================================================
# 6. INPUT VALIDATION TESTS
# ============================================================

def test_invalid_request_limit():

    with pytest.raises(ValueError):

        get_overdue_requests(limit=-1)


def test_excessive_request_limit():

    with pytest.raises(ValueError):

        get_overdue_requests(limit=1000)


def test_valid_request_limit():

    result = get_overdue_requests(limit=5)

    assert len(result) == 5


# ============================================================
# 7. BUSINESS GOAL TESTS
# ============================================================

def test_business_goal_count():

    result = get_goal_analysis()

    assert len(result) == 3


def test_income_goal():

    goals = get_goal_analysis()

    income_goal = next(
        goal
        for goal in goals
        if goal["metric"] == "monthly_income"
    )

    assert income_goal["target_value"] == 19550

    assert income_goal["improvement_needed"] == 2550


def test_customer_goal():

    goals = get_goal_analysis()

    customer_goal = next(
        goal
        for goal in goals
        if goal["metric"] == "active_customers"
    )

    assert customer_goal["target_value"] == 400

    assert customer_goal["improvement_needed"] == 50


def test_request_goal():

    goals = get_goal_analysis()

    request_goal = next(
        goal
        for goal in goals
        if goal["metric"] == "unresolved_requests"
    )

    assert request_goal["target_value"] == 15

    assert request_goal["improvement_needed"] == 30