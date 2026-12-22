"""Step 85.7. Test saved shortlists on temporary PostgreSQL tables only."""
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from agents import executor
from database.connection import get_connection
from frontend import studio


class TemporaryDB:
    """Redirect the executor's explicitly qualified source to the test data."""
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, *args):
        sql = sql.replace("public.service_requests", "pg_temp.service_requests")
        return self.connection.execute(sql, *args)


class TestWorklist(TestCase):
    def setUp(self):
        connection = get_connection()
        self.addCleanup(connection.close)
        self.enterContext(connection.transaction())
        connection.execute("SET LOCAL search_path TO pg_temp")
        self.db = TemporaryDB(connection)
        self.rid, self.decision = uuid4(), uuid4()
        self.action = dict(task="REVIEW_BACKLOG", action_id="review",
                           idempotency_key="backlog", gap=30, unit="COUNT")
        self.db.execute("CREATE TEMP TABLE plan_reviews (run_id uuid PRIMARY KEY)")
        self.db.execute("INSERT INTO plan_reviews VALUES (%s)", (self.rid,))
        self.db.execute("""CREATE TEMP TABLE service_requests (
            request_id text PRIMARY KEY, due_date date, status text, resolved_date date
        )""")
        self.db.execute("""INSERT INTO service_requests VALUES
            ('X','2026-01-01','RESOLVED',NULL),
            ('Y','2026-01-02','PENDING','2026-01-03'),
            ('B','2026-01-05','PENDING',NULL),
            ('A','2026-01-05','PENDING',NULL),
            ('C','2026-01-04','PENDING',NULL),
            ('D','2026-01-06','PENDING',NULL),
            ('E','2026-01-07','PENDING',NULL),
            ('F','2026-01-08','PENDING',NULL)""")

    def save(self, outcome="SIMULATED"):
        events = {}
        result = executor.save_results(self.db, self.rid, self.decision,
                                       [self.action], events)
        self.assertEqual(events["review"], outcome)
        return result[0]["worklist"]

    def detail(self, decision="APPROVE", unchanged=True, decision_id=None):
        state = dict(proposed_actions=[self.action], policy_context=[])
        review = (state, decision, "1", None, None, decision_id or self.decision, unchanged)
        with patch.object(studio, "get_connection", return_value=nullcontext(self.db)), \
             patch.object(studio, "load", return_value=review), \
             patch.object(studio, "verify"):
            return studio.detail(self.rid)

    def test_priority_limit_and_eligibility(self):
        rows = self.save()
        self.assertEqual([r["request_id"] for r in rows], list("CABDE"))
        self.assertEqual([r["priority"] for r in rows], [1, 2, 3, 4, 5])
        self.assertEqual(rows[0]["due_date"], "2026-01-04")
        self.assertEqual(self.detail()["worklist"], rows)

    def test_replay_preserves_snapshot(self):
        original = self.save()
        self.db.execute("DELETE FROM pg_temp.service_requests")
        self.assertEqual(self.save("REUSED"), original)
        self.assertEqual(self.detail()["worklist"], original)
        for table in ("simulation_history", "backlog_worklists"):
            count = self.db.execute(f"SELECT count(*) FROM pg_temp.{table}").fetchone()[0]
            self.assertEqual(count, 1)

    def test_empty_snapshot(self):
        self.db.execute("DELETE FROM pg_temp.service_requests")
        self.assertEqual(self.save(), [])
        self.assertEqual(self.detail()["worklist"], [])

    def test_legacy_run_has_no_snapshot(self):
        self.save()
        self.db.execute("DROP TABLE pg_temp.backlog_worklists")
        self.assertIsNone(self.detail()["worklist"])
        self.assertIsNone(self.db.execute("SELECT to_regclass('backlog_worklists')").fetchone()[0])

    def test_changed_plan_hides_list(self):
        self.save()
        data = self.detail(unchanged=False)
        self.assertEqual(data["status"], "BLOCKED")
        self.assertIsNone(data["worklist"])

    def test_rejected_review_hides_list(self):
        self.save()
        self.assertIsNone(self.detail(decision="REJECT")["worklist"])

    def test_different_decision_hides_list(self):
        self.save()
        self.assertIsNone(self.detail(decision_id=uuid4())["worklist"])
