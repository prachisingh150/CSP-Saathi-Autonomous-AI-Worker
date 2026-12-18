import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker


# ============================================================
# 1. CONFIGURATION
# ============================================================

SEED = 42

random.seed(SEED)

Faker.seed(SEED)

fake = Faker("en_IN")

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = BASE_DIR / "synthetic"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TOTAL_CUSTOMERS = 500

SIMULATION_END_DATE = date(2026, 11, 30)


# ============================================================
# 2. BUSINESS PERIOD CONFIGURATION
# ============================================================

PERIOD_CONFIG = [
    {
        "period": "P1",
        "active_customers": 480,
        "service_batches": 125
    },
    {
        "period": "P2",
        "active_customers": 420,
        "service_batches": 105
    },
    {
        "period": "P3",
        "active_customers": 350,
        "service_batches": 85
    }
]


# ============================================================
# 3. GENERATE SYNTHETIC CUSTOMER DATA
# ============================================================

def generate_customers():

    customers = []

    for i in range(1, TOTAL_CUSTOMERS + 1):

        customer = {
            "customer_id": f"CUST{i:04d}",

            "customer_name": fake.name(),

            "preferred_language": random.choices(
                ["Hindi", "English"],
                weights=[80, 20],
                k=1
            )[0],

            "followup_consent": random.choices(
                ["GRANTED", "DENIED", "UNKNOWN"],
                weights=[70, 20, 10],
                k=1
            )[0]
        }

        customers.append(customer)

    customers_df = pd.DataFrame(customers)

    customers_df.to_csv(
        OUTPUT_DIR / "customers.csv",
        index=False
    )

    print(f"Generated {len(customers_df)} customers")

    return customers_df


# ============================================================
# 4. GENERATE SERVICE CATALOGUE
# ============================================================

def generate_services():

    services = [
        {
            "service_id": "SRV001",
            "service_name": "Cash Withdrawal",
            "commission": 5
        },
        {
            "service_id": "SRV002",
            "service_name": "Cash Deposit",
            "commission": 4
        },
        {
            "service_id": "SRV003",
            "service_name": "Bill Payment",
            "commission": 8
        },
        {
            "service_id": "SRV004",
            "service_name": "Money Transfer Assistance",
            "commission": 10
        },
        {
            "service_id": "SRV005",
            "service_name": "Account Opening Assistance",
            "commission": 50
        }
    ]

    services_df = pd.DataFrame(services)

    services_df.to_csv(
        OUTPUT_DIR / "services.csv",
        index=False
    )

    print(f"Generated {len(services_df)} services")

    return services_df


# ============================================================
# 5. GENERATE HISTORICAL SERVICE DATA
# ============================================================

def generate_service_history(customers_df, services_df):

    history = []

    history_id = 1

    customer_ids = customers_df["customer_id"].tolist()

    commission_map = dict(
        zip(
            services_df["service_id"],
            services_df["commission"]
        )
    )

    # Each batch contains 22 completed services.
    # Total simulated commission per batch is INR 200.

    service_batch = (
        ["SRV001"] * 4
        + ["SRV002"] * 5
        + ["SRV003"] * 5
        + ["SRV004"] * 7
        + ["SRV005"]
    )

    random.shuffle(customer_ids)

    for period_index, config in enumerate(PERIOD_CONFIG):

        period = config["period"]

        active_count = config["active_customers"]

        active_customers = customer_ids[:active_count]

        period_start = SIMULATION_END_DATE - timedelta(
            days=89 - period_index * 30
        )

        service_list = (
            service_batch * config["service_batches"]
        )

        random.shuffle(service_list)

        # Ensure every active customer completes
        # at least one service.

        assigned_customers = active_customers.copy()

        remaining = len(service_list) - active_count

        assigned_customers.extend(
            random.choices(active_customers, k=remaining)
        )

        random.shuffle(assigned_customers)

        # Generate successfully completed services.

        for customer_id, service_id in zip(
            assigned_customers,
            service_list
        ):

            service_date = period_start + timedelta(
                days=random.randint(0, 29)
            )

            record = {
                "history_id": f"HIST{history_id:06d}",
                "customer_id": customer_id,
                "service_id": service_id,
                "service_date": service_date.isoformat(),
                "status": "COMPLETED",
                "commission": commission_map[service_id],
                "period": period
            }

            history.append(record)

            history_id += 1

        # Generate 30 failed services per period.
        # Failed services earn zero commission.

        for _ in range(30):

            failed_service = random.choice(service_batch)

            failed_date = period_start + timedelta(
                days=random.randint(0, 29)
            )

            record = {
                "history_id": f"HIST{history_id:06d}",
                "customer_id": random.choice(customer_ids),
                "service_id": failed_service,
                "service_date": failed_date.isoformat(),
                "status": "FAILED",
                "commission": 0,
                "period": period
            }

            history.append(record)

            history_id += 1

    history_df = pd.DataFrame(history)

    history_df = history_df.sort_values(
        ["service_date", "history_id"]
    ).reset_index(drop=True)

    history_df.to_csv(
        OUTPUT_DIR / "service_history.csv",
        index=False
    )

    print(f"Generated {len(history_df)} service records")

    return history_df


