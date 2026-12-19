import argparse

from datetime import date

from data.validate_policies import (
    load_policies,
    SIMULATION_DATE
)

from retrieval.document_processor import create_policy_chunks

from retrieval.semantic_search import search_policies


TRUSTED_SOURCE = "data/policies/operating_procedures.json"


REQUIRED_METADATA = {

    "policy_id",

    "title",

    "category",

    "version",

    "status",

    "effective_date",

    "expiry_date",

    "approved_by",

    "rule_number",

    "source"

}


class SourceValidationError(ValueError):

    """
    Raised when retrieved context fails source validation.
    """

    pass


def build_reference_index() -> dict:

    """
    Build a reference index from original validated policies.
    """

    policies = load_policies()

    original_chunks = create_policy_chunks(policies)

    reference_index = {

        chunk["id"]: chunk

        for chunk in original_chunks

    }

    return reference_index


def validate_retrieved_chunk(
    chunk: dict,
    reference_index: dict,
    reference_date: date
) -> dict:

    """
    Validate one retrieved chunk against its original source.
    """

    if not isinstance(chunk, dict):

        raise SourceValidationError(
            "Retrieved chunk must be a dictionary."
        )

    chunk_id = chunk.get("chunk_id")

    document = chunk.get("document")

    metadata = chunk.get("metadata")

    if not isinstance(chunk_id, str) or not chunk_id.strip():

        raise SourceValidationError(
            "Missing or invalid chunk ID."
        )

    if not isinstance(document, str) or not document.strip():

        raise SourceValidationError(
            f"Missing document: {chunk_id}"
        )

    if not isinstance(metadata, dict):

        raise SourceValidationError(
            f"Missing metadata: {chunk_id}"
        )

    missing_fields = REQUIRED_METADATA - set(metadata)

    if missing_fields:

        raise SourceValidationError(
            f"Missing metadata fields in {chunk_id}: "
            f"{sorted(missing_fields)}"
        )

    if metadata["source"] != TRUSTED_SOURCE:

        raise SourceValidationError(
            f"Untrusted source: {chunk_id}"
        )

    if metadata["status"] != "APPROVED":

        raise SourceValidationError(
            f"Policy is not approved: {chunk_id}"
        )

    try:

        effective_date = date.fromisoformat(
            metadata["effective_date"]
        )

        expiry_date = date.fromisoformat(
            metadata["expiry_date"]
        )

    except (ValueError, TypeError) as error:

        raise SourceValidationError(
            f"Invalid date format: {chunk_id}"
        ) from error

    if effective_date > expiry_date:

        raise SourceValidationError(
            f"Invalid policy date range: {chunk_id}"
        )

    if reference_date < effective_date:

        raise SourceValidationError(
            f"Policy is not yet effective: {chunk_id}"
        )

    if reference_date > expiry_date:

        raise SourceValidationError(
            f"Policy has expired: {chunk_id}"
        )

    original = reference_index.get(chunk_id)

    if original is None:

        raise SourceValidationError(
            f"Unknown or outdated chunk: {chunk_id}"
        )

    original_metadata = original["metadata"]

    if metadata["version"] != original_metadata["version"]:

        raise SourceValidationError(
            f"Policy version mismatch: {chunk_id}"
        )

    if metadata["policy_id"] != original_metadata["policy_id"]:

        raise SourceValidationError(
            f"Policy ID mismatch: {chunk_id}"
        )

    if metadata != original_metadata:

        raise SourceValidationError(
            f"Metadata mismatch: {chunk_id}"
        )

    if document != original["document"]:

        raise SourceValidationError(
            f"Document content mismatch: {chunk_id}"
        )

    validated_chunk = {

        **chunk,

        "validation_status": "SOURCE_VALIDATED",

        "validated_on": reference_date.isoformat()

    }

    return validated_chunk


def validate_retrieved_context(
    chunks: list[dict],
    reference_date: date = SIMULATION_DATE
) -> list[dict]:

    """
    Validate every retrieved chunk before returning context.
    """

    if not isinstance(chunks, list) or not chunks:

        raise SourceValidationError(
            "Retrieved context is empty or invalid."
        )

    reference_index = build_reference_index()

    validated_chunks = []

    seen_ids = set()

    for chunk in chunks:

        validated_chunk = validate_retrieved_chunk(
            chunk,
            reference_index,
            reference_date
        )

        chunk_id = validated_chunk["chunk_id"]

        if chunk_id in seen_ids:

            raise SourceValidationError(
                f"Duplicate retrieved chunk: {chunk_id}"
            )

        seen_ids.add(chunk_id)

        validated_chunks.append(validated_chunk)

    return validated_chunks


def retrieve_validated_context(
    query: str,
    top_k: int = 5
) -> list[dict]:

    """
    Perform semantic retrieval followed by source validation.
    """

    retrieved_chunks = search_policies(
        query=query,
        top_k=top_k
    )

    validated_chunks = validate_retrieved_context(
        retrieved_chunks
    )

    return validated_chunks


def display_validation_results(
    query: str,
    chunks: list[dict]
):

    """
    Display validation results.
    """

    print("=" * 70)

    print("CSP SAATHI - SOURCE VALIDATION")

    print("=" * 70)

    print(f"\nQuery: {query}")

    print(f"Simulation Date: {SIMULATION_DATE}")

    print(f"Validated Chunks: {len(chunks)}")

    for chunk in chunks:

        metadata = chunk["metadata"]

        print("\n" + "-" * 70)

        print(f"Chunk ID: {chunk['chunk_id']}")

        print(f"Policy ID: {metadata['policy_id']}")

        print(f"Title: {metadata['title']}")

        print(f"Version: {metadata['version']}")

        print(f"Approval Status: {metadata['status']}")

        print(f"Effective Date: {metadata['effective_date']}")

        print(f"Expiry Date: {metadata['expiry_date']}")

        print(f"Source: {metadata['source']}")

        print(f"Validation: {chunk['validation_status']}")

    print("\n" + "=" * 70)

    print("[PASS] All retrieved sources validated.")

    print("Action authorization has not been granted.")

    print("=" * 70)


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Validate retrieved CSP policies."
    )

    parser.add_argument(
        "--query",
        type=str,
        required=True
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5
    )

    args = parser.parse_args()

    try:

        validated_chunks = retrieve_validated_context(
            query=args.query,
            top_k=args.top_k
        )

        display_validation_results(
            args.query,
            validated_chunks
        )

    except Exception as error:

        print(f"\n[BLOCKED] Source validation failed: {error}")

        raise SystemExit(1)