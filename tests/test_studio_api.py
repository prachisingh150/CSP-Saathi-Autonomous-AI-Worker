"""Step 84.16. Exercise the Studio HTTP routes without a live server or database."""
import json
import os
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from evaluation import impact
from frontend import studio


class TestStudioAPI(TestCase):
    def setUp(self):
        key = "a" * 64  # Temporary test key, restored after each test.
        self.enterContext(patch.dict(os.environ, CSP_API_KEY=key))
        self.client = self.enterContext(TestClient(studio.app))
        self.client.headers["X-API-Key"] = key
        folder = self.enterContext(TemporaryDirectory())
        self.report = Path(folder) / "benchmark_results.json"
        self.enterContext(patch.object(studio, "REPORT_PATH", self.report))
        self.rid = uuid4()
        self.url = f"/runs/{self.rid}/impact"
        connection = self.enterContext(patch.object(studio, "get_connection"))
        self.db = connection.return_value.__enter__.return_value

    def test_missing_key(self):
        del self.client.headers["X-API-Key"]
        for path in ("/income-growth", "/benchmark", self.url):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_wrong_key(self):
        self.client.headers["X-API-Key"] = "b" * 64
        for path in ("/income-growth", "/benchmark", self.url):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_benchmark_accuracy(self):
        report = dict(cases=15, scope="Synthetic", cost="Local", privacy="Local",
                      routing="Rules", model="test-model",
                      rules=dict(attempted=15, correct=11, errors=0, median_success_ms=0.02),
                      ollama=dict(attempted=15, correct=10, errors=1, median_success_ms=900))
        self.report.write_text(json.dumps(report), encoding="utf-8")
        response = self.client.get("/benchmark")
        self.assertEqual(response.status_code, 200)
        rules, model = response.json()["methods"]
        self.assertEqual(rules["accuracy"], 73.33)
        self.assertTrue(rules["complete"])
        self.assertEqual(model["accuracy"], 66.67)
        self.assertFalse(model["complete"])

    def test_missing_benchmark(self):
        self.assertEqual(self.client.get("/benchmark").status_code, 404)

    def test_invalid_benchmark(self):
        self.report.write_text("PRIVATE invalid JSON", encoding="utf-8")
        response = self.client.get("/benchmark")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE", response.text)

    def income(self, amounts):
        periods = [dict(period=f"P{i}", monthly_income=n) for i, n in enumerate(amounts, 1)]
        goal = dict(metric="monthly_income", unit="INR", comparison=">=",
                    target_value="19550.00", start_date="2026-12-01", end_date="2026-12-30")
        with patch.object(studio.analytics, "get_monthly_performance", return_value=periods[::-1]), \
             patch.object(studio.analytics, "get_goal_analysis", return_value=[goal]):
            return self.client.get("/income-growth")

    def test_income_growth(self):
        response = self.income([25000, 21000, 17000])
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual([row["period"] for row in data["history"]], ["P1", "P2", "P3"])
        self.assertEqual(data["history"][-1]["change_pct"], "-19.05")
        self.assertEqual(Decimal(data["gap"]), 2550)
        self.assertEqual(data["growth_needed_pct"], "15.00")

    def test_zero_income(self):
        data = self.income([0, 100, 0]).json()
        self.assertIsNone(data["history"][1]["change_pct"])
        self.assertIsNone(data["growth_needed_pct"])

    def test_incomplete_income_history(self):
        self.assertEqual(self.income([100, 200]).status_code, 503)

    def test_invalid_run_id(self):
        self.assertEqual(self.client.get("/runs/invalid/impact").status_code, 422)
        studio.get_connection.assert_not_called()

    def test_unknown_run(self):
        self.db.execute.return_value.fetchone.return_value = (None,)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def saved_run(self, decision="APPROVE", unchanged=True):
        state = {"business_goals": impact.read("business_goals")}
        row = (state, decision, "1", None, None, uuid4(), unchanged)
        self.enterContext(patch.object(studio, "load", return_value=row))
        self.enterContext(patch.object(studio, "exists", return_value=True))
        return self.enterContext(patch.object(impact, "checked_tasks", return_value=impact.TASKS))

    def test_rejected_run(self):
        check = self.saved_run(decision="REJECT")
        self.assertEqual(self.client.get(self.url).status_code, 409)
        check.assert_not_called()

    def test_changed_plan(self):
        check = self.saved_run(unchanged=False)
        self.assertEqual(self.client.get(self.url).status_code, 409)
        check.assert_not_called()

    def test_invalid_audit_evidence(self):
        check = self.saved_run()
        check.side_effect = ValueError("PRIVATE evidence")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 409)
        self.assertNotIn("PRIVATE", response.text)

    def test_verified_impact(self):
        # Real 30-day calculation, with a simulated approved database record.
        check = self.saved_run()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        check.assert_called_once_with(self.db, self.rid)
        data = response.json()
        self.assertEqual(data["run_id"], str(self.rid))
        self.assertEqual(data["seed"], 71)
        assisted = data["assisted"]
        difference = (Decimal(assisted["monthly_income"]["current"])
                      - Decimal(data["control"]["monthly_income"]["current"]))
        self.assertEqual(Decimal(data["difference_inr"]), difference)
        self.assertEqual(data["targets_met"], sum(m["met"] for m in assisted.values()))
        self.assertIn("Real business impact not measured", data["interpretation"])
