"""Compare planner tasks with the evaluator and the rules-based brief."""
from decimal import Decimal
from unittest import TestCase

from agents.evaluator import evaluate
from agents.planner import plan
from inference.brief import brief


def snapshot(income, active, pending, overdue=0):
    return {
        "run_id": "demo-84-17", "status": "PLANNING", "simulation_mode": True,
        "income_summary": {"current_income": income},
        "customer_summary": {"active_customers": active},
        "request_summary": {"unresolved_requests": pending, "overdue_requests": overdue},
        "business_goals": [
            dict(goal_id="G1", metric="monthly_income", target_value=19550,
                 baseline_value=17000, unit="INR", comparison=">="),
            dict(goal_id="G2", metric="active_customers", target_value=400,
                 baseline_value=350, unit="COUNT", comparison=">="),
            dict(goal_id="G3", metric="unresolved_requests", target_value=15,
                 baseline_value=45, unit="COUNT", comparison="<="),
        ],
    }


class TestWorkerDecisions(TestCase):
    def check_case(self, state, expected_tasks, expected_focus):
        proposal = plan(state)
        actions = proposal["proposed_actions"]
        self.assertFalse(proposal["approval_granted"])
        self.assertEqual(proposal["status"], "VALIDATING" if expected_tasks else "COMPLETED")
        self.assertEqual(len(actions), len(expected_tasks))
        self.assertEqual({a["task"]: Decimal(a["gap"]) for a in actions}, expected_tasks)
        self.assertTrue(all(a["status"] == "PROPOSED" for a in actions))

        # Evaluate the same synthetic snapshot separately. No approval or execution.
        report = evaluate(state)
        self.assertEqual(report["evaluation_results"]["targets_met"], 3 - len(actions))
        summary = brief({"status": "COMPLETED", **report}, local=False)
        self.assertEqual(summary["focus"], expected_focus)
        return {a["task"]: a for a in actions}

    def test_baseline(self):
        tasks = self.check_case(snapshot(17000, 350, 45, overdue=5), {
            "REVIEW_BACKLOG": 30, "REVIEW_REACTIVATION": 50,
            "REVIEW_SERVICE_INCOME": 2550,
        }, "unresolved_requests")
        self.assertTrue(tasks["REVIEW_BACKLOG"]["overdue_first"])

    def test_assisted_example(self):
        self.check_case(snapshot(17256, 376, 10), {
            "REVIEW_REACTIVATION": 24, "REVIEW_SERVICE_INCOME": 2294,
        }, "monthly_income")

    def test_customers_are_the_largest_relative_gap(self):
        self.check_case(snapshot(19000, 300, 16), {
            "REVIEW_BACKLOG": 1, "REVIEW_REACTIVATION": 100,
            "REVIEW_SERVICE_INCOME": 550,
        }, "active_customers")

    def test_one_extra_request_no_overdue(self):
        tasks = self.check_case(snapshot(20000, 410, 16), {"REVIEW_BACKLOG": 1},
                                "unresolved_requests")
        self.assertFalse(tasks["REVIEW_BACKLOG"]["overdue_first"])

    def test_exact_targets(self):
        self.check_case(snapshot(19550, 400, 15), {}, None)

    def test_one_paisa_below_income_target(self):
        self.check_case(snapshot("19549.99", 410, 10),
                        {"REVIEW_SERVICE_INCOME": Decimal("0.01")}, "monthly_income")
