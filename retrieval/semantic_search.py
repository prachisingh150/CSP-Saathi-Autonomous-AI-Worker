import argparse

from math import isfinite

from retrieval.embeddings import generate_embeddings

from retrieval.vector_store import (
    get_chroma_client,
    COLLECTION_NAME
)


DEFAULT_TOP_K = 5

MAX_TOP_K = 10


def validate_query(query: str, top_k: int):

    """
    Validate the search query and retrieval limit.
    """

    if not isinstance(query, str):

        raise ValueError(
            "Query must be a string."
        )

    if not query.strip():

        raise ValueError(
            "Query cannot be empty."
        )

    if isinstance(top_k, bool) or not isinstance(top_k, int):

        raise ValueError(
            "top_k must be an integer."
        )

    if not 1 <= top_k <= MAX_TOP_K:

        raise ValueError(
            f"top_k must be between 1 and {MAX_TOP_K}."
        )


def search_policies(
    query: str,
    top_k: int = DEFAULT_TOP_K
) -> list[dict]:

    """
    Retrieve semantically similar operating policy chunks.
    """

    validate_query(query, top_k)

    query = query.strip()

    client = get_chroma_client()

    collection = client.get_collection(
        name=COLLECTION_NAME,
        embedding_function=None
    )

    total_records = collection.count()

    if total_records == 0:

        raise ValueError(
            "Policy collection is empty."
        )

    result_limit = min(top_k, total_records)

    query_embedding = generate_embeddings(
        [query]
    )

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=result_limit,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    ids = results["ids"][0]

    documents = results["documents"][0]

    metadatas = results["metadatas"][0]

    distances = results["distances"][0]

    if not ids:

        raise ValueError(
            "No policy chunks retrieved."
        )

    if not (
        len(ids)
        == len(documents)
        == len(metadatas)
        == len(distances)
    ):

        raise ValueError(
            "Inconsistent retrieval results."
        )

    retrieved_chunks = []

    for index, chunk_id in enumerate(ids):

        distance = float(distances[index])

        if not isfinite(distance):

            raise ValueError(
                f"Invalid distance for {chunk_id}"
            )

        metadata = metadatas[index]

        if not metadata or not documents[index]:

            raise ValueError(
                f"Incomplete result for {chunk_id}"
            )

        chunk = {

            "rank": index + 1,

            "chunk_id": chunk_id,

            "document": documents[index],

            "metadata": metadata,

            "distance": distance

        }

        retrieved_chunks.append(chunk)

    return retrieved_chunks


def display_results(query: str, results: list[dict]):

    """
    Display retrieved policy chunks and their sources.
    """

    print("=" * 70)

    print("CSP SAATHI - SEMANTIC POLICY SEARCH")

    print("=" * 70)

    print(f"\nQuery: {query}")

    print(f"Retrieved chunks: {len(results)}")

    for result in results:

        metadata = result["metadata"]

        print("\n" + "-" * 70)

        print(f"Rank: {result['rank']}")

        print(f"Chunk ID: {result['chunk_id']}")

        print(f"Policy ID: {metadata['policy_id']}")

        print(f"Title: {metadata['title']}")

        print(f"Version: {metadata['version']}")

        print(f"Status: {metadata['status']}")

        print(f"Rule Number: {metadata['rule_number']}")

        print(f"Source: {metadata['source']}")

        print(f"Distance: {result['distance']:.4f}")

        print("\nRetrieved Document:")

        print(result["document"])

    print("\n" + "=" * 70)

    print("[PASS] Semantic search executed successfully.")

    print("Retrieved policies require validation before use.")

    print("=" * 70)


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Search CSP operating policies."
    )

    parser.add_argument(
        "--query",
        type=str,
        required=True
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K
    )

    args = parser.parse_args()

    try:

        results = search_policies(
            query=args.query,
            top_k=args.top_k
        )

        display_results(
            args.query,
            results
        )

    except Exception as error:

        print(f"\n[FAILED] Semantic search error: {error}")

        raise SystemExit(1)