import asyncio
from datetime import timedelta
import json
import sys

from pathlib import Path

from mcp import (
    ClientSession,
    StdioServerParameters
)

from mcp.client.stdio import stdio_client


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

MCP_TIMEOUT = timedelta(seconds=60)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


EXPECTED_TOOLS = {

    "get_income_summary",

    "get_customer_summary",

    "get_service_performance",

    "get_request_summary",

    "get_business_goals",

    "get_overdue_requests",

    "get_reactivation_candidates",

    "check_customer_consent",

    "get_policy_context"

}


# ============================================================
# 2. MCP SERVER CONFIGURATION
# ============================================================

def get_server_parameters():

    """
    Configure the local MCP server subprocess.
    """

    return StdioServerParameters(

        command=sys.executable,

        args=[
            "-m",
            "tools.mcp_server"
        ],

        cwd=str(PROJECT_ROOT)

    )


# ============================================================
# 3. TOOL DISCOVERY
# ============================================================

async def discover_tools(session):

    """
    Discover and validate registered MCP tools.
    """

    response = await session.list_tools()

    available_tools = {

        tool.name

        for tool in response.tools

    }

    missing_tools = EXPECTED_TOOLS - available_tools

    unexpected_tools = available_tools - EXPECTED_TOOLS

    if missing_tools or unexpected_tools:

        raise RuntimeError(

            f"Tool registration mismatch. "

            f"Missing: {sorted(missing_tools)}. "

            f"Unexpected: {sorted(unexpected_tools)}"

        )

    print("\nAVAILABLE MCP TOOLS")

    print("-" * 65)

    for index, tool in enumerate(response.tools, start=1):

        print(f"{index}. {tool.name}")

    print(f"\nTotal tools: {len(available_tools)}")

    print("[PASS] Tool discovery successful.")

    return available_tools


# ============================================================
# 4. MCP TOOL EXECUTION
# ============================================================

async def execute_tool(
    session,
    tool_name: str,
    arguments: dict | None = None
):

    """
    Execute an allowed MCP tool and return its result.
    """

    if tool_name not in EXPECTED_TOOLS:

        raise ValueError(
            f"Tool is not allowed: {tool_name}"
        )

    if arguments is None:

        arguments = {}

    if not isinstance(arguments, dict):

        raise ValueError(
            "Tool arguments must be a dictionary."
        )

    print(f"[MCP] Calling {tool_name}", file=sys.stderr, flush=True)
    response = await session.call_tool(
    tool_name,
    arguments=arguments
)

    print(f"[MCP] Response received for {tool_name}", file=sys.stderr, flush=True)
    if response.isError:

        raise RuntimeError(
            f"MCP tool execution failed: {tool_name}"
        )

    if response.structuredContent is not None:

        return response.structuredContent

    if not response.content:

        raise RuntimeError(
            f"Empty MCP response: {tool_name}"
        )

    output = []

    for item in response.content:

        if item.type != "text":

            raise RuntimeError(
                f"Unexpected response type: {item.type}"
            )

        output.append(
            json.loads(item.text)
        )

    if len(output) == 1:

        return output[0]

    return output


# ============================================================
# 5. MCP CLIENT EXECUTION
# ============================================================

async def run_client():

    """
    Start the MCP client and verify business tool execution.
    """

    print("=" * 65)

    print("CSP SAATHI - MCP CLIENT")

    print("=" * 65)

    server_parameters = get_server_parameters()

    async with stdio_client(
        server_parameters
    ) as (read, write):

        async with ClientSession(
            read,
            write,
            read_timeout_seconds=MCP_TIMEOUT
        ) as session:

            await session.initialize()

            print("\n[PASS] MCP connection initialized.")

            await discover_tools(session)

            print("\n1. INCOME SUMMARY")

            income = await execute_tool(

                session,

                "get_income_summary"

            )

            print(json.dumps(income, indent=2))

            print("\n2. CUSTOMER SUMMARY")

            customers = await execute_tool(

                session,

                "get_customer_summary"

            )

            print(json.dumps(customers, indent=2))

            print("\n3. SERVICE REQUEST SUMMARY")

            requests = await execute_tool(

                session,

                "get_request_summary"

            )

            print(json.dumps(requests, indent=2))

            print("\n4. CUSTOMER CONSENT")

            consent = await execute_tool(

                session,

                "check_customer_consent",

                {
                    "customer_id": "CUST0405"
                }

            )

            print(json.dumps(consent, indent=2))

            print("\n5. REACTIVATION CANDIDATES")

            candidates = await execute_tool(

                session,

                "get_reactivation_candidates",

                {
                    "limit": 2
                }

            )

            print(json.dumps(candidates, indent=2))

    print("\n" + "=" * 65)

    print("[PASS] MCP client execution successful.")

    print("[PASS] MCP session closed.")

    print("=" * 65)


# ============================================================
# 6. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    try:

        asyncio.run(run_client())

    except KeyboardInterrupt:

        print("\nMCP client stopped.")

    except Exception as error:

        print(f"\n[FAILED] MCP client error: {error}")

        raise