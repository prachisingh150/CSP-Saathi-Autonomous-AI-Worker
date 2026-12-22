import asyncio

from unittest.mock import AsyncMock, MagicMock

import pytest

from agents import diagnosis, policy_agent

from agents.state import create_initial_state

from workflows.business_graph import business_graph


@pytest.mark.parametrize(
    "income, expected",
    [
        (19550, "COMPLETED"),
        (17000, "WAITING_FOR_APPROVAL"),
        (17000, "BLOCKED"),
    ]
)
def test_graph_routes(monkeypatch, income, expected):

    transport = MagicMock()

    transport.return_value.__aenter__.return_value = (
        None, None
    )

    monkeypatch.setattr(
        diagnosis,
        "stdio_client",
        transport
    )

    monkeypatch.setattr(
        diagnosis,
        "ClientSession",
        MagicMock()
    )

    data = {

        "get_income_summary": {
            "current_income": income,
            "decline_percentage": 0
        },

        "get_customer_summary": {
            "active_customers": 400,
            "inactive_customers": 0
        },

        "get_request_summary": {
            "unresolved_requests": 15,
            "overdue_requests": 0
        },

        "get_business_goals": [

            dict(
                metric="monthly_income",
                goal_id="G1",
                target_value=19550,
                comparison=">=",
                unit="INR"
            ),

            dict(
                metric="active_customers",
                goal_id="G2",
                target_value=400,
                comparison=">=",
                unit="COUNT"
            ),

            dict(
                metric="unresolved_requests",
                goal_id="G3",
                target_value=15,
                comparison="<=",
                unit="COUNT"
            ),
        ],
    }

    tools = AsyncMock(
        side_effect=lambda session, name: data[name]
    )

    monkeypatch.setattr(
        diagnosis,
        "execute_tool",
        tools
    )

    if expected == "BLOCKED":

        missing = MagicMock(
            side_effect=ValueError(
                "Missing policy chunks"
            )
        )

        monkeypatch.setattr(
            policy_agent,
            "load_evidence",
            missing
        )

    state = create_initial_state(
        "Review business goals"
    )

    result = asyncio.run(
        business_graph.ainvoke(state)
    )

    assert result["status"] == expected

    assert result["approval_granted"] is False

    assert result["execution_results"] == []

    if expected == "COMPLETED":

        assert result["proposed_actions"] == []

    elif expected == "WAITING_FOR_APPROVAL":

        assert result["proposed_actions"][0]["gap"] == "2550"

        assert result["policy_context"]

    else:

        assert "Missing policy chunks" in result["errors"][-1]

        assert result["policy_context"] == []