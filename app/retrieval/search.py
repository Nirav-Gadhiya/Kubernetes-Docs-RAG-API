
import logging
import os
from pathlib import Path
from typing import Any

import chromadb
from dotenv import load_dotenv

from app.ingestion.embeddings import EmbeddingService


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

CHROMA_DIRECTORY = Path(
    os.getenv(
        "CHROMA_PERSIST_DIRECTORY",
        str(BASE_DIR / "storage" / "chroma_db")
    )
)

if not CHROMA_DIRECTORY.is_absolute():
    CHROMA_DIRECTORY = BASE_DIR / CHROMA_DIRECTORY

COLLECTION_NAME = os.getenv(
    "CHROMA_COLLECTION_NAME",
    "kubernetes_docs"
)

DEFAULT_TOP_K = int(os.getenv("TOP_K", "5"))

SIMILARITY_THRESHOLD = float(
    os.getenv("SIMILARITY_THRESHOLD", "0.45")
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


class SemanticSearch:

    def __init__(
        self,
        top_k: int = DEFAULT_TOP_K,
        similarity_threshold: float = SIMILARITY_THRESHOLD
    ):
        """
        Initialize ChromaDB and the embedding service.
        """

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        if not 0 <= similarity_threshold <= 1:
            raise ValueError(
                "similarity_threshold must be between 0 and 1."
            )

        self.top_k = top_k
        self.similarity_threshold = similarity_threshold

        if not CHROMA_DIRECTORY.exists():
            raise FileNotFoundError(
                f"ChromaDB directory not found: {CHROMA_DIRECTORY}"
            )

        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIRECTORY)
        )

        try:
            self.collection = self.client.get_collection(
                name=COLLECTION_NAME
            )
        except Exception as exc:
            raise RuntimeError(
                f"ChromaDB collection '{COLLECTION_NAME}' "
                "could not be opened. Run indexing first."
            ) from exc

        self.embedding_service = EmbeddingService()

        logger.info(
            "Semantic search initialized. Collection contains %s records.",
            self.collection.count()
        )

    def search(
        self,
        question: str,
        top_k: int | None = None
    ) -> dict[str, Any]:
        """
        Retrieve the most relevant documentation chunks.

        Results below the configured similarity threshold
        are excluded.
        """

        if not isinstance(question, str):
            raise ValueError("Question must be a string.")

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty.")

        result_limit = top_k if top_k is not None else self.top_k

        if not isinstance(result_limit, int) or result_limit < 1:
            raise ValueError("top_k must be a positive integer.")

        collection_count = self.collection.count()

        if collection_count == 0:
            return {
                "question": question,
                "results": [],
                "has_relevant_results": False,
                "message": "The knowledge base is empty."
            }

        result_limit = min(result_limit, collection_count)

        # Convert the user's question into a vector.
        query_embedding = self.embedding_service.encode_query(
            question
        )

        # Search ChromaDB using the query vector.
        response = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=result_limit,
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        ids = response["ids"][0]
        documents = response["documents"][0]
        metadatas = response["metadatas"][0]
        distances = response["distances"][0]

        results = []

        for chunk_id, content, metadata, distance in zip(
            ids,
            documents,
            metadatas,
            distances
        ):

            # ChromaDB returns cosine distance.
            similarity = 1.0 - float(distance)

            # Exclude results below the threshold.
            if similarity < self.similarity_threshold:
                continue

            results.append({
                "chunk_id": chunk_id,
                "content": content,
                "page_title": metadata.get("page_title", ""),
                "heading": metadata.get("heading", ""),
                "source_url": metadata.get("source_url", ""),
                "chunk_index": metadata.get("chunk_index", 0),
                "distance": round(float(distance), 4),
                "similarity": round(similarity, 4)
            })

        logger.info(
            "Retrieved %s relevant chunks for the question.",
            len(results)
        )

        return {
            "question": question,
            "results": results,
            "has_relevant_results": len(results) > 0,
            "message": (
                "Relevant documentation found."
                if results
                else "No sufficiently relevant documentation found."
            )
        }


def run_search_test():

    search_service = SemanticSearch()

    test_questions = [
        "What is a Kubernetes Pod?",
        "How do liveness and readiness probes work?",
        "What is the difference between a ConfigMap and a Secret?"
    ]

    for question in test_questions:

        print("\n" + "=" * 80)
        print("QUESTION:", question)
        print("=" * 80)

        response = search_service.search(question)

        if not response["results"]:
            print(response["message"])
            continue

        for index, result in enumerate(
            response["results"],
            start=1
        ):

            print(f"\nResult {index}")
            print("Page:", result["page_title"])
            print("Section:", result["heading"])
            print("Similarity:", result["similarity"])
            print("Source:", result["source_url"])
            print("Content:")
            print(result["content"][:700])


if __name__ == "__main__":
    run_search_test()
