from datetime import date, timedelta
from decimal import Decimal

from psycopg.rows import dict_row

import psycopg

from database.connection import get_connection


# ============================================================
# 1. CONFIGURATION
# ============================================================

REFERENCE_DATE = date(2026, 11, 30)

PERIOD_DAYS = 30


# ============================================================
# 2. COMMON DATABASE QUERY FUNCTION
# ============================================================

def execute_query(query, params=None):

    with get_connection() as connection:

        with connection.cursor(
            row_factory=dict_row
        ) as cursor:

            cursor.execute(
                "SET TRANSACTION READ ONLY"
            )

            cursor.execute(query, params)

            results = cursor.fetchall()

            return results


# ============================================================
# 3. MONTHLY BUSINESS PERFORMANCE
# ============================================================

def get_monthly_performance():

    query = """
        SELECT
            period,

            COUNT(DISTINCT customer_id)
                FILTER (
                    WHERE status = 'COMPLETED'
                ) AS active_customers,

            COUNT(*)
                FILTER (
                    WHERE status = 'COMPLETED'
                ) AS completed_services,

            COUNT(*)
                FILTER (
                    WHERE status = 'FAILED'
                ) AS failed_services,

            COALESCE(
                SUM(commission)
                FILTER (
                    WHERE status = 'COMPLETED'
                ),
                0
            ) AS monthly_income

        FROM service_history

        WHERE period IN ('P1', 'P2', 'P3')

        GROUP BY period

        ORDER BY period;
    """

    return execute_query(query)


# ============================================================
# 4. INCOME DECLINE ANALYSIS
# ============================================================

def get_income_analysis():

    performance = get_monthly_performance()

    period_data = {
        row["period"]: row
        for row in performance
    }

    if "P2" not in period_data or "P3" not in period_data:

        raise ValueError(
            "Required historical periods are missing."
        )

    previous_income = period_data["P2"]["monthly_income"]

    current_income = period_data["P3"]["monthly_income"]

    income_difference = (
        previous_income - current_income
    )

    if previous_income > 0:

        decline_percentage = round(
            (
                income_difference / previous_income
            ) * Decimal("100"),
            2
        )

    else:

        decline_percentage = None

    return {
        "previous_income": previous_income,
        "current_income": current_income,
        "income_difference": income_difference,
        "decline_percentage": decline_percentage
    }


# ============================================================
# 5. CUSTOMER ACTIVITY ANALYSIS
# ============================================================

def get_customer_summary(reference_date=REFERENCE_DATE):

    start_date = reference_date - timedelta(
        days=PERIOD_DAYS - 1
    )

    query = """
        WITH active_customers AS (

            SELECT DISTINCT customer_id

            FROM service_history

            WHERE status = 'COMPLETED'

            AND service_date BETWEEN %s AND %s
        )

        SELECT

            COUNT(*) AS total_customers,

            COUNT(a.customer_id) AS active_customers,

            COUNT(*) - COUNT(a.customer_id)
                AS inactive_customers

        FROM customers AS c

        LEFT JOIN active_customers AS a

        ON c.customer_id = a.customer_id;
    """

    results = execute_query(
        query,
        (start_date, reference_date)
    )

    return results[0]


# ============================================================
# 6. CUSTOMER REACTIVATION OPPORTUNITIES
# ============================================================

def get_reactivation_opportunities(
    reference_date=REFERENCE_DATE
):

    start_date = reference_date - timedelta(
        days=PERIOD_DAYS - 1
    )

    query = """
        WITH customer_activity AS (

            SELECT

                c.customer_id,

                c.preferred_language,

                c.followup_consent,

                MAX(h.service_date) AS last_service_date

            FROM customers AS c

            LEFT JOIN service_history AS h

                ON c.customer_id = h.customer_id

                AND h.status = 'COMPLETED'

                AND h.service_date <= %s

            GROUP BY

                c.customer_id,

                c.preferred_language,

                c.followup_consent
        )

        SELECT

            customer_id,

            preferred_language,

            followup_consent,

            last_service_date,

            %s::date - last_service_date
                AS inactive_days,

            CASE

                WHEN followup_consent = 'GRANTED'
                    THEN 'REQUIRES_POLICY_REVIEW'

                WHEN followup_consent = 'DENIED'
                    THEN 'BLOCKED'

                ELSE 'NEEDS_CLARIFICATION'

            END AS review_status

        FROM customer_activity

        WHERE last_service_date IS NOT NULL

        AND last_service_date < %s

        ORDER BY inactive_days DESC, customer_id;
    """

    return execute_query(
        query,
        (
            reference_date,
            reference_date,
            start_date
        )
    )


