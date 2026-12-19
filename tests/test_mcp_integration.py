from decimal import Decimal

import pytest

from mcp import ClientSession

from mcp.client.stdio import stdio_client

from tools.mcp_client import (
    EXPECTED_TOOLS,
    MCP_TIMEOUT,
    get_server_parameters,
    discover_tools,
    execute_tool
)


# ============================================================
# 1. ASYNCHRONOUS TEST CONFIGURATION
# ============================================================

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend():

    return "asyncio"


# ============================================================
# 2. MCP SESSION FIXTURE
# ============================================================

@pytest.fixture(scope="module")
async def mcp_session(anyio_backend):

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

            yield session


# ============================================================
# 3. RESPONSE NORMALIZATION
# ============================================================

def unwrap_result(result):

    if (
        isinstance(result, dict)
        and set(result) == {"result"}
    ):

        return result["result"]

    return result


# ============================================================
# 4. TOOL DISCOVERY TEST
# ============================================================

async def test_mcp_tool_discovery(mcp_session):

    available = await discover_tools(
        mcp_session
    )

    assert available == EXPECTED_TOOLS

    assert len(available) == 9


# ============================================================
# 5. INCOME SUMMARY TEST
# ============================================================

async def test_mcp_income_summary(mcp_session):

    result = await execute_tool(
        mcp_session,
        "get_income_summary"
    )

    result = unwrap_result(result)

    assert Decimal(result["previous_income"]) == Decimal("21000")

    assert Decimal(result["current_income"]) == Decimal("17000")

    assert Decimal(result["decline_percentage"]) == Decimal("19.05")


# ============================================================
# 6. CUSTOMER SUMMARY TEST
# ============================================================

async def test_mcp_customer_summary(mcp_session):

    result = await execute_tool(
        mcp_session,
        "get_customer_summary"
    )

    result = unwrap_result(result)

    assert result["total_customers"] == 500

    assert result["active_customers"] == 350

    assert result["inactive_customers"] == 150


# ============================================================
# 7. SERVICE PERFORMANCE TEST
# ============================================================

async def test_mcp_service_performance(mcp_session):

    result = await execute_tool(
        mcp_session,
        "get_service_performance"
    )

    services = unwrap_result(result)

    assert len(services) == 5

    total_income = sum(

        Decimal(service["total_income"])

        for service in services

    )

    assert total_income == Decimal("17000")


# ============================================================
# 8. SERVICE REQUEST SUMMARY TEST
# ============================================================

async def test_mcp_request_summary(mcp_session):

    result = await execute_tool(
        mcp_session,
        "get_request_summary"
    )

    result = unwrap_result(result)

    assert result["total_requests"] == 100

    assert result["unresolved_requests"] == 45

    assert result["overdue_requests"] == 30


# ============================================================
# 9. BUSINESS GOALS TEST
# ============================================================

async def test_mcp_business_goals(mcp_session):

    result = await execute_tool(
        mcp_session,
        "get_business_goals"
    )

    goals = unwrap_result(result)

    assert len(goals) == 3

    for goal in goals:

        assert "target_value" in goal

        assert "baseline_value" in goal

        assert "comparison" in goal


# ============================================================
# 10. OVERDUE REQUESTS TEST
# ============================================================

async def test_mcp_overdue_requests(mcp_session):

    result = await execute_tool(

        mcp_session,

        "get_overdue_requests",

        {
            "limit": 5
        }

    )

    requests = unwrap_result(result)

    assert len(requests) == 5

    for request in requests:

        assert request["days_overdue"] > 0


# ============================================================
# 11. REACTIVATION CANDIDATES TEST
# ============================================================

async def test_mcp_reactivation_candidates(mcp_session):

    result = await execute_tool(

        mcp_session,

        "get_reactivation_candidates",

        {
            "limit": 5
        }

    )

    result = unwrap_result(result)

    assert result["total_before_consent"] == 130

    assert result["requires_policy_review"] == 81

    assert len(result["candidates"]) == 5

    for customer in result["candidates"]:

        assert customer["followup_consent"] == "GRANTED"

        assert (
            customer["review_status"]
            == "REQUIRES_POLICY_REVIEW"
        )


# ============================================================
# 12. CUSTOMER CONSENT TEST
# ============================================================

async def test_mcp_customer_consent(mcp_session):

    result = await execute_tool(

        mcp_session,

        "check_customer_consent",

        {
            "customer_id": "CUST0405"
        }

    )

    result = unwrap_result(result)

    assert result["consent"] == "GRANTED"

    assert result["requires_block"] is False


# ============================================================
# 13. POLICY RETRIEVAL TEST
# ============================================================

async def test_mcp_policy_context(mcp_session):

    result = await execute_tool(

        mcp_session,

        "get_policy_context",

        {

            "query": (
                "What should happen if a tool "
                "fails during execution?"
            ),

            "top_k": 5

        }

    )

    policies = unwrap_result(result)

    assert 1 <= len(policies) <= 5

    policy_ids = set()

    for policy in policies:

        assert (
            policy["validation_status"]
            == "SOURCE_VALIDATED"
        )

        policy_ids.add(
            policy["metadata"]["policy_id"]
        )

    assert "POL006" in policy_ids


# ============================================================
# 14. UNKNOWN TOOL TEST
# ============================================================

async def test_mcp_unknown_tool(mcp_session):

    with pytest.raises(
        ValueError,
        match="Tool is not allowed"
    ):

        await execute_tool(
            mcp_session,
            "unknown_business_tool"
        )


# ============================================================
# 15. INVALID TOOL ARGUMENT TEST
# ============================================================

async def test_mcp_invalid_limit(mcp_session):

    response = await mcp_session.call_tool(

        "get_overdue_requests",

        arguments={
            "limit": 0
        }

    )

    assert response.isError is True


# ============================================================
# 16. UNKNOWN CUSTOMER TEST
# ============================================================

async def test_mcp_missing_customer(mcp_session):

    result = await execute_tool(

        mcp_session,

        "check_customer_consent",

        {
            "customer_id": "CUST999999"
        }

    )

    result = unwrap_result(result)

    assert result["consent"] == "NOT_FOUND"

    assert result["requires_block"] is True