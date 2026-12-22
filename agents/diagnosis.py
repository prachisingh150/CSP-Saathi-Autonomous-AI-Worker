import asyncio
from decimal import Decimal

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from agents.state import AgentState, create_initial_state
from tools.mcp_client import MCP_TIMEOUT, execute_tool, get_server_parameters


async def diagnose(state: AgentState) -> dict:
    if state["status"] != "INITIALIZED":
        raise ValueError("Start diagnosis with a fresh state.")

    async with stdio_client(get_server_parameters()) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=MCP_TIMEOUT) as session:
            await session.initialize()
            income = await execute_tool(session, "get_income_summary")
            customers = await execute_tool(session, "get_customer_summary")
            requests = await execute_tool(session, "get_request_summary")

            goals = await execute_tool(session, "get_business_goals")
            if isinstance(goals, dict):
                goals = goals["result"]
            if not isinstance(goals, list) or not goals:
                raise ValueError("Expected a non-empty list of business goals.")

    problems = []
    decline = income["decline_percentage"]
    if decline is not None and Decimal(str(decline)) > 0:
        problems.append(f"Income declined by {decline}%.")

    inactive = customers["inactive_customers"]
    if inactive > 0:
        problems.append(f"{inactive} customers are inactive.")

    overdue = requests["overdue_requests"]
    if overdue > 0:
        problems.append(f"{overdue} service requests are overdue.")

    return {
        "business_goals": goals,
        "income_summary": income,
        "customer_summary": customers,
        "request_summary": requests,
        "identified_problems": problems,
        "status": "PLANNING",
    }


if __name__ == "__main__":
    state = create_initial_state("Review income, customer activity and requests.")
    state.update(asyncio.run(diagnose(state)))
    for problem in state["identified_problems"]:
        print("-", problem)
    print("Next status:", state["status"])
