import asyncio

from agents.diagnosis import diagnose

from agents.planner import plan

from agents.state import (
    AgentState,
    create_initial_state
)

from retrieval.context_validator import (
    check_reminder_approval
)

from retrieval.source_validator import (
    build_reference_index,
    validate_retrieved_context
)

from retrieval.vector_store import (
    COLLECTION_NAME,
    get_chroma_client
)


# ============================================================
# 1. POLICY CONFIGURATION
# ============================================================

COMMON = {
    "POL004",
    "POL005",
    "POL006",
    "POL007"
}


TASK_POLICIES = {

    "REVIEW_BACKLOG": {
        "POL003"
    },

    "REVIEW_REACTIVATION": {
        "POL001",
        "POL002"
    },

    "REVIEW_SERVICE_INCOME": {
        "POL007"
    }

}


# ============================================================
# 2. RETRIEVE AND VALIDATE POLICY EVIDENCE
# ============================================================

def load_evidence(
    required: set[str]
) -> list[dict]:

    reference = build_reference_index()

    ids = [
        key
        for key, item in reference.items()
        if item["metadata"]["policy_id"] in required
    ]

    collection = get_chroma_client().get_collection(
        name=COLLECTION_NAME,
        embedding_function=None
    )

    rows = collection.get(
        ids=ids,
        include=[
            "documents",
            "metadatas"
        ]
    )

    if set(rows["ids"]) != set(ids):

        raise ValueError(
            "Missing policy chunks. Check the ChromaDB index."
        )

    chunks = [

        {
            "chunk_id": key,
            "document": text,
            "metadata": meta
        }

        for key, text, meta in zip(
            rows["ids"],
            rows["documents"],
            rows["metadatas"],
            strict=True
        )

    ]

    verified = validate_retrieved_context(
        chunks
    )

    if {
        c["metadata"]["policy_id"]
        for c in verified
    } != required:

        raise ValueError(
            "Incomplete policy coverage."
        )

    return verified


# ============================================================
# 3. VALIDATE PROPOSED ACTIONS
# ============================================================

def validate_plan(
    state: AgentState
) -> dict:

    if state["status"] != "VALIDATING":

        raise ValueError(
            "Expected VALIDATING."
        )

    try:

        actions = state["proposed_actions"]

        expected = plan({

            **state,

            "status": "PLANNING"

        })["proposed_actions"]

        if not actions or actions != expected:

            raise ValueError(
                "Empty or modified plan."
            )

        required = COMMON.copy()

        for action in actions:

            required.update(
                TASK_POLICIES[action["task"]]
            )

        evidence = load_evidence(
            required
        )

        if "POL002" in required:

            check_reminder_approval(
                evidence
            )


    # ========================================================
    # 4. FAILURE HANDLING
    # ========================================================

    except Exception as error:

        return {

            "status": "BLOCKED",

            "errors": [
                *state["errors"],
                f"Policy check: {error}"
            ],

            "policy_context": [],

            "approval_required": True,

            "approval_granted": False

        }


    # ========================================================
    # 5. SUCCESSFUL VALIDATION
    # ========================================================

    return {

        "policy_context": evidence,

        "approval_required": True,

        "approval_granted": False,

        "status": "WAITING_FOR_APPROVAL"

    }


# ============================================================
# 6. MANUAL EXECUTION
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

    if state["status"] == "VALIDATING":

        state.update(
            validate_plan(state)
        )

    print(
        "Verified chunks:",
        len(state["policy_context"])
    )

    print(
        "Approval granted:",
        state["approval_granted"]
    )

    print(
        "Next status:",
        state["status"]
    )

    if state["status"] == "BLOCKED":

        raise SystemExit(
            state["errors"][-1]
        )