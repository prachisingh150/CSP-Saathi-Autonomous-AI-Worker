"""Step 75. Synthetic fixtures, no real database or model needed."""
import json
from unittest.mock import patch

import pytest

from inference import assistant as app


@pytest.fixture
def report():
    return {"status": "COMPLETED", "evaluation_results": {"metrics": {
        "monthly_income": dict(current="17000", target="19550", gap="2550", met=False),
        "active_customers": dict(current="350", target="400", gap="50", met=False),
        "unresolved_requests": dict(current="45", target="15", gap="30", met=False),
    }}}


def test_wrong_model_cannot_change_priority(report):
    with patch.object(app, "classify", return_value="income"):
        result = app.ask(report, "Sabse pehle kya dekhu?", local=True, lang="hi")
    assert result["focus"] == result["topic"] == "unresolved_requests"
    assert result["mode"] == "RULES_FALLBACK"
    assert "30 अधिक" in result["text"]


@pytest.mark.parametrize("question,topic,value", [
    ("Monthly income?", "monthly_income", "17000"),
    ("कितने ग्राहक हैं?", "active_customers", "350"),
    ("Pending kitne hain?", "unresolved_requests", "45"),
])
def test_metric(report, question, topic, value):
    result = app.ask(report, question)
    assert result["topic"] == topic and value in result["text"]
    assert result["focus"] == "unresolved_requests"


@pytest.mark.parametrize("status", ["BLOCKED", "WAITING_FOR_APPROVAL", "UNCERTAIN"])
def test_skipped(report, status):
    with patch.object(app, "classify") as model:
        assert app.ask({"status": status}, "First?", local=True)["mode"] == "SKIPPED"
        model.assert_not_called()


def test_all_met(report):
    for metric in report["evaluation_results"]["metrics"].values():
        metric.update(current=metric["target"], gap="0", met=True)
    assert app.ask(report, "What comes first?")["topic"] is None
    assert "Goal met" in app.ask(report, "income")["text"]


def test_priority_changes(report):
    report["evaluation_results"]["metrics"]["unresolved_requests"].update(current="15", gap="0", met=True)
    assert app.ask(report, "priority")["focus"] == "monthly_income"


def test_timeout(report):
    with patch.object(app, "classify", side_effect=TimeoutError):
        result = app.ask(report, "income", local=True)
    assert result["mode"] == "RULES_FALLBACK" and "2550" in result["text"]


@pytest.mark.parametrize("question", ["income and customers", "weather"])
def test_clarify(report, question):
    assert app.ask(report, question)["topic"] is None


@pytest.mark.parametrize("reply,mode", [
    ('{"intent":"income"}', "INTENT_MATCH"),
    ('{"intent":"income","action":"approve"}', "RULES_FALLBACK"),
    ("bad json", "RULES_FALLBACK"),
])
def test_http(report, reply, mode):
    with patch.object(app, "HTTPConnection") as connection:
        conn = connection.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"done": True, "response": reply}).encode()
        result = app.ask(report, "Income?", local=True)
        assert result["mode"] == mode
        assert "17000" not in conn.request.call_args.args[2]
        conn.close.assert_called_once()


def test_model_suggests_topic_only(report):
    with patch.object(app, "classify", return_value="income"):
        result = app.ask(report, "How much did we earn?", local=True)
    assert result["mode"] == "MODEL_SUGGESTED"
    assert result["topic"] == "monthly_income" and result["focus"] == "unresolved_requests"
