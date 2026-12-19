class ReviewRequired(ValueError):

    """
    Raised when policy context requires human review.
    """

    pass


RULES = {

    "POL002_V1_R006": {

        "Human approval is required before recording a simulated reminder.": True,

        "Human approval is not required before recording a simulated reminder.": False,

    },

    "POL004_V1_R003": {

        "Customer-specific simulated reminder execution requires explicit human approval.": True,

        "Customer-specific simulated reminder execution does not require human approval.": False,

    },

}


def check_reminder_approval(chunks):

    """
    Check missing and contradictory reminder approval rules.
    """

    decisions = {}

    for chunk in chunks:

        key = chunk["chunk_id"]

        if key not in RULES:

            continue

        if key in decisions:

            raise ReviewRequired(
                f"Duplicate rule {key}"
            )

        rule = chunk["document"].partition(
            "\nRule: "
        )[2].strip()

        decision = RULES[key].get(rule)

        if decision is None:

            raise ReviewRequired(
                f"Unrecognized wording in {key}"
            )

        decisions[key] = decision

    missing = RULES.keys() - decisions.keys()

    if missing:

        raise ReviewRequired(
            f"Missing rules {sorted(missing)}"
        )

    if len(set(decisions.values())) > 1:

        raise ReviewRequired(
            "Conflicting approval rules"
        )

    if not all(decisions.values()):

        raise ReviewRequired(
            "Approval requirement changed"
        )

    return "HUMAN_APPROVAL_REQUIRED"


def validate_reminder_context(chunks):

    """
    Validate original sources before checking conflicts.
    """

    from retrieval.source_validator import (
        validate_retrieved_context
    )

    verified = validate_retrieved_context(chunks)

    return check_reminder_approval(verified)