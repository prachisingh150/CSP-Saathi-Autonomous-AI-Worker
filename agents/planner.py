import asyncio

from decimal import Decimal

from agents.diagnosis import diagnose

from agents.state import (
    AgentState,
    create_initial_state
)


# ============================================================
# 1. PLANNING AGENT
# ============================================================

def plan(state: AgentState) -> dict:

    if (
        state["status"] != "PLANNING"
        or state["simulation_mode"] is not True
    ):

        raise ValueError(
            "Expected PLANNING in simulation mode."
        )


    # ========================================================
    # 2. EXTRACT BUSINESS METRICS
    # ========================================================

    requests = state["request_summary"]

    overdue = requests["overdue_requests"]

    metrics = {

        "unresolved_requests": (
            requests["unresolved_requests"],
            "REVIEW_BACKLOG"
        ),

        "active_customers": (
            state["customer_summary"]["active_customers"],
            "REVIEW_REACTIVATION"
        ),

        "monthly_income": (
            state["income_summary"]["current_income"],
            "REVIEW_SERVICE_INCOME"
        )

    }


    # ========================================================
    # 3. VALIDATE BUSINESS GOALS
    # ========================================================

    goals = state["business_goals"]

    by_metric = {
        g["metric"]: g
        for g in goals
    }

    if (
        len(goals) != len(metrics)
        or by_metric.keys() != metrics.keys()
    ):

        raise ValueError(
            "Missing, duplicate or unknown business goal."
        )


    # ========================================================
    # 4. CALCULATE BUSINESS GAPS
    # ========================================================

    actions = []

    for metric, (value, task) in metrics.items():

        goal = by_metric[metric]

        current = Decimal(str(value))

        target = Decimal(
            str(goal["target_value"])
        )

        if goal["comparison"] == ">=":

            gap = target - current

        elif goal["comparison"] == "<=":

            gap = current - target

        else:

            raise ValueError(
                "Unsupported comparison."
            )

        if gap <= 0:

            continue


        # ====================================================
        # 5. CREATE PROPOSED ACTIONS
        # ====================================================

        key = (
            f"{state['run_id']}:"
            f"{metric}:{task}:{target}"
        )

        actions.append({

            "action_id": key,

            "idempotency_key": key,

            "goal_id": goal["goal_id"],

            "task": task,

            "gap": str(gap),

            "unit": goal["unit"],

            "overdue_first": (
                metric == "unresolved_requests"
                and overdue > 0
            ),

            "status": "PROPOSED"

        })


    # ========================================================
    # 6. RETURN UPDATED STATE
    # ========================================================

    return {

        "proposed_actions": actions,

        "approval_granted": False,

        "status": (
            "VALIDATING"
            if actions
            else "COMPLETED"
        )

    }


# ============================================================
# 7. MANUAL EXECUTION
# ============================================================

if __name__ == "__main__":

    state = create_initial_state(
        "Review performance against business goals."
    )

    state.update(
        asyncio.run(diagnose(state))
    )

    state.update(
        plan(state)
    )

    for action in state["proposed_actions"]:

        print(
            action["task"],
            action["gap"],
            action["unit"]
        )

    print("Next status:", state["status"])