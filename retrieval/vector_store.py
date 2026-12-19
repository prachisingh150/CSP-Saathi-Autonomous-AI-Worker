import argparse
import os

from pathlib import Path

import chromadb

from dotenv import load_dotenv

from retrieval.document_processor import process_documents

from retrieval.embeddings import (
    generate_embeddings,
    EXPECTED_DIMENSION
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


CHROMA_DIRECTORY = (
    PROJECT_ROOT
    / os.getenv(
        "CHROMA_PERSIST_DIRECTORY",
        "./chroma_db"
    )
).resolve()


COLLECTION_NAME = "csp_operating_policies"


def get_chroma_client():

    """
    Initialize a persistent ChromaDB client.
    """

    CHROMA_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True
    )

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIRECTORY)
    )

    return client


def get_policy_collection():

    """
    Create or retrieve the policy collection.
    """

    client = get_chroma_client()

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None
    )

    return collection


def verify_vector_store(collection, chunks):

    """
    Verify stored IDs, documents, metadata
    and embedding dimensions.
    """

    expected = {
        chunk["id"]: chunk
        for chunk in chunks
    }

    stored = collection.get(
        include=[
            "documents",
            "metadatas",
            "embeddings"
        ]
    )

    stored_ids = set(stored["ids"])

    expected_ids = set(expected)

    if stored_ids != expected_ids:

        missing_ids = expected_ids - stored_ids

        extra_ids = stored_ids - expected_ids

        raise ValueError(
            f"Vector store mismatch. "
            f"Missing IDs: {sorted(missing_ids)}. "
            f"Unexpected IDs: {sorted(extra_ids)}"
        )

    for index, chunk_id in enumerate(stored["ids"]):

        original = expected[chunk_id]

        if stored["documents"][index] != original["document"]:

            raise ValueError(
                f"Document mismatch: {chunk_id}"
            )

        if stored["metadatas"][index] != original["metadata"]:

            raise ValueError(
                f"Metadata mismatch: {chunk_id}"
            )

        embedding = stored["embeddings"][index]

        if len(embedding) != EXPECTED_DIMENSION:

            raise ValueError(
                f"Invalid embedding dimension: {chunk_id}"
            )

    print("\n[PASS] All chunk IDs verified.")

    print("[PASS] All documents verified.")

    print("[PASS] All metadata verified.")

    print("[PASS] All embedding dimensions verified.")

    print(f"Total stored chunks: {collection.count()}")


def index_documents():

    """
    Generate embeddings and store policy chunks
    inside ChromaDB.
    """

    print("=" * 60)

    print("CSP SAATHI - VECTOR DATABASE INDEXING")

    print("=" * 60)

    chunks = process_documents()

    collection = get_policy_collection()

    previous_count = collection.count()

    print(f"\nCollection: {COLLECTION_NAME}")

    print(f"Database path: {CHROMA_DIRECTORY}")

    print(f"Existing records: {previous_count}")

    ids = [
        chunk["id"]
        for chunk in chunks
    ]

    documents = [
        chunk["document"]
        for chunk in chunks
    ]

    metadatas = [
        chunk["metadata"]
        for chunk in chunks
    ]

    print("\nGenerating document embeddings...")

    embeddings = generate_embeddings(documents)

    print(f"Generated embeddings: {len(embeddings)}")

    print(f"Embedding dimension: {len(embeddings[0])}")

    print("\nStoring documents in ChromaDB...")

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )

    current_count = collection.count()

    print(f"Previous record count: {previous_count}")

    print(f"Current record count: {current_count}")

    print(
        f"Net new records: {current_count - previous_count}"
    )

    verify_vector_store(collection, chunks)

    print("\n" + "=" * 60)

    print("[PASS] Vector indexing successful.")

    print("=" * 60)


def verify_persistence():

    """
    Read existing data without regenerating embeddings.
    """

    client = get_chroma_client()

    collection = client.get_collection(
        name=COLLECTION_NAME,
        embedding_function=None
    )

    chunks = process_documents()

    verify_vector_store(collection, chunks)

    print("\n[PASS] Persistence verification successful.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--verify",
        action="store_true"
    )

    args = parser.parse_args()

    try:

        if args.verify:

            verify_persistence()

        else:

            index_documents()

    except Exception as error:

        print(f"\n[FAILED] Vector store error: {error}")

        raise SystemExit(1)