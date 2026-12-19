from copy import deepcopy

from datetime import timedelta

import pytest

from data.validate_policies import SIMULATION_DATE

from retrieval.source_validator import (
    SourceValidationError,
    build_reference_index,
    validate_retrieved_context
)


@pytest.fixture
def valid_chunk():

    """
    Create a valid retrieved chunk from original policies.
    """

    reference_index = build_reference_index()

    original = next(iter(reference_index.values()))

    return {

        "rank": 1,

        "chunk_id": original["id"],

        "document": original["document"],

        "metadata": deepcopy(original["metadata"]),

        "distance": 0.25

    }


def test_valid_context(valid_chunk):

    result = validate_retrieved_context(
        [valid_chunk]
    )

    assert len(result) == 1

    assert result[0]["validation_status"] == "SOURCE_VALIDATED"


def test_empty_context():

    with pytest.raises(
        SourceValidationError,
        match="empty or invalid"
    ):

        validate_retrieved_context([])


def test_missing_metadata(valid_chunk):

    chunk = deepcopy(valid_chunk)

    del chunk["metadata"]["version"]

    with pytest.raises(
        SourceValidationError,
        match="Missing metadata fields"
    ):

        validate_retrieved_context([chunk])


def test_expired_policy(valid_chunk):

    chunk = deepcopy(valid_chunk)

    yesterday = SIMULATION_DATE - timedelta(days=1)

    chunk["metadata"]["expiry_date"] = yesterday.isoformat()

    with pytest.raises(
        SourceValidationError,
        match="Policy has expired"
    ):

        validate_retrieved_context([chunk])


def test_future_policy(valid_chunk):

    chunk = deepcopy(valid_chunk)

    tomorrow = SIMULATION_DATE + timedelta(days=1)

    chunk["metadata"]["effective_date"] = tomorrow.isoformat()

    with pytest.raises(
        SourceValidationError,
        match="not yet effective"
    ):

        validate_retrieved_context([chunk])


def test_unapproved_policy(valid_chunk):

    chunk = deepcopy(valid_chunk)

    chunk["metadata"]["status"] = "DRAFT"

    with pytest.raises(
        SourceValidationError,
        match="not approved"
    ):

        validate_retrieved_context([chunk])


def test_untrusted_source(valid_chunk):

    chunk = deepcopy(valid_chunk)

    chunk["metadata"]["source"] = "unknown_source.json"

    with pytest.raises(
        SourceValidationError,
        match="Untrusted source"
    ):

        validate_retrieved_context([chunk])


def test_incorrect_version(valid_chunk):

    chunk = deepcopy(valid_chunk)

    chunk["metadata"]["version"] += 1

    with pytest.raises(
        SourceValidationError,
        match="version mismatch"
    ):

        validate_retrieved_context([chunk])


def test_modified_document(valid_chunk):

    chunk = deepcopy(valid_chunk)

    chunk["document"] = (
        "Customer consent is not required."
    )

    with pytest.raises(
        SourceValidationError,
        match="Document content mismatch"
    ):

        validate_retrieved_context([chunk])


def test_duplicate_chunk(valid_chunk):

    duplicate = deepcopy(valid_chunk)

    with pytest.raises(
        SourceValidationError,
        match="Duplicate retrieved chunk"
    ):

        validate_retrieved_context(
            [valid_chunk, duplicate]
        )


def test_unknown_chunk_id(valid_chunk):

    chunk = deepcopy(valid_chunk)

    chunk["chunk_id"] = "POL999_V1_R001"

    with pytest.raises(
        SourceValidationError,
        match="Unknown or outdated chunk"
    ):

        validate_retrieved_context([chunk])


def test_mixed_valid_invalid_context(valid_chunk):

    invalid_chunk = deepcopy(valid_chunk)

    invalid_chunk["metadata"]["status"] = "REJECTED"

    with pytest.raises(
        SourceValidationError,
        match="not approved"
    ):

        validate_retrieved_context(
            [valid_chunk, invalid_chunk]
        )