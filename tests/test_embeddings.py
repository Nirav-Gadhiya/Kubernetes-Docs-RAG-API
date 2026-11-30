
import pytest

from app.ingestion.embeddings import EmbeddingService


def test_prepare_document_text():

    chunk = {
        "page_title": "Pods",
        "heading": "Pod Lifecycle",
        "content": "A Pod has different lifecycle phases.",
        "embedding_text": (
            "Document: Pods\n"
            "Section: Pod Lifecycle\n\n"
            "A Pod has different lifecycle phases."
        )
    }

    result = EmbeddingService.prepare_document_text(chunk)

    assert "Document: Pods" in result
    assert "Pod Lifecycle" in result


def test_prepare_document_text_fallback():

    chunk = {
        "page_title": "Pods",
        "heading": "Pod Lifecycle",
        "content": "A Pod has different lifecycle phases."
    }

    result = EmbeddingService.prepare_document_text(chunk)

    assert "Document: Pods" in result
    assert "Section: Pod Lifecycle" in result
    assert "A Pod has different lifecycle phases." in result


def test_empty_query_rejected():

    service = EmbeddingService.__new__(EmbeddingService)

    with pytest.raises(ValueError):
        service.encode_query("   ")


def test_empty_text_list():

    service = EmbeddingService.__new__(EmbeddingService)

    assert service.encode_texts([]) == []


def test_empty_document_list():

    service = EmbeddingService.__new__(EmbeddingService)

    assert service.encode_documents([]) == []
