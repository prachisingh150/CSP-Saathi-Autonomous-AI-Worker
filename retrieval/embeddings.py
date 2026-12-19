from functools import lru_cache

from chromadb.utils.embedding_functions import (
    DefaultEmbeddingFunction
)


EMBEDDING_MODEL = "all-MiniLM-L6-v2"

EXPECTED_DIMENSION = 384


@lru_cache(maxsize=1)
def get_embedding_function():
    """
    Initialize and reuse the local embedding function.
    """

    return DefaultEmbeddingFunction()


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Convert a list of text documents into numerical vectors.
    """

    if not isinstance(texts, list) or not texts:
        raise ValueError(
            "Input must be a non-empty list of strings."
        )

    for text in texts:

        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                "Each document must be a non-empty string."
            )

    embedding_function = get_embedding_function()

    embeddings = embedding_function(texts)

    if len(embeddings) != len(texts):
        raise ValueError(
            "Embedding count does not match document count."
        )

    vectors = []

    for embedding in embeddings:

        if len(embedding) != EXPECTED_DIMENSION:
            raise ValueError(
                f"Unexpected embedding dimension: "
                f"{len(embedding)}"
            )

        vectors.append(
            [float(value) for value in embedding]
        )

    return vectors


def test_embedding_model():
    """
    Verify local embedding generation.
    """

    print("=" * 60)
    print("CSP SAATHI - EMBEDDING MODEL TEST")
    print("=" * 60)

    sample_documents = [

        "Customer consent is required before follow-up communication.",

        "Inactive customers may be considered for reactivation.",

        "Financial transactions require human approval."

    ]

    print(f"\nEmbedding Model: {EMBEDDING_MODEL}")

    print(f"Total Documents: {len(sample_documents)}")

    print("\nGenerating embeddings...")

    embeddings = generate_embeddings(sample_documents)

    for index, embedding in enumerate(embeddings, start=1):

        print(f"\nDocument {index}")

        print(f"Embedding Dimension: {len(embedding)}")

        print(f"First 5 Values: {embedding[:5]}")

    print("\n" + "=" * 60)

    print("[PASS] Embedding generation successful.")

    print("=" * 60)


if __name__ == "__main__":

    try:

        test_embedding_model()

    except Exception as error:

        print(f"\n[FAILED] Embedding Error: {error}")

        raise SystemExit(1)