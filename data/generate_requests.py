import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

SEED = 42

random.seed(SEED)

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "synthetic"

SIMULATION_END_DATE = date(2026, 11, 30)

TOTAL_REQUESTS = 100

RESOLUTION_DAYS = 7


# ============================================================
# 2. LOAD EXISTING CUSTOMER AND SERVICE DATA
# ============================================================

def load_existing_data():

    customers_df = pd.read_csv(
        DATA_DIR / "customers.csv"
    )

    services_df = pd.read_csv(
        DATA_DIR / "services.csv"
    )

    print(f"Loaded {len(customers_df)} customers")

    print(f"Loaded {len(services_df)} services")

    return customers_df, services_df


# ============================================================
# 3. GENERATE SERVICE REQUESTS
# ============================================================

def generate_service_requests(customers_df, services_df):

    requests = []

    customer_ids = customers_df["customer_id"].tolist()

    service_ids = services_df["service_id"].tolist()

    selected_customers = random.sample(
        customer_ids,
        TOTAL_REQUESTS
    )

    for i, customer_id in enumerate(
        selected_customers,
        start=1
    ):

        service_id = random.choice(service_ids)

        resolved_date = None

        # 45 requests resolved before November

        if i <= 45:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(40, 84)
            )

            resolved_date = request_date + timedelta(
                days=random.randint(1, 7)
            )

            status = "RESOLVED"

        # 10 older requests resolved during November

        elif i <= 55:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(31, 39)
            )

            resolved_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(10, 29)
            )

            status = "RESOLVED"

        # 10 escalated requests

        elif i <= 65:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(31, 45)
            )

            status = "ESCALATED"

        # 5 older pending requests

        elif i <= 70:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(31, 45)
            )

            status = "PENDING"

        # 15 overdue requests created during November

        elif i <= 85:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(8, 29)
            )

            status = "PENDING"

        # 15 recent pending requests

        else:

            request_date = SIMULATION_END_DATE - timedelta(
                days=random.randint(0, 7)
            )

            status = "PENDING"

        # Calculate request deadline

        due_date = request_date + timedelta(
            days=RESOLUTION_DAYS
        )

        # Create individual request record

        request = {
            "request_id": f"REQ{i:04d}",
            "customer_id": customer_id,
            "service_id": service_id,
            "request_date": request_date,
            "due_date": due_date,
            "resolved_date": resolved_date,
            "status": status
        }

        requests.append(request)

    requests_df = pd.DataFrame(requests)

    requests_df = requests_df.sort_values(
        ["request_date", "request_id"]
    ).reset_index(drop=True)

    return requests_df


# ============================================================
# 4. VALIDATE SERVICE REQUESTS
# ============================================================

def validate_requests(
    requests_df,
    customers_df,
    services_df
):

    print("\nValidating service requests...")

    assert len(requests_df) == TOTAL_REQUESTS

    assert requests_df["request_id"].is_unique

    assert requests_df["customer_id"].isin(
        customers_df["customer_id"]
    ).all()

    assert requests_df["service_id"].isin(
        services_df["service_id"]
    ).all()

    assert requests_df["status"].isin(
        ["RESOLVED", "PENDING", "ESCALATED"]
    ).all()

    assert (
        requests_df["due_date"]
        >= requests_df["request_date"]
    ).all()

    assert (
        requests_df["request_date"]
        <= SIMULATION_END_DATE
    ).all()

    resolved = requests_df[
        requests_df["status"] == "RESOLVED"
    ]

    assert resolved["resolved_date"].notna().all()

    assert (
        resolved["resolved_date"]
        >= resolved["request_date"]
    ).all()

    assert (
        resolved["resolved_date"]
        <= SIMULATION_END_DATE
    ).all()

    unresolved = requests_df[
        requests_df["status"].isin(
            ["PENDING", "ESCALATED"]
        )
    ]

    assert unresolved["resolved_date"].isna().all()

    overdue = unresolved[
        unresolved["due_date"] < SIMULATION_END_DATE
    ]

    assert len(resolved) == 55

    assert len(unresolved) == 45

    assert len(overdue) == 30

    print("All service request validations passed.")


# ============================================================
# 5. DISPLAY REQUEST SUMMARY
# ============================================================

def display_request_summary(requests_df):

    print("\n" + "=" * 55)
    print("CSP SAATHI - SERVICE REQUEST SUMMARY")
    print("=" * 55)

    print("\nRequest Status Distribution:")

    print(requests_df["status"].value_counts())

    unresolved = requests_df[
        requests_df["status"].isin(
            ["PENDING", "ESCALATED"]
        )
    ]

    overdue = unresolved[
        unresolved["due_date"] < SIMULATION_END_DATE
    ]

    within_deadline = unresolved[
        unresolved["due_date"] >= SIMULATION_END_DATE
    ]

    resolution_rate = (
        (requests_df["status"] == "RESOLVED").sum()
        / len(requests_df)
    ) * 100

    print(f"\nTotal Requests       : {len(requests_df)}")

    print(f"Unresolved Requests  : {len(unresolved)}")

    print(f"Overdue Requests     : {len(overdue)}")

    print(f"Within Deadline      : {len(within_deadline)}")

    print(f"Resolution Rate      : {resolution_rate:.2f}%")

    print("\nTop 5 Oldest Overdue Requests:")

    print(
        overdue.sort_values("due_date").head().to_string(
            index=False
        )
    )


# ============================================================
# 6. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\nStarting service request generation...\n")

    customers_df, services_df = load_existing_data()

    requests_df = generate_service_requests(
        customers_df,
        services_df
    )

    validate_requests(
        requests_df,
        customers_df,
        services_df
    )

    requests_df.to_csv(
        DATA_DIR / "service_requests.csv",
        index=False
    )

    print("\nService requests saved successfully.")

    display_request_summary(requests_df)