from importlib import import_module
import logging
import sys

from mcp.server.fastmcp import FastMCP

from tools import business_tools



# ============================================================
# 1. LOGGING CONFIGURATION
# ============================================================

logging.basicConfig(

    level=logging.INFO,

    format="%(asctime)s | %(levelname)s | %(message)s",

    stream=sys.stderr

)


logger = logging.getLogger(__name__)


# ============================================================
# 2. INITIALIZE MCP SERVER
# ============================================================

mcp = FastMCP(

    name="CSP Saathi",

    instructions=(
        "Read-only tools for synthetic CSP business analysis. "
        "Use these tools to inspect business metrics, customer "
        "activity, service requests, consent and policy context. "
        "Retrieved information does not grant action permission. "
        "Real customer communication and financial transactions "
        "are prohibited."
    )

)


# ============================================================
# 3. REGISTER ALLOWED BUSINESS TOOLS
# ============================================================

ALLOWED_TOOLS = (

    business_tools.get_income_summary,

    business_tools.get_customer_summary,

    business_tools.get_service_performance,

    business_tools.get_request_summary,

    business_tools.get_business_goals,

    business_tools.get_overdue_requests,

    business_tools.get_reactivation_candidates,

    business_tools.check_customer_consent,

    business_tools.get_policy_context,

)


for tool_function in ALLOWED_TOOLS:

    mcp.tool()(tool_function)


# ============================================================
# 4. START MCP SERVER
# ============================================================

def run_server():

    """
    Start the CSP Saathi MCP server using STDIO transport.
    """

    logger.info("Starting CSP Saathi MCP server")

    logger.info(
        "Registered business tools: %d",
        len(ALLOWED_TOOLS)
    )

    # On Windows, load native extensions before the stdio reader starts.
    # This only imports modules. It does not download a model or rebuild the index.
    for module in ("numpy", "onnxruntime", "tokenizers", "retrieval.source_validator"):
        logger.info("Loading %s", module)
        import_module(module)

    logger.info("Policy imports complete. Starting MCP stdio.")
    mcp.run(
        transport="stdio"
    )


# ============================================================
# 5. MAIN EXECUTION
# ============================================================


if __name__ == "__main__":
    run_server()
