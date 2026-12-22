from contextlib import nullcontext  # Test DB connection ko open rakhta hai.
from unittest.mock import patch  # Test ke andar fake input ya failure deta hai.
import pytest  # Ek test ko multiple cases par chalata hai.
from test_human_review import saved_review, pending  # Existing isolated DB fixtures.
from workflows import supervisor as app  # Naye module ka short naam.


@pytest.fixture
def run(pending, monkeypatch):  # Har test ko rollback wala saved plan do.
    db, rid = pending  # Connection aur ID alag karo.
    for module in (app, app.executor):  # Dono modules same test DB use karein.
        monkeypatch.setattr(module, "get_connection", lambda: nullcontext(db))
    return lambda: app.supervisor.invoke({"run_id": str(rid)})  # Same run resume karne ka helper.


@pytest.mark.parametrize("choice, expected", [("", "WAITING_FOR_APPROVAL"), ("REJECT", "REJECTED")])
def test_stop(run, choice, expected):  # Pause aur rejection ko alag test karo.
    with patch("builtins.input", return_value=choice), patch.object(app.executor, "simulate") as sim:
        assert run()["status"] == expected  # Sahi stop status mila.
        sim.assert_not_called()  # Executor tak request nahi gayi.


def test_resume(run):  # Ek hi plan pause karke resume karo.
    with patch("builtins.input", return_value=""):  # Enter simulate karo.
        assert run()["status"] == "WAITING_FOR_APPROVAL"  # Decision pending hai.
    with patch("builtins.input", return_value="APPROVE"):  # Sirf isolated test mein approval.
        result = run()  # Real simulator aur evaluator chalao.
    assert result["status"] == "COMPLETED"  # Report ready hai.
    assert result["execution_results"]  # Empty results pass nahi honge.
    assert all(r["status"] == "SIMULATED" for r in result["execution_results"])  # Live action nahi.
    assert result["evaluation_results"]["business_impact"] == "NOT_MEASURED"  # Impact claim nahi.


def test_uncertain(run):  # Timeout par supervisor retry na kare.
    with patch("builtins.input", return_value="APPROVE"), patch.object(
        app.executor, "simulate", side_effect=TimeoutError  # Timeout inject karo.
    ) as sim:
        assert run()["status"] == "UNCERTAIN"  # Manual check chahiye.
        sim.assert_called_once()  # Sirf ek attempt.


def test_escalate(run, pending):  # Retry limit ke baad routing check karo.
    _, rid = pending  # Current test run ki ID.
    error = ValueError("REVIEW_REQUIRED: retry limit reached.")  # Executor ka expected signal.
    with patch("builtins.input", return_value="APPROVE"), patch.object(
        app.executor, "simulate", side_effect=error  # Limit simulate karo.
    ), patch.object(app.escalation, "pending_reviews", return_value=[(rid,)]):  # Fake pending row.
        result = run()  # Escalation branch chalao.
    assert result["status"] == "REVIEW_REQUIRED"  # Human intervention chahiye.
    assert result["message"].endswith(str(rid))  # Command sahi ID ke liye hai.


def test_no_actions():  # Business graph ke no-action result ko simulate karo.
    with patch.object(app.human_review, "start_review", return_value=None), patch.object(
        app.executor, "simulate"  # Executor par nazar rakho.
    ) as sim:
        result = app.supervisor.invoke({"run_id": None})  # Fresh run start karo.
    sim.assert_not_called()  # Approval ki zarurat nahi padi.
    assert result["status"] == "COMPLETED"  # Evaluation phir bhi hui.
    assert result["execution_results"] == []  # Zero actions.
