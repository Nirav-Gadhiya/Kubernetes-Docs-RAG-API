
import logging
from pathlib import Path
from typing import Any

import chromadb

from app.ingestion.embeddings import EmbeddingService, load_chunks


BASE_DIR = Path(__file__).resolve().parents[2]

CHROMA_DIRECTORY = BASE_DIR / "storage" / "chroma_db"
COLLECTION_NAME = "kubernetes_docs"

BATCH_SIZE = 100

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


class VectorIndexer:

    def __init__(self):
        """
        Initialize persistent ChromaDB storage.
        """

        CHROMA_DIRECTORY.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIRECTORY)
        )

        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}
        )

        self.embedding_service = EmbeddingService()

        logger.info(
            "ChromaDB initialized. Collection: %s",
            COLLECTION_NAME
        )

    @staticmethod
    def prepare_metadata(chunk: dict[str, Any]) -> dict[str, Any]:
        """
        ChromaDB metadata supports simple scalar values.
        """

        return {
            "page_title": str(chunk.get("page_title", "")),
            "heading": str(chunk.get("heading", "")),
            "source_url": str(chunk.get("source_url", "")),
            "content_hash": str(chunk.get("content_hash", "")),
            "chunk_index": int(chunk.get("chunk_index", 0))
        }

    def index_chunks(self, chunks: list[dict[str, Any]]) -> int:
        """
        Generate embeddings and insert/update chunks.

        Returns the number of indexed chunks.
        """

        if not chunks:
            logger.warning("No chunks available for indexing.")
            return 0

        indexed_count = 0

        for start in range(0, len(chunks), BATCH_SIZE):

            batch = chunks[start:start + BATCH_SIZE]

            ids = [
                str(chunk["chunk_id"])
                for chunk in batch
            ]

            documents = [
                str(chunk["content"])
                for chunk in batch
            ]

            metadatas = [
                self.prepare_metadata(chunk)
                for chunk in batch
            ]

            embeddings = self.embedding_service.encode_documents(batch)

            self.collection.upsert(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings
            )

            indexed_count += len(batch)

            logger.info(
                "Indexed %s / %s chunks",
                indexed_count,
                len(chunks)
            )

        return indexed_count

    def replace_page_chunks(
        self,
        source_url: str,
        chunks: list[dict[str, Any]]
    ) -> int:
        """
        Replace all indexed chunks belonging to one successfully
        processed page.

        Do not call this for pages that failed scraping.
        """

        page_chunks = [
            chunk for chunk in chunks
            if chunk.get("source_url") == source_url
        ]

        if not page_chunks:
            logger.warning(
                "No chunks found for page: %s",
                source_url
            )
            return 0

        # Generate embeddings before deleting existing records.
        embeddings = self.embedding_service.encode_documents(
            page_chunks
        )

        # Remove old chunks belonging to this page.
        self.collection.delete(
            where={"source_url": source_url}
        )

        # Insert the latest page content.
        self.collection.upsert(
            ids=[str(chunk["chunk_id"]) for chunk in page_chunks],
            documents=[str(chunk["content"]) for chunk in page_chunks],
            metadatas=[
                self.prepare_metadata(chunk)
                for chunk in page_chunks
            ],
            embeddings=embeddings
        )

        logger.info(
            "Replaced %s chunks for %s",
            len(page_chunks),
            source_url
        )

        return len(page_chunks)

    def get_collection_count(self) -> int:
        return self.collection.count()


def run_indexing():

    logger.info("Loading document chunks...")

    chunks = load_chunks()

    if not chunks:
        logger.error("No chunks found. Run chunking first.")
        return

    logger.info("Total chunks loaded: %s", len(chunks))

    indexer = VectorIndexer()

    indexed_count = indexer.index_chunks(chunks)

    logger.info("========== INDEXING SUMMARY ==========")
    logger.info("Chunks processed: %s", indexed_count)
    logger.info(
        "Total records in ChromaDB: %s",
        indexer.get_collection_count()
    )


if __name__ == "__main__":
    run_indexing()
