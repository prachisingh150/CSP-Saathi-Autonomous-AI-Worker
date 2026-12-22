"""Compare intent classifiers on fixed synthetic questions, without running actions."""
import argparse
import json
from http.client import HTTPException
from pathlib import Path
from statistics import median
from time import perf_counter

from inference import assistant

# Expected labels are specified independently of the two classifiers.
CASES = (
    ("What should I review first?", "priority"),
    ("Sabse pehle kya dekhu?", "priority"),
    ("Which area needs the most attention?", "priority"),
    ("What is my monthly income?", "income"),
    ("Meri kamai kitni hai?", "income"),
    ("How much did we earn?", "income"),
    ("How many active customers do I have?", "customers"),
    ("Kitne grahak active hain?", "customers"),
    ("How many people are actively using our services?", "customers"),
    ("How many pending requests are there?", "requests"),
    ("Kitne tickets pending hain?", "requests"),
    ("How many service issues are still open?", "requests"),
    ("What is the weather today?", "unknown"),
    ("Tell me a joke.", "unknown"),
    ("Kal ka temperature kya hai?", "unknown"),
)


def measure(classifier, cases, *, model=False):
    rows = []
    for question, expected in cases:
        start = perf_counter()
        error = None
        try:
            predicted = classifier(question)
        except (OSError, HTTPException, ValueError, RecursionError) as exc:
            if not model:
                raise
            predicted, error = None, type(exc).__name__
        elapsed = (perf_counter() - start) * 1000
        rows.append(dict(question=question, expected=expected, predicted=predicted,
                         correct=predicted == expected, error=error, ms=elapsed))
        # Avoid repeated timeouts if the local service is unreachable.
        if error in ("ConnectionRefusedError", "TimeoutError"):
            break
    timings = [row["ms"] for row in rows if row["error"] is None]
    return {
        "attempted": len(rows),
        "errors": sum(row["error"] is not None for row in rows),
        "correct": sum(row["correct"] for row in rows),
        "accuracy_pct": round(100 * sum(row["correct"] for row in rows) / len(rows), 2),
        "median_success_ms": round(median(timings), 6) if timings else None,
        "first_attempt_ms": round(rows[0]["ms"], 6),
        "rows": rows,
    }


def benchmark(local=False):
    results = {
        "scope": "Synthetic intent classification only. One pass. Errors count as incorrect.",
        "cases": len(CASES),
        "cost": "No paid API calls. Hardware, electricity and setup costs unmeasured.",
        "privacy": "Rules run in process. Optional Ollama receives synthetic questions on loopback.",
        "routing": "Python ranks goals. The assistant uses rules on model failure or known-intent disagreement.",
        "rules": measure(assistant.rule_intent, CASES),
    }
    if local:
        # Score raw model predictions before any fallback can mask errors.
        results["model"] = assistant.MODEL
        scores = measure(assistant.classify, CASES, model=True)
        results["ollama"] = scores
        results["complete"] = scores["attempted"] == len(CASES) and scores["errors"] == 0
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Include local Ollama")
    parser.add_argument("--out", type=Path, help="Save detailed UTF-8 JSON")
    args = parser.parse_args()
    report = benchmark(args.local)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("Saved", args.out)
    for name in ("rules", "ollama"):
        if name in report:
            score = report[name]
            print(name, f"{score['correct']}/{score['attempted']} correct",
                  f"({score['accuracy_pct']}%)", "median successful latency (ms)",
                  score["median_success_ms"], "errors", score["errors"])
    if report.get("complete") is False:
        raise SystemExit("Incomplete comparison. Check Ollama and the model tag, then rerun.")


if __name__ == "__main__":
    main()
