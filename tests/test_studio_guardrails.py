"""Check Studio's approval and simulation boundaries with isolated test doubles."""
import os
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from frontend import studio


class TestStudioGuardrails(TestCase):
    def setUp(self):
        key = "a" * 64
        self.enterContext(patch.dict(os.environ, CSP_API_KEY=key))
        self.client = self.enterContext(TestClient(studio.app))
        self.client.headers["X-API-Key"] = key
        self.rid = uuid4()
        self.url = f"/runs/{self.rid}"
        self.state = dict(run_id=str(self.rid), simulation_mode=True,
                          approval_granted=False, status="WAITING_FOR_APPROVAL",
                          policy_context=[{"chunk_id": "policy-v1"}])
        self.connection = self.enterContext(patch.object(studio, "get_connection"))
        self.load = self.enterContext(patch.object(studio, "load"))
        self.validate = self.enterContext(patch.object(studio, "validate_plan"))
        self.execute = self.enterContext(patch.object(studio.executor, "simulate"))
        self.validate.return_value = dict(status="WAITING_FOR_APPROVAL",
                                          policy_context=[{"chunk_id": "policy-v1"}])
        self.execute.return_value = [{"status": "SIMULATED"}]
        self.saved_review("APPROVE", True)

    def saved_review(self, decision, unchanged):
        self.load.return_value = (self.state, decision, "7", None, None,
                                  uuid4() if decision else None, unchanged)

    def expect_blocked(self):
        response = self.client.post(self.url + "/simulate")
        self.assertEqual(response.status_code, 409)
        self.execute.assert_not_called()

    def test_missing_key_stops_before_database(self):
        del self.client.headers["X-API-Key"]
        response = self.client.post(self.url + "/simulate")
        self.assertEqual(response.status_code, 401)
        self.connection.assert_not_called()
        self.execute.assert_not_called()

    def test_pending_review(self):
        self.saved_review(None, None)
        self.expect_blocked()

    def test_rejected_review(self):
        self.saved_review("REJECT", True)
        self.expect_blocked()

    def test_plan_changed_after_approval(self):
        self.saved_review("APPROVE", False)
        self.expect_blocked()

    def test_policy_evidence_changed(self):
        self.validate.return_value["policy_context"] = [{"chunk_id": "policy-v2"}]
        self.expect_blocked()
        self.validate.assert_called_once()

    def test_simulation_mode_required(self):
        self.state["simulation_mode"] = False
        self.expect_blocked()

    def test_stale_approval_cannot_write(self):
        self.saved_review(None, None)
        response = self.client.post(self.url + "/decision",
                                    json={"choice": "APPROVE", "revision": "6"})
        self.assertEqual(response.status_code, 409)
        self.connection.return_value.__enter__.return_value.execute.assert_not_called()
        self.execute.assert_not_called()

    def test_approval_does_not_start_execution(self):
        self.saved_review(None, None)
        db = self.connection.return_value.__enter__.return_value
        db.execute.return_value.rowcount = 1
        response = self.client.post(self.url + "/decision",
                                    json={"choice": "APPROVE", "revision": "7"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"decision": "APPROVE", "actions_executed": 0})
        self.execute.assert_not_called()

    def test_approved_unchanged_plan_runs_once(self):
        response = self.client.post(self.url + "/simulate")
        self.assertEqual(response.status_code, 200)
        self.execute.assert_called_once_with(self.rid)

    def test_uncertain_execution_is_not_retried_by_api(self):
        self.execute.side_effect = RuntimeError("PRIVATE test detail")
        response = self.client.post(self.url + "/simulate")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE", response.text)
        self.execute.assert_called_once_with(self.rid)