# ============================================================
# 7. SERVICE PERFORMANCE ANALYSIS
# ============================================================

def get_service_performance(
    reference_date=REFERENCE_DATE
):

    start_date = reference_date - timedelta(
        days=PERIOD_DAYS - 1
    )

    query = """
        SELECT

            s.service_id,

            s.service_name,

            COUNT(h.history_id)
                FILTER (
                    WHERE h.status = 'COMPLETED'
                ) AS completed_services,

            COUNT(h.history_id)
                FILTER (
                    WHERE h.status = 'FAILED'
                ) AS failed_services,

            COALESCE(
                SUM(h.commission)
                FILTER (
                    WHERE h.status = 'COMPLETED'
                ),
                0
            ) AS total_income

        FROM services AS s

        LEFT JOIN service_history AS h

            ON s.service_id = h.service_id

            AND h.service_date BETWEEN %s AND %s

        GROUP BY

            s.service_id,

            s.service_name

        ORDER BY total_income DESC;
    """

    return execute_query(
        query,
        (start_date, reference_date)
    )


# ============================================================
# 8. SERVICE REQUEST ANALYSIS
# ============================================================

def get_request_summary(
    reference_date=REFERENCE_DATE
):

    query = """
        WITH request_snapshot AS (

            SELECT

                request_id,

                due_date,

                status,

                (
                    resolved_date IS NULL

                    OR resolved_date > %s

                ) AS is_open

            FROM service_requests

            WHERE request_date <= %s
        )

        SELECT

            COUNT(*) AS total_requests,

            COUNT(*)
                FILTER (
                    WHERE NOT is_open
                ) AS resolved_requests,

            COUNT(*)
                FILTER (
                    WHERE is_open
                ) AS unresolved_requests,

            COUNT(*)
                FILTER (
                    WHERE is_open
                    AND due_date < %s
                ) AS overdue_requests,

            COUNT(*)
                FILTER (
                    WHERE is_open
                    AND due_date >= %s
                ) AS within_deadline,

            ROUND(

                100.0 *

                COUNT(*) FILTER (
                    WHERE NOT is_open
                )

                / NULLIF(COUNT(*), 0),

                2

            ) AS resolution_rate

        FROM request_snapshot;
    """

    results = execute_query(
        query,
        (
            reference_date,
            reference_date,
            reference_date,
            reference_date
        )
    )

    return results[0]


# ============================================================
# 9. OVERDUE REQUEST PRIORITIZATION
# ============================================================

def get_overdue_requests(
    reference_date=REFERENCE_DATE,
    limit=10
):

    if not isinstance(limit, int) or not 1 <= limit <= 100:

        raise ValueError(
            "Limit must be between 1 and 100."
        )

    query = """
        SELECT

            r.request_id,

            r.customer_id,

            s.service_name,

            r.request_date,

            r.due_date,

            r.status,

            c.followup_consent,

            %s::date - r.due_date
                AS days_overdue

        FROM service_requests AS r

        JOIN customers AS c

            ON r.customer_id = c.customer_id

        JOIN services AS s

            ON r.service_id = s.service_id

        WHERE r.request_date <= %s

        AND (
            r.resolved_date IS NULL

            OR r.resolved_date > %s
        )

        AND r.due_date < %s

        ORDER BY

            CASE
                WHEN r.status = 'ESCALATED' THEN 1
                ELSE 2
            END,

            r.due_date ASC,

            r.request_id ASC

        LIMIT %s;
    """

    return execute_query(
        query,
        (
            reference_date,
            reference_date,
            reference_date,
            reference_date,
            limit
        )
    )


# ============================================================
# 10. BUSINESS GOAL ANALYSIS
# ============================================================

def get_goal_analysis():

    query = """
        SELECT

            goal_id,

            goal_name,

            metric,

            baseline_value,

            target_value,

            comparison,

            unit,

            start_date,

            end_date,

            CASE

                WHEN comparison = '>='

                    THEN GREATEST(
                        target_value - baseline_value,
                        0
                    )

                WHEN comparison = '<='

                    THEN GREATEST(
                        baseline_value - target_value,
                        0
                    )

            END AS improvement_needed

        FROM business_goals

        ORDER BY goal_id;
    """

    return execute_query(query)


# ============================================================
# 11. VALIDATE BASELINE ANALYTICS
# ============================================================

