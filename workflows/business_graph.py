from langgraph.graph import (
    END,
    START,
    StateGraph
)

from agents.state import AgentState

from agents.diagnosis import diagnose

from agents.planner import plan

from agents.policy_agent import validate_plan


# ============================================================
# 1. CONDITIONAL ROUTING
# ============================================================

def after_plan(state: AgentState) -> str:

    return state["status"]


# ============================================================
# 2. INITIALIZE LANGGRAPH
# ============================================================

builder = StateGraph(AgentState)


# ============================================================
# 3. REGISTER AGENT NODES
# ============================================================

builder.add_node(
    "diagnosis",
    diagnose
)

builder.add_node(
    "planning",
    plan
)

builder.add_node(
    "policy_check",
    validate_plan
)


# ============================================================
# 4. DEFINE WORKFLOW CONNECTIONS
# ============================================================

builder.add_edge(
    START,
    "diagnosis"
)

builder.add_edge(
    "diagnosis",
    "planning"
)


# ============================================================
# 5. DEFINE CONDITIONAL CONNECTIONS
# ============================================================

builder.add_conditional_edges(

    "planning",

    after_plan,

    {

        "VALIDATING": "policy_check",

        "COMPLETED": END

    }

)


# ============================================================
# 6. DEFINE FINAL NODE
# ============================================================

builder.add_edge(
    "policy_check",
    END
)


# ============================================================
# 7. COMPILE WORKFLOW
# ============================================================

business_graph = builder.compile()


# ============================================================
# 8. DISPLAY WORKFLOW STRUCTURE
# ============================================================

if __name__ == "__main__":

    print(
        business_graph.get_graph().draw_mermaid()
    )