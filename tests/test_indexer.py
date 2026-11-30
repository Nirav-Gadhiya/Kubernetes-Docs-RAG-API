
from unittest.mock import MagicMock

from app.ingestion.indexer import VectorIndexer


class FakeEmbeddingService:

    def encode_documents(self, texts):
        return [[0.1] * 384 for _ in texts]


def create_test_indexer():

    indexer = VectorIndexer.__new__(VectorIndexer)

    indexer.collection = MagicMock()
    indexer.embedding_service = FakeEmbeddingService()

    return indexer


def sample_chunks():

    return [
        {
            "chunk_id": "chunk_001",
            "page_title": "Kubernetes Pods",
            "heading": "What is a Pod?",
            "source_url": "https://example.com/pods",
            "content": "A Pod is the smallest deployable unit.",
            "embedding_text": "Kubernetes Pods: A Pod is the smallest deployable unit."
        }
    ]


def test_index_chunks_calls_upsert():

    indexer = create_test_indexer()

    chunks = sample_chunks()

    indexer.index_chunks(chunks)

    indexer.collection.upsert.assert_called_once()


def test_index_chunks_uses_chunk_ids():

    indexer = create_test_indexer()

    chunks = sample_chunks()

    indexer.index_chunks(chunks)

    call_args = indexer.collection.upsert.call_args.kwargs

    assert call_args["ids"] == ["chunk_001"]


def test_index_chunks_stores_embeddings():

    indexer = create_test_indexer()

    chunks = sample_chunks()

    indexer.index_chunks(chunks)

    call_args = indexer.collection.upsert.call_args.kwargs

    assert len(call_args["embeddings"]) == 1
    assert len(call_args["embeddings"][0]) == 384


def test_replace_page_chunks_deletes_existing_page():

    indexer = create_test_indexer()

    url = "https://example.com/pods"

    chunks = sample_chunks()

    indexer.replace_page_chunks(url, chunks)

    indexer.collection.delete.assert_called_once_with(
        where={"source_url": url}
    )

    indexer.collection.upsert.assert_called_once()


def test_get_collection_count():

    indexer = create_test_indexer()

    indexer.collection.count.return_value = 10

    assert indexer.get_collection_count() == 10
