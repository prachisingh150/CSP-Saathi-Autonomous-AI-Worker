from copy import deepcopy
from datetime import date

import pytest

from data.validate_policies import (
    load_policies,
    validate_policy,
    validate_all_policies,
    SIMULATION_DATE
)


# ============================================================
# 1. LOAD POLICIES
# ============================================================

@pytest.fixture
def policies():

    return load_policies()


@pytest.fixture
def sample_policy(policies):

    return deepcopy(policies[0])


# ============================================================
# 2. SUCCESSFUL VALIDATION
# ============================================================

def test_policy_count(policies):

    assert len(policies) == 7


def test_valid_policy(sample_policy):

    assert validate_policy(
        sample_policy,
        SIMULATION_DATE
    ) is True


def test_all_policies(policies):

    assert validate_all_policies(
        policies,
        SIMULATION_DATE
    ) is True


# ============================================================
# 3. FAILURE SCENARIOS
# ============================================================

def test_expired_policy(sample_policy):

    sample_policy["expiry_date"] = "2026-10-31"

    with pytest.raises(ValueError, match="expired"):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )


def test_unapproved_policy(sample_policy):

    sample_policy["status"] = "DRAFT"

    with pytest.raises(ValueError, match="not approved"):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )


def test_missing_policy_field(sample_policy):

    del sample_policy["expiry_date"]

    with pytest.raises(ValueError, match="Missing"):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )


def test_empty_rules(sample_policy):

    sample_policy["rules"] = []

    with pytest.raises(ValueError):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )


def test_invalid_version(sample_policy):

    sample_policy["version"] = 0

    with pytest.raises(ValueError):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )


def test_future_policy(sample_policy):

    sample_policy["effective_date"] = "2027-01-01"

    with pytest.raises(
        ValueError,
        match="not yet effective"
    ):

        validate_policy(
            sample_policy,
            date(2026, 12, 1)
        )


def test_duplicate_policy(policies):

    duplicate = deepcopy(policies[0])

    policies.append(duplicate)

    with pytest.raises(ValueError, match="Duplicate"):

        validate_all_policies(
            policies,
            SIMULATION_DATE
        )


def test_missing_required_policy(policies):

    policies.pop()

    with pytest.raises(ValueError, match="Missing policies"):

        validate_all_policies(
            policies,
            SIMULATION_DATE
        )


def test_invalid_date_range(sample_policy):

    sample_policy["effective_date"] = "2027-10-01"

    sample_policy["expiry_date"] = "2027-01-01"

    with pytest.raises(ValueError, match="date range"):

        validate_policy(
            sample_policy,
            SIMULATION_DATE
        )