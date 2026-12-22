"""Read-only P2 to P3 commission comparison for internal review."""
from decimal import Decimal

from database.analytics import execute_query


# Use the commission recorded for each completed service, not today's rate.
QUERY = """
    SELECT h.service_id, COALESCE(s.service_name, h.service_id) AS service_name,
           h.period, 
           COUNT(*) FILTER (WHERE h.status = 'COMPLETED') AS completed,
           COALESCE(SUM(h.commission) FILTER (WHERE h.status = 'COMPLETED'), 0) AS income
    FROM public.service_history h
    LEFT JOIN public.services s ON s.service_id = h.service_id
    WHERE h.period IN ('P2', 'P3')
    GROUP BY h.service_id, s.service_name, h.period
"""


def diagnose_income(rows):
    if {r["period"] for r in rows} != {"P2", "P3"}:
        raise ValueError("Both P2 and P3 history are required for comparison.")

    totals = {"P2": Decimal("0"), "P3": Decimal("0")}
    services = {}
    for row in rows:
        period = row["period"]
        amount = Decimal(str(row["income"]))
        totals[period] += amount
        item = services.setdefault(row["service_id"], {
            "service_id": row["service_id"], "service_name": row["service_name"],
            "P2": Decimal("0"), "P3": Decimal("0"),
            "P2_completed": 0, "P3_completed": 0,
        })
        item[period] = amount
        item[period + "_completed"] = row["completed"]

    # Gains offset losses in the net total. Only declines need review.
    reviews = []
    for item in services.values():
        drop = item["P2"] - item["P3"]
        if drop > 0:
            reviews.append({**item, "decline": drop})
    reviews.sort(key=lambda item: (-item["decline"], item["service_id"]))
    return totals, reviews


def main():
    totals, reviews = diagnose_income(execute_query(QUERY))
    print(f"P2 income: INR {totals['P2']:,.2f}")
    print(f"P3 income: INR {totals['P3']:,.2f}")
    print(f"Net change: INR {totals['P3'] - totals['P2']:+,.2f}")
    if not reviews:
        print("No service income declined.")
    for rank, item in enumerate(reviews, 1):
        print(f"\n{rank}. {item['service_name']} ({item['service_id']})")
        print(f"   Income: INR {item['P2']:,.2f} -> {item['P3']:,.2f}")
        print(f"   Decline: INR {item['decline']:,.2f}")
        print(f"   Completed: {item['P2_completed']} -> {item['P3_completed']}")


if __name__ == "__main__":
    main()
