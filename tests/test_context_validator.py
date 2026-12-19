import pytest

from retrieval.context_validator import (
    ReviewRequired,
    check_reminder_approval,
    validate_reminder_context
)

from retrieval.source_validator import build_reference_index


@pytest.fixture
def pair():

    index = build_reference_index()

    return [

        {
            **index[key],
            "chunk_id": key
        }

        for key in (
            "POL002_V1_R006",
            "POL004_V1_R003"
        )

    ]


def test_agreement(pair):

    assert validate_reminder_context(pair) == (
        "HUMAN_APPROVAL_REQUIRED"
    )


def test_missing_rule(pair):

    with pytest.raises(
        ReviewRequired,
        match="Missing rules"
    ):

        validate_reminder_context(pair[:1])


def test_conflict(pair):

    pair[0]["document"] = pair[0]["document"].replace(
        "is required",
        "is not required"
    )

    with pytest.raises(
        ReviewRequired,
        match="Conflicting"
    ):

        check_reminder_approval(pair)


def test_unknown_wording(pair):

    pair[1]["document"] += " Exceptions may apply."

    with pytest.raises(
        ReviewRequired,
        match="Unrecognized"
    ):

        check_reminder_approval(pair)