def validate_baseline():

    performance = get_monthly_performance()

    income = get_income_analysis()

    customers = get_customer_summary()

    requests = get_request_summary()

    opportunities = get_reactivation_opportunities()

    services = get_service_performance()

    goals = get_goal_analysis()

    checks = {

        "Three business periods":
            len(performance) == 3,

        "Previous income":
            income["previous_income"] == 21000,

        "Current income":
            income["current_income"] == 17000,

        "Income decline":
            income["decline_percentage"] == Decimal("19.05"),

        "Total customers":
            customers["total_customers"] == 500,

        "Active customers":
            customers["active_customers"] == 350,

        "Inactive customers":
            customers["inactive_customers"] == 150,

        "Total requests":
            requests["total_requests"] == 100,

        "Unresolved requests":
            requests["unresolved_requests"] == 45,

        "Overdue requests":
            requests["overdue_requests"] == 30,

        "Resolution rate":
            requests["resolution_rate"] == 55,

        "Previously active reactivation candidates":
            len(opportunities) == 130,

        "Service income reconciliation":
            sum(
                row["total_income"]
                for row in services
            ) == income["current_income"],

        "Business goals":
            len(goals) == 3
    }

    print("\nBASELINE VALIDATION\n")

    failed_checks = []

    for check_name, passed in checks.items():

        if passed:

            print(f"[PASS] {check_name}")

        else:

            print(f"[FAIL] {check_name}")

            failed_checks.append(check_name)

    if failed_checks:

        raise ValueError(
            f"Failed checks: {failed_checks}"
        )

    print("\nAll baseline analytics checks passed.")


# ============================================================
# 12. DISPLAY COMPLETE BUSINESS REPORT
# ============================================================

def display_business_report():

    performance = get_monthly_performance()

    income = get_income_analysis()

    customers = get_customer_summary()

    opportunities = get_reactivation_opportunities()

    services = get_service_performance()

    requests = get_request_summary()

    overdue = get_overdue_requests(limit=5)

    goals = get_goal_analysis()

    print("\n" + "=" * 65)

    print("CSP SAATHI - BUSINESS ANALYTICS REPORT")

    print("=" * 65)

    print("\n1. HISTORICAL BUSINESS PERFORMANCE\n")

    for row in performance:

        print(
            f"{row['period']} | "
            f"Active: {row['active_customers']} | "
            f"Completed: {row['completed_services']} | "
            f"Failed: {row['failed_services']} | "
            f"Income: INR {row['monthly_income']}"
        )

    print("\n2. INCOME ANALYSIS\n")

    print(
        f"Previous Income: INR "
        f"{income['previous_income']}"
    )

    print(
        f"Current Income: INR "
        f"{income['current_income']}"
    )

    print(
        f"Income Difference: INR "
        f"{income['income_difference']}"
    )

    print(
        f"Income Decline: "
        f"{income['decline_percentage']}%"
    )

    print("\n3. CUSTOMER ANALYSIS\n")

    for key, value in customers.items():

        print(f"{key}: {value}")

    print("\n4. REACTIVATION ANALYSIS\n")

    eligible_for_review = sum(
        row["review_status"] == "REQUIRES_POLICY_REVIEW"
        for row in opportunities
    )

    blocked = sum(
        row["review_status"] == "BLOCKED"
        for row in opportunities
    )

    clarification = sum(
        row["review_status"] == "NEEDS_CLARIFICATION"
        for row in opportunities
    )

    print(
        f"Previously active candidates: "
        f"{len(opportunities)}"
    )

    print(f"Requires policy review: {eligible_for_review}")

    print(f"Blocked consent: {blocked}")

    print(f"Needs clarification: {clarification}")

    print("\n5. SERVICE PERFORMANCE\n")

    for row in services:

        print(
            f"{row['service_name']} | "
            f"Completed: {row['completed_services']} | "
            f"Income: INR {row['total_income']}"
        )

    print("\n6. REQUEST ANALYSIS\n")

    for key, value in requests.items():

        print(f"{key}: {value}")

    print("\n7. TOP FIVE OVERDUE REQUESTS\n")

    for row in overdue:

        print(
            f"{row['request_id']} | "
            f"{row['service_name']} | "
            f"{row['status']} | "
            f"Overdue: {row['days_overdue']} days"
        )

    print("\n8. BUSINESS GOALS\n")

    for goal in goals:

        print(
            f"{goal['goal_name']} | "
            f"Baseline: {goal['baseline_value']} | "
            f"Target: {goal['target_value']} | "
            f"Gap: {goal['improvement_needed']}"
        )

    print("\n" + "=" * 65)


# ============================================================
# 13. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    try:

        display_business_report()

        validate_baseline()

    except (ValueError, psycopg.Error) as error:

        print(f"\nAnalytics Error: {error}")

        raise SystemExit(1)