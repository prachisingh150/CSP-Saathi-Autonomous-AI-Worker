"""Turn synthetic progress observations into advisory feedback only."""
import argparse
import asyncio
import json

from agents.diagnosis import diagnose
from agents.evaluator import evaluate
from agents.state import create_initial_state
from database.connection import get_connection
from inference.brief import brief
from memory.progress import remember


def feedback(db, scenario, observation, state):
    # Validate and rank before saving. No model, approvals or executor calls.
    report = {"status": "COMPLETED", **evaluate(state)}
    focus = brief(report)["focus"]
    metrics = report["evaluation_results"]["metrics"]
    reading = remember(db, scenario, observation, state)
    advice = {}
    for name, metric in metrics.items():
        trend = reading["trends"].get(name, "BASELINE")
        if trend == "GOAL_CHANGED":
            message = "Verify the new target before comparing observations."
        elif trend == "WORSENED":
            message = "Review the deterioration even if the target is still met."
        elif metric["met"]:
            message = "Goal met. Continue monitoring."
        elif trend == "UNCHANGED":
            message = "Gap unchanged. Review the current plan."
        elif trend == "IMPROVED":
            message = "Improving, but a gap remains. Check the next observation."
        else:
            message = "Baseline recorded. A second reading is needed for a trend."
        advice[name] = {"trend": trend, "gap": metric["gap"], "message": message}
    # A historical replay describes that observation, not the latest business state.
    return {**reading, "focus": focus, "feedback": advice, "advisory_only": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observation", type=int)
    parser.add_argument("--scenario", choices=("control", "experiment"), required=True)
    args = parser.parse_args()
    if not 1 <= args.observation <= 2147483647:
        parser.error("Choose a positive PostgreSQL integer.")
    state = create_initial_state("Observe synthetic business progress.")
    state.update(asyncio.run(diagnose(state)))
    try:
        with get_connection() as db:
            result = feedback(db, args.scenario, args.observation, state)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
