"""Step 87.7. PostgreSQL integration checks using disposable tables."""
from contextlib import nullcontext
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from agents import executor, service_income_review
from database.connection import get_connection
from frontend import studio


class TestServiceIncomeReview(TestCase):
    def setUp(self):
        self.db = get_connection()
        self.addCleanup(self.db.close)
        self.enterContext(self.db.transaction(force_rollback=True))
        self.db.execute("SET LOCAL search_path TO pg_temp")
        query = service_income_review.QUERY.replace("public.", "pg_temp.")
        self.enterContext(patch.object(service_income_review, "QUERY", query))
        self.rid, self.decision = uuid4(), uuid4()
        self.action = dict(task="REVIEW_SERVICE_INCOME", action_id="income",
                           idempotency_key="services", gap="2550.00", unit="INR")
        self.db.execute("CREATE TEMP TABLE plan_reviews (run_id uuid PRIMARY KEY)")
        self.db.execute("INSERT INTO pg_temp.plan_reviews VALUES (%s)", (self.rid,))
        self.db.execute("CREATE TEMP TABLE services (service_id text PRIMARY KEY, service_name text)")
        self.db.execute("""CREATE TEMP TABLE service_history (
            service_id text, period text, status text, commission numeric(14,2))""")

    def service(self, code, previous, current):
        self.db.execute("INSERT INTO pg_temp.services VALUES (%s,%s)", (code, "Service " + code))
        for period, value in (("P2", previous), ("P3", current)):
            if value is not None:
                self.db.execute("""INSERT INTO pg_temp.service_history
                    VALUES (%s,%s,'COMPLETED',%s)""", (code, period, value))

    def save(self, outcome="SIMULATED"):
        events = {}
        executor.save_results(self.db, self.rid, self.decision, [self.action], events)
        self.assertEqual(events["income"], outcome)
        rows = self.db.execute("SELECT report FROM pg_temp.service_income_reviews").fetchall()
        self.assertEqual(len(rows), 1)
        return rows[0][0]

    def detail(self, decision="APPROVE", unchanged=True, decision_id=None):
        # Isolate the run-detail reader from the login and policy services.
        state = dict(proposed_actions=[self.action], policy_context=[])
        review = (state, decision, "1", None, None, decision_id or self.decision, unchanged)
        with patch.object(studio, "get_connection", return_value=nullcontext(self.db)), \
             patch.object(studio, "load", return_value=review), \
             patch.object(studio, "verify"):
            return studio.detail(self.rid)["service_income_review"]

    def test_dashboard_example_and_saved_detail(self):
        for code, before, after in [("004", 7350, 5950), ("005", 5250, 4250),
                                    ("003", 4200, 3400), ("002", 2100, 1700),
                                    ("001", 2100, 1700)]:
            self.service("SRV" + code, before, after)
        report = self.save()
        self.assertEqual(report, self.detail())
        self.assertEqual([Decimal(report[k]) for k in ("P2", "P3", "net_change")],
                         [21000, 17000, -4000])
        items = report["items"]
        self.assertEqual([r["priority"] for r in items], [1, 2, 3, 4, 5])
        self.assertEqual([r["service_id"] for r in items],
                         ["SRV004", "SRV005", "SRV003", "SRV001", "SRV002"])
        self.assertEqual([Decimal(r["decline"]) for r in items], [1400, 1000, 800, 400, 400])

    def test_only_completed_commissions_in_p2_and_p3(self):
        self.service("A", 10, 3)
        self.db.execute("""INSERT INTO pg_temp.service_history VALUES
            ('A','P1','COMPLETED',999), ('A','P3','FAILED',999),
            ('A','P3','PENDING',999), ('A','P3','COMPLETED',2)""")
        item = self.save()["items"][0]
        self.assertEqual((item["P2_completed"], item["P3_completed"]), (1, 2))
        self.assertEqual(Decimal(item["decline"]), 5)

    def test_growth_offsets_declines(self):
        self.service("A", 100, 60)
        self.service("B", 10, 40)
        report = self.save()
        self.assertEqual(Decimal(report["net_change"]), -10)
        self.assertEqual([r["service_id"] for r in report["items"]], ["A"])

    def test_one_paisa(self):
        self.service("A", Decimal("10.01"), 10)
        self.assertEqual(self.save()["items"][0]["decline"], "0.01")

    def test_no_declines(self):
        self.service("A", 10, 10)
        self.service("B", 10, 15)
        self.assertEqual(self.save()["items"], [])
        self.assertEqual(self.detail()["items"], [])

    def test_missing_period_rolls_back(self):
        self.service("A", 10, None)
        self.db.execute("""CREATE TEMP TABLE simulation_history (
            run_id uuid, idempotency_key text, decision_id uuid, result jsonb,
            PRIMARY KEY(run_id, idempotency_key))""")
        with self.assertRaises(ValueError):
            with self.db.transaction():
                self.save()
        self.assertEqual(self.db.execute("SELECT count(*) FROM pg_temp.simulation_history").fetchone()[0], 0)

    def test_replay_keeps_snapshot(self):
        self.service("A", 100, 20)
        original = self.save()
        self.db.execute("UPDATE pg_temp.service_history SET commission=0")
        self.assertEqual(self.save("REUSED"), original)
        self.assertEqual(self.detail(), original)

    def test_rejected_changed_or_mismatched_decision(self):
        self.service("A", 50, 20)
        self.save()
        self.assertIsNone(self.detail(decision="REJECT"))
        self.assertIsNone(self.detail(unchanged=False))
        self.assertIsNone(self.detail(decision_id=uuid4()))

    def test_legacy_run_without_report(self):
        self.service("A", 50, 20)
        self.save()
        self.db.execute("DROP TABLE pg_temp.service_income_reviews")
        self.assertIsNone(self.detail())
        self.assertIsNone(self.db.execute("SELECT to_regclass('service_income_reviews')").fetchone()[0])
