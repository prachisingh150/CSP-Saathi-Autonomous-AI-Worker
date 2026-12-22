"""Step 86.7. Exercise the real PostgreSQL shortlist SQL on temporary tables."""
from contextlib import nullcontext
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from agents import executor
from database import analytics
from database.connection import get_connection
from frontend import studio


class TemporaryDB:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, *args):
        # Redirect the executor's two qualified reads to synthetic test data.
        sql = sql.replace("public.customers", "pg_temp.customers")
        sql = sql.replace("public.service_history", "pg_temp.service_history")
        return self.connection.execute(sql, *args)


class TestCustomerWorklist(TestCase):
    def setUp(self):
        connection = get_connection()
        self.addCleanup(connection.close)
        self.enterContext(connection.transaction(force_rollback=True))
        connection.execute("SET LOCAL search_path TO pg_temp")
        self.db = TemporaryDB(connection)
        self.today = date(2026, 11, 30)
        self.enterContext(patch.object(analytics, "REFERENCE_DATE", self.today))
        self.rid, self.decision = uuid4(), uuid4()
        self.action = dict(task="REVIEW_REACTIVATION", action_id="review",
                           idempotency_key="inactive", gap=50, unit="COUNT")
        self.db.execute("CREATE TEMP TABLE plan_reviews (run_id uuid PRIMARY KEY)")
        self.db.execute("INSERT INTO plan_reviews VALUES (%s)", (self.rid,))
        self.db.execute("CREATE TEMP TABLE customers (customer_id text PRIMARY KEY, followup_consent text)")
        self.db.execute("CREATE TEMP TABLE service_history (customer_id text, service_date date, status text)")

    def customer(self, cid, days, consent="GRANTED"):
        self.db.execute("INSERT INTO pg_temp.customers VALUES (%s,%s)", (cid, consent))
        if days is not None:
            self.service(cid, days)

    def service(self, cid, days, status="COMPLETED"):
        self.db.execute("INSERT INTO pg_temp.service_history VALUES (%s,%s,%s)",
                        (cid, self.today - timedelta(days=days), status))

    def save(self, expected="SIMULATED"):
        events = {}
        executor.save_results(self.db, self.rid, self.decision, [self.action], events)
        self.assertEqual(events["review"], expected)
        rows = self.db.execute("SELECT items FROM pg_temp.reactivation_worklists WHERE run_id=%s",
                               (self.rid,)).fetchall()
        self.assertEqual(len(rows), 1)
        return rows[0][0]

    def detail(self, decision="APPROVE", unchanged=True, decision_id=None):
        # Isolate the run-detail reader from the policy service and API login.
        state = dict(proposed_actions=[self.action], policy_context=[])
        review = (state, decision, "1", None, None, decision_id or self.decision, unchanged)
        with patch.object(studio, "get_connection", return_value=nullcontext(self.db)), \
             patch.object(studio, "load", return_value=review), \
             patch.object(studio, "verify"):
            return studio.detail(self.rid)["customer_worklist"]

    def test_rank_limit_and_tie(self):
        for cid, days in zip("BACDEF", [90, 90, 75, 60, 50, 40]):
            self.customer(cid, days)
        rows = self.save()
        self.assertEqual([r["customer_id"] for r in rows], list("ABCDE"))
        self.assertEqual([r["priority"] for r in rows], [1, 2, 3, 4, 5])
        self.assertEqual(rows, self.detail())

    def test_only_explicit_consent(self):
        for cid, consent in zip("ABCD", ["DENIED", "UNKNOWN", None, "GRANTED"]):
            self.customer(cid, 60, consent)
        self.assertEqual([r["customer_id"] for r in self.save()], ["D"])

    def test_thirty_day_boundary(self):
        self.customer("A", 30)
        self.customer("B", 29)
        self.assertEqual(self.save(), [dict(priority=1, customer_id="A", inactive_days=30,
            last_service_date="2026-10-31", review_status="REQUIRES_POLICY_REVIEW")])

    def test_completed_services_only(self):
        self.customer("A", 50)
        self.service("A", 2, "FAILED")
        self.service("A", -1)
        self.customer("B", 60)
        self.service("B", 3)
        self.customer("C", None)
        self.service("C", 50, "FAILED")
        self.assertEqual([r["customer_id"] for r in self.save()], ["A"])

    def test_empty_snapshot(self):
        self.customer("A", None)
        self.assertEqual(self.save(), [])
        self.assertEqual(self.detail(), [])

    def test_replay_preserves_original_snapshot(self):
        self.customer("A", 50)
        original = self.save()
        self.db.execute("UPDATE pg_temp.customers SET followup_consent='DENIED'")
        self.assertEqual(self.save("REUSED"), original)
        self.assertEqual(self.detail(), original)

    def test_rejected_or_changed_review_hides_list(self):
        self.customer("A", 50)
        self.save()
        self.assertIsNone(self.detail(decision="REJECT"))
        self.assertIsNone(self.detail(unchanged=False))
        self.assertIsNone(self.detail(decision_id=uuid4()))

    def test_old_run_without_snapshot(self):
        self.customer("A", 50)
        self.save()
        self.db.execute("DROP TABLE pg_temp.reactivation_worklists")
        self.assertIsNone(self.detail())
        self.assertIsNone(self.db.execute("SELECT to_regclass('reactivation_worklists')").fetchone()[0])
