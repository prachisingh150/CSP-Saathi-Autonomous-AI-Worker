from unittest.mock import patch  # Tests mein real model call replace karo.
import pytest  # Fixtures aur multiple test inputs ke liye.
from inference import brief as app  # Naya briefing module import karo.


@pytest.fixture
def report():  # Har test ke liye fresh synthetic evaluation.
    metrics = {  # Income, customer aur backlog ke goal gaps.
        "monthly_income": {"target": "19550", "gap": "2550", "met": False},
        "active_customers": {"target": "400", "gap": "50", "met": False},
        "unresolved_requests": {"target": "15", "gap": "30", "met": False},
    }
    return {"status": "COMPLETED", "evaluation_results": {"metrics": metrics}}


def test_rules(report):  # Default offline ranking check karo.
    with patch.object(app, "ask_local") as model:  # Calls monitor karo.
        result = app.brief(report)  # Local flag by default off hai.
        model.assert_not_called()  # Model call nahi honi chahiye.
    assert result["focus"] == "unresolved_requests"  # 200% relative gap sabse bada hai.
    assert "30" in result["text"]  # Report mein accurate gap aaya.


def test_verified(report):  # Ollama ke HTTP response ko fake karo.
    report["customer_id"] = "PRIVATE_TEST_ID"  # Check karo ID request mein na jaaye.
    with patch.object(app, "HTTPConnection") as connection:
        conn = connection.return_value  # Mock socket lo.
        response = conn.getresponse.return_value  # Mock HTTP response lo.
        response.status = 200  # Successful HTTP request.
        response.read.return_value = b'{"done":true,"response":"{\\"focus\\":\\"unresolved_requests\\"}"}'
        assert app.brief(report, True)["mode"] == "LOCAL_VERIFIED"  # Structured answer sahi hai.
        assert "PRIVATE_TEST_ID" not in conn.request.call_args.args[2]  # Payload check karo.
        conn.close.assert_called_once()  # Connection cleanup verify karo.


@pytest.mark.parametrize("answer", [{"focus": "monthly_income"}, {"focus": "unresolved_requests", "approve": True}])
def test_bad_reply(report, answer):  # Wrong rank aur extra permission field reject honi chahiye.
    with patch.object(app, "ask_local", return_value=answer):
        result = app.brief(report, True)  # Local route try karo.
    assert result["mode"] == "RULES_FALLBACK"  # Python result preserve hua.
    assert "approve" not in result  # Model ko approval control nahi mila.


def test_timeout(report):  # Model unavailable hone ka case.
    with patch.object(app, "ask_local", side_effect=TimeoutError) as model:
        assert app.brief(report, True)["mode"] == "RULES_FALLBACK"  # Report phir bhi available.
        model.assert_called_once()  # Automatic retry nahi.


@pytest.mark.parametrize("status", ["BLOCKED", "WAITING_FOR_APPROVAL", "UNCERTAIN"])
def test_incomplete(report, status):  # Teen incomplete routes test karo.
    report["status"] = status  # Run ka status badlo.
    with patch.object(app, "ask_local") as model:
        assert app.brief(report, True)["mode"] == "SKIPPED"  # Brief generate nahi hui.
        model.assert_not_called()  # Model ko data nahi gaya.


def test_all_met(report):  # Sab targets meet hone ka case.
    for metric in report["evaluation_results"]["metrics"].values():
        metric.update(gap="0", met=True)  # Har goal ka gap zero karo.
    assert app.brief(report)["focus"] is None  # Koi priority invent nahi ki.