# ============================================================
# 6. VALIDATE GENERATED DATASETS
# ============================================================

def validate_data(customers_df, services_df, history_df):

    print("\nValidating generated datasets...")

    # Customer validation

    assert len(customers_df) == TOTAL_CUSTOMERS

    assert customers_df["customer_id"].is_unique

    assert not customers_df.isnull().any().any()

    assert customers_df["followup_consent"].isin(
        ["GRANTED", "DENIED", "UNKNOWN"]
    ).all()

    # Service validation

    assert len(services_df) == 5

    assert services_df["service_id"].is_unique

    assert (services_df["commission"] > 0).all()

    # Service history validation

    assert history_df["history_id"].is_unique

    assert not history_df.isnull().any().any()

    assert history_df["customer_id"].isin(
        customers_df["customer_id"]
    ).all()

    assert history_df["service_id"].isin(
        services_df["service_id"]
    ).all()

    assert history_df["status"].isin(
        ["COMPLETED", "FAILED"]
    ).all()

    # Failed services must earn zero commission.

    failed = history_df[
        history_df["status"] == "FAILED"
    ]

    assert (failed["commission"] == 0).all()

    assert len(failed) == 90

    # Completed service validation

    completed = history_df[
        history_df["status"] == "COMPLETED"
    ]

    assert (completed["commission"] > 0).all()

    # Verify completed service commissions.

    commission_map = services_df.set_index(
        "service_id"
    )["commission"]

    expected_commissions = completed["service_id"].map(
        commission_map
    )

    assert (
        completed["commission"] == expected_commissions
    ).all()

    # Validate business performance.

    summary = completed.groupby("period").agg(
        active_customers=("customer_id", "nunique"),
        completed_services=("history_id", "count"),
        monthly_income=("commission", "sum")
    )

    assert summary["monthly_income"].tolist() == [
        25000, 21000, 17000
    ]

    assert summary["active_customers"].tolist() == [
        480, 420, 350
    ]

    assert summary["completed_services"].tolist() == [
        2750, 2310, 1870
    ]

    print("All dataset validations passed.")

    return summary


# ============================================================
# 7. DISPLAY BUSINESS SUMMARY
# ============================================================

def display_summary(customers_df, history_df, summary):

    print("\n" + "=" * 60)
    print("CSP SAATHI - BUSINESS PERFORMANCE SUMMARY")
    print("=" * 60)

    print("\nCustomer Preview:")
    print(customers_df.head())

    print("\nConsent Distribution:")
    print(
        customers_df["followup_consent"].value_counts()
    )

    print("\nLanguage Distribution:")
    print(
        customers_df["preferred_language"].value_counts()
    )

    print("\nBusiness Performance:")
    print(summary.to_string())

    previous_income = summary.loc["P2", "monthly_income"]

    current_income = summary.loc["P3", "monthly_income"]

    active_customers = summary.loc["P3", "active_customers"]

    inactive_customers = (
        len(customers_df) - active_customers
    )

    income_decline = (
        (previous_income - current_income)
        / previous_income
    ) * 100

    target_income = round(
        current_income * 1.15,
        2
    )

    failed_services = len(
        history_df[history_df["status"] == "FAILED"]
    )

    print("\n" + "=" * 60)
    print("CURRENT BUSINESS STATUS")
    print("=" * 60)

    print(f"Total Customers       : {len(customers_df)}")
    print(f"Active Customers      : {active_customers}")
    print(f"Inactive Customers    : {inactive_customers}")
    print(f"Previous Income       : INR {previous_income:,}")
    print(f"Current Income        : INR {current_income:,}")
    print(f"Income Decline        : {income_decline:.2f}%")
    print(f"Target Income         : INR {target_income:,.2f}")
    print(f"Failed Services       : {failed_services}")

    print("\nSynthetic datasets saved successfully.")

    print(f"Output Directory: {OUTPUT_DIR}")


# ============================================================
# 8. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\nStarting synthetic data generation...\n")

    customers_df = generate_customers()

    services_df = generate_services()

    history_df = generate_service_history(
        customers_df,
        services_df
    )

    summary = validate_data(
        customers_df,
        services_df,
        history_df
    )

    display_summary(
        customers_df,
        history_df,
        summary
    )