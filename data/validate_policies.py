import json
import sys
from datetime import date
from pathlib import Path


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

POLICY_FILE = (
    BASE_DIR
    / "policies"
    / "operating_procedures.json"
)

SIMULATION_DATE = date(2026, 12, 1)


REQUIRED_FIELDS = {
    "policy_id",
    "title",
    "version",
    "category",
    "status",
    "effective_date",
    "expiry_date",
    "approved_by",
    "description",
    "rules"
}


EXPECTED_POLICY_IDS = {
    "POL001",
    "POL002",
    "POL003",
    "POL004",
    "POL005",
    "POL006",
    "POL007"
}


# ============================================================
# 2. LOAD OPERATING PROCEDURES
# ============================================================

def load_policies():

    if not POLICY_FILE.exists():

        raise FileNotFoundError(
            f"Policy file not found: {POLICY_FILE}"
        )

    with open(
        POLICY_FILE,
        "r",
        encoding="utf-8-sig"
    ) as file:

        policies = json.load(file)

    if not isinstance(policies, list):

        raise ValueError(
            "Policy file must contain a JSON array."
        )

    if not policies:

        raise ValueError(
            "Policy file is empty."
        )

    print(f"Loaded {len(policies)} operating policies", file=sys.stderr, flush=True)

    return policies


# ============================================================
# 3. VALIDATE INDIVIDUAL POLICY
# ============================================================

def validate_policy(policy, reference_date):

    if not isinstance(policy, dict):

        raise ValueError(
            "Each policy must be a JSON object."
        )

    missing_fields = REQUIRED_FIELDS - set(policy.keys())

    if missing_fields:

        raise ValueError(
            f"Missing policy fields: {sorted(missing_fields)}"
        )

    text_fields = [
        "policy_id",
        "title",
        "category",
        "status",
        "approved_by",
        "description",
        "effective_date",
        "expiry_date"
    ]

    for field in text_fields:

        if (
            not isinstance(policy[field], str)
            or not policy[field].strip()
        ):

            raise ValueError(
                f"Invalid or empty field: {field}"
            )

    policy_id = policy["policy_id"]

    if (
        type(policy["version"]) is not int
        or policy["version"] < 1
    ):

        raise ValueError(
            f"{policy_id}: Invalid policy version."
        )

    if policy["status"] != "APPROVED":

        raise ValueError(
            f"{policy_id}: Policy is not approved."
        )

    effective_date = date.fromisoformat(
        policy["effective_date"]
    )

    expiry_date = date.fromisoformat(
        policy["expiry_date"]
    )

    if effective_date > expiry_date:

        raise ValueError(
            f"{policy_id}: Invalid policy date range."
        )

    if reference_date < effective_date:

        raise ValueError(
            f"{policy_id}: Policy is not yet effective."
        )

    if reference_date > expiry_date:

        raise ValueError(
            f"{policy_id}: Policy has expired."
        )

    rules = policy["rules"]

    if not isinstance(rules, list) or not rules:

        raise ValueError(
            f"{policy_id}: Operating rules are missing."
        )

    for rule in rules:

        if not isinstance(rule, str) or not rule.strip():

            raise ValueError(
                f"{policy_id}: Invalid operating rule."
            )

    return True


# ============================================================
# 4. VALIDATE COMPLETE POLICY COLLECTION
# ============================================================

def validate_all_policies(policies, reference_date):

    seen_ids = set()

    for policy in policies:

        validate_policy(
            policy,
            reference_date
        )

        policy_id = policy["policy_id"]

        if policy_id in seen_ids:

            raise ValueError(
                f"Duplicate policy ID: {policy_id}"
            )

        seen_ids.add(policy_id)

        print(
            f"[PASS] {policy_id} - {policy['title']}",
            file=sys.stderr,
            flush=True
        )

    missing_policies = EXPECTED_POLICY_IDS - seen_ids

    unexpected_policies = seen_ids - EXPECTED_POLICY_IDS

    if missing_policies:

        raise ValueError(
            f"Missing policies: {sorted(missing_policies)}"
        )

    if unexpected_policies:

        raise ValueError(
            f"Unexpected policies: {sorted(unexpected_policies)}"
        )

    return True


# ============================================================
# 5. DISPLAY POLICY SUMMARY
# ============================================================

def display_policy_summary(policies):

    total_rules = sum(
        len(policy["rules"])
        for policy in policies
    )

    print("\n" + "=" * 60)

    print("CSP SAATHI - POLICY VALIDATION SUMMARY")

    print("=" * 60)

    print(f"Total Policies      : {len(policies)}")

    print(f"Total Rules         : {total_rules}")

    print(f"Reference Date      : {SIMULATION_DATE}")

    print("Validation Status   : PASSED")

    print("Policy Source       : Synthetic")

    print("=" * 60)


# ============================================================
# 6. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\nStarting policy validation...\n")

    try:

        policies = load_policies()

        validate_all_policies(
            policies,
            SIMULATION_DATE
        )

        display_policy_summary(policies)

    except (OSError, ValueError) as error:

        print(f"\n[BLOCKED] Policy validation failed: {error}")

        raise SystemExit(1)