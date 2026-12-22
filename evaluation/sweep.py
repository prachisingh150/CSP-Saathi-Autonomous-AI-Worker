"""Reproduce the synthetic sensitivity comparison with python -m evaluation.sweep."""
import csv  # Terminal output ko CSV format do.
import sys  # Standard output stream ke liye.
from decimal import Decimal  # Money difference exact rakho.
from evaluation.impact import TASKS, inputs, scenario  # Same simulator reuse karo.


def sweep():
    data = inputs()  # Files ek baar load karo.
    writer = csv.writer(sys.stdout, lineterminator="\n")  # Har result ek line mein aayega.
    writer.writerow(["seed", "control_income", "control_active", "control_pending",
                     "assisted_income", "assisted_active", "assisted_pending", "difference_inr"])
    for seed in range(100):  # Seeds 0 se 99 tak try karo.
        row = [seed]  # Har seed ka ek paired result.
        for tasks in (set(), TASKS):  # Pehle control, phir hypothetical assisted arm.
            metrics = scenario(data, tasks, seed)["evaluation"]["metrics"]  # Same seed rakho.
            for name in ("monthly_income", "active_customers", "unresolved_requests"):
                row.append(metrics[name]["current"])  # Day 30 ki final reading lo.
        writer.writerow(row + [Decimal(row[4]) - Decimal(row[1])])  # Assisted minus control.


if __name__ == "__main__":
    sweep()  # Sirf direct command se output likho.
