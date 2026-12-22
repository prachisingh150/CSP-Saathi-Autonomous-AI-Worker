import pytest

from agents import policy_agent as agent


# ============================================================
# 1. CREATE SAMPLE BUSINESS STATE
# ============================================================

@pytest.fixture
def state():

    s = agent.create_initial_state(
        "Review business goals"
    )

    s.update(

        status="PLANNING",

        income_summary={
            "current_income": "17000"
        },

        customer_summary={
            "active_customers": 350
        },

        request_summary={
            "unresolved_requests": 45,
            "overdue_requests": 30
        },

        business_goals=[

            {
                "metric": metric,
                "goal_id": metric,
                "target_value": value,
                "comparison": op,
                "unit": unit
            }

            for metric, value, op, unit in [

                (
                    "monthly_income",
                    19550,
                    ">=",
                    "INR"
                ),

                (
                    "active_customers",
                    400,
                    ">=",
                    "COUNT"
                ),

                (
                    "unresolved_requests",
                    15,
                    "<=",
                    "COUNT"
                )

            ]

        ]

    )

    s.update(
        agent.plan(s)
    )

    return s


# ============================================================
# 2. TEST VALID BUSINESS PLAN
# ============================================================

def test_valid_plan_still_needs_review(state):

    result = agent.validate_plan(state)

    assert result["status"] == "WAITING_FOR_APPROVAL"

    assert result["approval_granted"] is False

    assert result["policy_context"]


# ============================================================
# 3. TEST MODIFIED BUSINESS PLAN
# ============================================================

def test_changed_plan_is_blocked(state):

    state["proposed_actions"][0]["task"] = (
        "SEND_MESSAGE"
    )

    assert (
        agent.validate_plan(state)["status"]
        == "BLOCKED"
    )


# ============================================================
# 4. TEST LIVE MODE BLOCKING
# ============================================================

def test_live_mode_is_blocked(state):

    state["simulation_mode"] = False

    assert (
        agent.validate_plan(state)["status"]
        == "BLOCKED"
    )


# ============================================================
# 5. TEST MISSING AND MODIFIED POLICY EVIDENCE
# ============================================================

@pytest.mark.parametrize(
    "damage",
    ["missing", "modified"]
)

def test_bad_evidence_blocks(
    state,
    monkeypatch,
    damage
):

    collection = (
        agent.get_chroma_client().get_collection(
            name=agent.COLLECTION_NAME,
            embedding_function=None
        )
    )

    rows = collection.get(
        include=[
            "documents",
            "metadatas"
        ]
    )

    if damage == "missing":

        rows["ids"].pop()

    else:

        rows["documents"][0] = "changed"

    monkeypatch.setattr(
        type(collection),
        "get",
        lambda *args, **kwargs: rows
    )

    result = agent.validate_plan(state)

    assert result["status"] == "BLOCKED"

    assert not result["policy_context"]

    assert result["approval_granted"] is False

    assert (

        "Missing policy chunks"

        if damage == "missing"

        else "Document content mismatch"

    ) in result["errors"][-1]