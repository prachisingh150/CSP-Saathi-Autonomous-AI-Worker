import json

from database.analytics import get_reactivation_opportunities


def review_list():
    shortlist = []

    for row in get_reactivation_opportunities():

        if row["followup_consent"] != "GRANTED":
            continue

        if row["review_status"] != "REQUIRES_POLICY_REVIEW":
            continue

        shortlist.append({
            "priority": len(shortlist) + 1,
            "customer_id": row["customer_id"],
            "last_service_date": row["last_service_date"].isoformat(),
            "inactive_days": row["inactive_days"],
            "review_status": row["review_status"],
        })

        if len(shortlist) == 5:
            break

    return shortlist


if __name__ == "__main__":
    rows = review_list()

    print("Customers shortlisted for internal review:", len(rows))

    print(json.dumps(rows, indent=2))