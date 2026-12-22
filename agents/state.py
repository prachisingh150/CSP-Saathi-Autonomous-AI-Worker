from typing import TypedDict, Literal, Any
from uuid import uuid4


# ============================================================
# 1. WORKFLOW STATUS
# ============================================================

WorkflowStatus = Literal[
    "INITIALIZED",
    "DIAGNOSING",
    "PLANNING",
    "VALIDATING",
    "WAITING_FOR_APPROVAL",
    "EXECUTING",
    "EVALUATING",
    "COMPLETED",
    "BLOCKED",
    "FAILED"
]


# ============================================================
# 2. SHARED AGENT STATE
# ============================================================

class AgentState(TypedDict):

    run_id: str

    business_goal: str

    status: WorkflowStatus

    simulation_mode: bool

    income_summary: dict[str, Any]

    customer_summary: dict[str, Any]

    request_summary: dict[str, Any]

    service_performance: list[dict[str, Any]]

    business_goals: list[dict[str, Any]]

    identified_problems: list[str]

    proposed_actions: list[dict[str, Any]]

    policy_context: list[dict[str, Any]]

    approval_required: bool

    approval_granted: bool

    execution_results: list[dict[str, Any]]

    evaluation_results: dict[str, Any]

    errors: list[str]

    retry_count: int

    execution_trace: list[dict[str, Any]]


# ============================================================
# 3. INITIAL STATE CREATION
# ============================================================

def create_initial_state(
    business_goal: str
) -> AgentState:

    if not isinstance(business_goal, str):

        raise ValueError(
            "Business goal must be a string."
        )

    if not business_goal.strip():

        raise ValueError(
            "Business goal cannot be empty."
        )

    return {

        "run_id": str(uuid4()),

        "business_goal": business_goal.strip(),

        "status": "INITIALIZED",

        "simulation_mode": True,

        "income_summary": {},

        "customer_summary": {},

        "request_summary": {},

        "service_performance": [],

        "business_goals": [],

        "identified_problems": [],

        "proposed_actions": [],

        "policy_context": [],

        "approval_required": True,

        "approval_granted": False,

        "execution_results": [],

        "evaluation_results": {},

        "errors": [],

        "retry_count": 0,

        "execution_trace": []

    }


# ============================================================
# 4. MANUAL STATE VERIFICATION
# ============================================================

if __name__ == "__main__":

    import json

    state = create_initial_state(
        business_goal=(
            "Analyse business performance and identify "
            "safe opportunities to improve CSP income, "
            "customer activity and service resolution."
        )
    )

    print("=" * 65)

    print("CSP SAATHI - AGENT STATE")

    print("=" * 65)

    print(
        json.dumps(
            state,
            indent=4,
            allow_nan=False
        )
    )

    print("\n[PASS] Initial agent state created.")