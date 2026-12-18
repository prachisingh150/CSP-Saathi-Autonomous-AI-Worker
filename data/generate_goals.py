from datetime import date, timedelta
from pathlib import Path

import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "synthetic"

SIMULATION_END_DATE = date(2026, 11, 30)

GOAL_START_DATE = SIMULATION_END_DATE + timedelta(days=1)

GOAL_DURATION = 30

GOAL_END_DATE = GOAL_START_DATE + timedelta(
    days=GOAL_DURATION - 1
)

INCOME_GROWTH_PERCENT = 15

TARGET_ACTIVE_CUSTOMERS = 400

TARGET_UNRESOLVED_REQUESTS = 15


# ============================================================
# 2. LOAD EXISTING DATASETS
# ============================================================

def load_business_data():

    history_df = pd.read_csv(
        DATA_DIR / "service_history.csv",
        parse_dates=["service_date"]
    )

    requests_df = pd.read_csv(
        DATA_DIR / "service_requests.csv",
        parse_dates=["request_date", "resolved_date"]
    )

    print(f"Loaded {len(history_df)} service records")

    print(f"Loaded {len(requests_df)} service requests")

    return history_df, requests_df


# ============================================================
# 3. CALCULATE BUSINESS BASELINE
# ============================================================

def calculate_baseline(history_df, requests_df):

    end_date = pd.Timestamp(SIMULATION_END_DATE)

    start_date = end_date - pd.Timedelta(days=29)

    completed_services = history_df[

        (history_df["status"] == "COMPLETED")

        & (history_df["service_date"] >= start_date)

        & (history_df["service_date"] <= end_date)

    ]

    if completed_services.empty:

        raise ValueError(
            "No completed services found in baseline period."
        )

    monthly_income = int(
        completed_services["commission"].sum()
    )

    active_customers = int(
        completed_services["customer_id"].nunique()
    )

    unresolved_requests = requests_df[

        (requests_df["request_date"] <= end_date)

        & (

            requests_df["resolved_date"].isna()

            | (requests_df["resolved_date"] > end_date)

        )

    ]

    pending_count = len(unresolved_requests)

    baseline = {
        "monthly_income": monthly_income,
        "active_customers": active_customers,
        "unresolved_requests": pending_count
    }

    return baseline


# ============================================================
# 4. GENERATE BUSINESS GOALS
# ============================================================

def generate_business_goals(baseline):

    income_target = round(
        baseline["monthly_income"]
        * (1 + INCOME_GROWTH_PERCENT / 100),
        2
    )

    goals = [

        {
            "goal_id": "GOAL001",
            "goal_name": "Increase Monthly Income",
            "metric": "monthly_income",
            "baseline_value": baseline["monthly_income"],
            "target_value": income_target,
            "comparison": ">=",
            "unit": "INR",
            "start_date": GOAL_START_DATE,
            "end_date": GOAL_END_DATE
        },

        {
            "goal_id": "GOAL002",
            "goal_name": "Increase Active Customers",
            "metric": "active_customers",
            "baseline_value": baseline["active_customers"],
            "target_value": TARGET_ACTIVE_CUSTOMERS,
            "comparison": ">=",
            "unit": "COUNT",
            "start_date": GOAL_START_DATE,
            "end_date": GOAL_END_DATE
        },

        {
            "goal_id": "GOAL003",
            "goal_name": "Reduce Unresolved Requests",
            "metric": "unresolved_requests",
            "baseline_value": baseline["unresolved_requests"],
            "target_value": TARGET_UNRESOLVED_REQUESTS,
            "comparison": "<=",
            "unit": "COUNT",
            "start_date": GOAL_START_DATE,
            "end_date": GOAL_END_DATE
        }

    ]

    goals_df = pd.DataFrame(goals)

    return goals_df


# ============================================================
# 5. CALCULATE REQUIRED IMPROVEMENT
# ============================================================

def calculate_required_improvement(goals_df):

    goals_df = goals_df.copy()

    improvements = []

    for _, goal in goals_df.iterrows():

        baseline = goal["baseline_value"]

        target = goal["target_value"]

        comparison = goal["comparison"]

        if comparison == ">=":

            required_improvement = max(
                0,
                target - baseline
            )

        elif comparison == "<=":

            required_improvement = max(
                0,
                baseline - target
            )

        else:

            raise ValueError(
                f"Invalid comparison: {comparison}"
            )

        improvements.append(required_improvement)

    goals_df["required_improvement"] = improvements

    return goals_df


# ============================================================
# 6. VALIDATE BUSINESS GOALS
# ============================================================

def validate_goals(goals_df):

    print("\nValidating business goals...")

    assert len(goals_df) == 3

    assert goals_df["goal_id"].is_unique

    assert goals_df["metric"].is_unique

    assert not goals_df.isnull().any().any()

    assert goals_df["comparison"].isin(
        [">=", "<="]
    ).all()

    assert (goals_df["baseline_value"] >= 0).all()

    assert (goals_df["target_value"] >= 0).all()

    assert (
        goals_df["required_improvement"] >= 0
    ).all()

    assert (
        goals_df["end_date"] >= goals_df["start_date"]
    ).all()

    assert (
        GOAL_END_DATE - GOAL_START_DATE
    ).days + 1 == GOAL_DURATION

    print("All business goal validations passed.")


# ============================================================
# 7. DISPLAY BUSINESS GOALS
# ============================================================

def display_goals(goals_df):

    print("\n" + "=" * 65)

    print("CSP SAATHI - BUSINESS GOALS")

    print("=" * 65)

    for _, goal in goals_df.iterrows():

        print(f"\nGoal ID: {goal['goal_id']}")

        print(f"Goal Name: {goal['goal_name']}")

        print(f"Baseline: {goal['baseline_value']}")

        print(f"Target: {goal['target_value']}")

        print(
            f"Required Improvement: "
            f"{goal['required_improvement']}"
        )

        print(f"Comparison: {goal['comparison']}")

        print(f"Unit: {goal['unit']}")

        print(f"Start Date: {goal['start_date']}")

        print(f"End Date: {goal['end_date']}")

        print("-" * 65)


# ============================================================
# 8. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\nStarting business goal generation...\n")

    history_df, requests_df = load_business_data()

    baseline = calculate_baseline(
        history_df,
        requests_df
    )

    goals_df = generate_business_goals(baseline)

    goals_df = calculate_required_improvement(
        goals_df
    )

    validate_goals(goals_df)

    goals_df.to_csv(
        DATA_DIR / "business_goals.csv",
        index=False
    )

    print("\nBusiness goals saved successfully.")

    display_goals(goals_df)