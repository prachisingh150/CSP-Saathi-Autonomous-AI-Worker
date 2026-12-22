"""Offline checks for the intent benchmark."""
from unittest.mock import patch

from evaluation import benchmark as bench


def test_rules_only():
    with patch.object(bench.assistant, "classify") as model:
        result = bench.benchmark()
        model.assert_not_called()
    assert result["rules"]["attempted"] == len(bench.CASES)
    assert "ollama" not in result


def test_raw_predictions_before_fallback():
    with patch.object(bench.assistant, "classify", return_value="income"):
        result = bench.benchmark(True)
    assert result["complete"]
    assert result["ollama"]["correct"] == 3
    assert result["ollama"]["accuracy_pct"] == 20
    assert result["ollama"]["rows"][0]["predicted"] == "income"


def test_timeout_stops_early():
    with patch.object(bench.assistant, "classify", side_effect=TimeoutError):
        result = bench.benchmark(True)
    assert not result["complete"]
    assert result["ollama"]["attempted"] == 1
    assert result["ollama"]["median_success_ms"] is None


def test_invalid_reply_counts_as_error():
    with patch.object(bench.assistant, "classify", side_effect=ValueError):
        result = bench.benchmark(True)
    assert not result["complete"]
    assert result["ollama"]["errors"] == len(bench.CASES)
    assert result["ollama"]["correct"] == 0


def test_latency():
    with patch.object(bench, "perf_counter", side_effect=[0, .001, 1, 1.003]):
        score = bench.measure(lambda q: "income", bench.CASES[:2])
    assert score["median_success_ms"] == 2
