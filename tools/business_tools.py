import json

from datetime import date

from decimal import Decimal

from database import analytics as db


# ============================================================
# 1. JSON SERIALIZATION
# ============================================================

def _format(value):

    """
    Convert unsupported Python data types into JSON-safe values.
    """

    if isinstance(value, Decimal):

        return str(value)

    if isinstance(value, date):

        return value.isoformat()

    raise TypeError(
        f"Unsupported type: {type(value).__name__}"
    )


def _json_ready(data):

    """
    Convert database results into JSON-compatible structures.
    """

    return json.loads(
        json.dumps(
            data,
            default=_format,
            allow_nan=False
        )
    )


# ============================================================
# 2. INPUT VALIDATION
# ============================================================

def _check_limit(limit):

    """
    Validate the maximum number of requested records.
    """

    if type(limit) is not int or not 1 <= limit <= 100:

        raise ValueError(
            "Limit must be an integer from 1 to 100."
        )


# ============================================================
# 3. INCOME SUMMARY TOOL
# ============================================================

def get_income_summary() -> dict:

    """
    Retrieve previous income, current income
    and percentage decline.
    """

    return _json_ready(
        db.get_income_analysis()
    )


# ============================================================
# 4. CUSTOMER SUMMARY TOOL
# ============================================================

def get_customer_summary() -> dict:

    """
    Retrieve total, active and inactive customer counts.
    """

    return db.get_customer_summary()


# ============================================================
# 5. SERVICE PERFORMANCE TOOL
# ============================================================

def get_service_performance() -> list[dict]:

    """
    Retrieve service-level income and transaction statistics.
    """

    return _json_ready(
        db.get_service_performance()
    )


# ============================================================
# 6. SERVICE REQUEST SUMMARY TOOL
# ============================================================

def get_request_summary() -> dict:

    """
    Retrieve service request resolution and overdue statistics.
    """

    return _json_ready(
        db.get_request_summary()
    )


# ============================================================
# 7. BUSINESS GOALS TOOL
# ============================================================

def get_business_goals() -> list[dict]:

    """
    Retrieve configured business goals and baseline gaps.
    """

    return _json_ready(
        db.get_goal_analysis()
    )


# ============================================================
# 8. OVERDUE REQUESTS TOOL
# ============================================================

def get_overdue_requests(
    limit: int = 10
) -> list[dict]:

    """
    Retrieve prioritized overdue service requests.
    """

    _check_limit(limit)

    return _json_ready(
        db.get_overdue_requests(limit=limit)
    )


# ============================================================
# 9. REACTIVATION CANDIDATES TOOL
# ============================================================

def get_reactivation_candidates(
    limit: int = 10
) -> dict:

    """
    Retrieve previously active customers with granted consent
    for further policy review.
    """

    _check_limit(limit)

    rows = db.get_reactivation_opportunities()

    review = [

        row

        for row in rows

        if row["followup_consent"] == "GRANTED"

    ]

    return {

        "total_before_consent": len(rows),

        "requires_policy_review": len(review),

        "candidates": _json_ready(review[:limit])

    }


# ============================================================
# 10. CUSTOMER CONSENT TOOL
# ============================================================

def check_customer_consent(
    customer_id: str
) -> dict:

    """
    Read the current customer consent status.

    This function does not authorize an action.
    """

    if (
        not isinstance(customer_id, str)
        or not 1 <= len(customer_id.strip()) <= 20
    ):

        raise ValueError(
            "Invalid customer ID."
        )

    rows = db.execute_query(

        """
        SELECT followup_consent
        FROM customers
        WHERE customer_id = %s
        """,

        (customer_id.strip(),)

    )

    consent = (
        rows[0]["followup_consent"]
        if rows
        else "NOT_FOUND"
    )

    return {

        "consent": consent,

        "requires_block": consent != "GRANTED"

    }


# ============================================================
# 11. POLICY RETRIEVAL TOOL
# ============================================================

def get_policy_context(
    query: str,
    top_k: int = 5
) -> list[dict]:

    """
    Retrieve source-validated policy context.

    This function does not grant execution permission.
    """

    from retrieval.source_validator import (
        retrieve_validated_context
    )

    return retrieve_validated_context(
        query=query,
        top_k=top_k
    )


# ============================================================
# 12. MANUAL BUSINESS TOOL VERIFICATION
# ============================================================

if __name__ == "__main__":

    report = {

        "baseline_date": db.REFERENCE_DATE.isoformat(),

        "income": get_income_summary(),

        "customers": get_customer_summary(),

        "requests": get_request_summary(),

        "services": len(get_service_performance()),

        "goals": len(get_business_goals()),

        "overdue_returned": len(
            get_overdue_requests(limit=100)
        ),

        "reactivation": get_reactivation_candidates(
            limit=1
        )

    }

    print(
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        )
    )