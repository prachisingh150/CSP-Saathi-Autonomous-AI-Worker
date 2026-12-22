"""
CSP SAATHI - BUSINESS EVALUATION AGENT

Responsibilities:
- Measure current business performance
- Compare business metrics against targets
- Calculate remaining business gaps
- Calculate monthly income growth
- Validate business metric values
- Report measurable goal achievement
"""


# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

import asyncio

import json

from decimal import Decimal, InvalidOperation

from agents.diagnosis import diagnose

from agents.state import create_initial_state


# ============================================================
# 2. VALIDATE NUMERIC VALUES
# ============================================================

def number(value):

    try:

        n = Decimal(str(value))

    except InvalidOperation as error:

        raise ValueError(

            "Invalid metric value."

        ) from error

    if not n.is_finite() or n < 0:

        raise ValueError(

            "Expected a finite non-negative value."

        )

    return n


# ============================================================
# 3. EVALUATE BUSINESS PERFORMANCE
# ============================================================

def evaluate(state):

    metrics = {

        "monthly_income": (

            state["income_summary"]["current_income"],

            ">=",

            "INR"

        ),

        "active_customers": (

            state["customer_summary"]["active_customers"],

            ">=",

            "COUNT"

        ),

        "unresolved_requests": (

            state["request_summary"]["unresolved_requests"],

            "<=",

            "COUNT"

        ),

    }


    # ========================================================
    # 4. VALIDATE BUSINESS GOALS
    # ========================================================

    goals = state["business_goals"]

    if (

        len(goals) != 3

        or {g["metric"] for g in goals} != set(metrics)

    ):

        raise ValueError(

            "Missing, duplicate or unknown goal."

        )


    # ========================================================
    # 5. INITIALIZE EVALUATION RESULTS
    # ========================================================

    results = {}

    for goal in goals:

        name = goal["metric"]

        value, op, unit = metrics[name]


        # ====================================================
        # 6. VERIFY COMPARISON AND UNIT
        # ====================================================

        if (

            goal["comparison"],

            goal["unit"]

        ) != (op, unit):

            raise ValueError(

                f"Wrong comparison or unit for {name}."

            )


        # ====================================================
        # 7. EXTRACT NUMERICAL VALUES
        # ====================================================

        baseline = number(
            goal["baseline_value"]
        )

        current = number(value)

        target = number(
            goal["target_value"]
        )


        # ====================================================
        # 8. VALIDATE COUNT VALUES
        # ====================================================

        if unit == "COUNT" and any(

            n % 1

            for n in (

                baseline,

                current,

                target

            )

        ):

            raise ValueError(

                "Counts must be whole numbers."

            )


        # ====================================================
        # 9. CALCULATE BUSINESS GAP
        # ====================================================

        gap = (

            target - current

            if op == ">="

            else current - target

        )


        # ====================================================
        # 10. STORE METRIC EVALUATION
        # ====================================================

        results[name] = {

            "baseline": str(baseline),

            "current": str(current),

            "target": str(target),

            "unit": unit,

            "gap": str(max(0, gap)),

            "met": gap <= 0

        }


        # ====================================================
        # 11. CALCULATE MONTHLY INCOME GROWTH
        # ====================================================

        if name == "monthly_income":

            growth = (

                (current - baseline) * 100 / baseline

                if baseline

                else None

            )

            results[name]["growth_pct"] = (

                f"{growth:.2f}"

                if growth is not None

                else None

            )


    # ========================================================
    # 12. RETURN EVALUATION REPORT
    # ========================================================

    return {

        "evaluation_results": {

            "metrics": results,

            "targets_met": sum(

                item["met"]

                for item in results.values()

            ),

            "business_impact": "NOT_MEASURED"

        }

    }


# ============================================================
# 13. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    state = create_initial_state(

        "Measure business goal progress."

    )

    state.update(

        asyncio.run(

            diagnose(state)

        )

    )

    print(

        json.dumps(

            evaluate(state),

            indent=2

        )

    )