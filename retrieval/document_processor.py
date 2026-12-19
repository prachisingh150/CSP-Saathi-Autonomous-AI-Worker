from data.validate_policies import (
    load_policies,
    validate_all_policies,
    SIMULATION_DATE
)


def create_policy_chunks(policies: list[dict]) -> list[dict]:

    """
    Convert validated operating policies into
    individual rule-based document chunks.
    """

    validate_all_policies(
        policies,
        SIMULATION_DATE
    )

    chunks = []

    chunk_ids = set()

    for policy in policies:

        policy_id = policy["policy_id"]

        title = policy["title"]

        description = policy["description"]

        version = policy["version"]

        rules = policy["rules"]

        for rule_number, rule in enumerate(rules, start=1):

            if not isinstance(rule, str) or not rule.strip():

                raise ValueError(
                    f"Invalid rule in policy {policy_id}"
                )

            chunk_id = (
                f"{policy_id}_V{version}_R{rule_number:03d}"
            )

            if chunk_id in chunk_ids:

                raise ValueError(
                    f"Duplicate chunk ID: {chunk_id}"
                )

            chunk_ids.add(chunk_id)

            document_text = (
                f"Policy: {title}\n"
                f"Description: {description}\n"
                f"Rule: {rule.strip()}"
            )

            metadata = {

                "policy_id": policy_id,

                "title": title,

                "category": policy["category"],

                "version": version,

                "status": policy["status"],

                "effective_date": policy["effective_date"],

                "expiry_date": policy["expiry_date"],

                "approved_by": policy["approved_by"],

                "rule_number": rule_number,

                "source": "data/policies/operating_procedures.json"

            }

            chunk = {

                "id": chunk_id,

                "document": document_text,

                "metadata": metadata

            }

            chunks.append(chunk)

    if not chunks:

        raise ValueError("No document chunks generated.")

    return chunks


def process_documents():

    """
    Load, validate and process operating policies.
    """

    policies = load_policies()

    chunks = create_policy_chunks(policies)

    expected_chunks = sum(
        len(policy["rules"])
        for policy in policies
    )

    if len(chunks) != expected_chunks:

        raise ValueError(
            "Generated chunk count does not match rule count."
        )

    print("=" * 60)

    print("CSP SAATHI - DOCUMENT PROCESSING")

    print("=" * 60)

    print(f"\nTotal Policies: {len(policies)}")

    print(f"Total Rules: {expected_chunks}")

    print(f"Total Chunks: {len(chunks)}")

    print("\nSAMPLE DOCUMENT CHUNK")

    print("-" * 60)

    sample_chunk = chunks[0]

    print(f"\nChunk ID: {sample_chunk['id']}")

    print("\nDocument:")

    print(sample_chunk["document"])

    print("\nMetadata:")

    for key, value in sample_chunk["metadata"].items():

        print(f"{key}: {value}")

    print("\n" + "=" * 60)

    print("[PASS] Document processing successful.")

    print("=" * 60)

    return chunks


if __name__ == "__main__":

    try:

        process_documents()

    except Exception as error:

        print(f"\n[FAILED] Document processing error: {error}")

        raise SystemExit(1)