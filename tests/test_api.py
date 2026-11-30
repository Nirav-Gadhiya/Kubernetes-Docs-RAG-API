
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app
from app.api import routes


client = TestClient(app)


class FakeSearchService:

    def __init__(self, has_results=True):
        self.has_results = has_results

    def search(self, question):

        results = []

        if self.has_results:
            results = [
                {
                    "chunk_id": "chunk_001",
                    "content": "A Kubernetes Pod is the smallest deployable unit.",
                    "page_title": "Kubernetes Pods",
                    "heading": "What is a Pod?",
                    "source_url": "https://example.com/pods",
                    "similarity": 0.85
                }
            ]

        return {
            "results": results,
            "has_relevant_results": self.has_results,
            "message": "Results found" if self.has_results else "No relevant documents found"
        }


class FakeAnswerGenerator:

    def generate_answer(self, question, retrieved_chunks):

        return {
            "answer": "A Kubernetes Pod is the smallest deployable unit.",
            "refused": False,
            "sources": [
                {
                    "page_title": "Kubernetes Pods",
                    "heading": "What is a Pod?",
                    "source_url": "https://example.com/pods"
                }
            ]
        }


def mock_services(monkeypatch, has_results=True):

    search_service = FakeSearchService(has_results)

    answer_generator = FakeAnswerGenerator()

    monkeypatch.setattr(
        routes,
        "get_services",
        lambda: (search_service, answer_generator)
    )


def test_retrieve_success(monkeypatch):

    mock_services(monkeypatch)

    response = client.post(
        "/retrieve",
        json={"question": "What is a Kubernetes Pod?"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["has_relevant_results"] is True
    assert len(data["results"]) > 0


def test_ask_success(monkeypatch):

    mock_services(monkeypatch)

    response = client.post(
        "/ask",
        json={"question": "What is a Kubernetes Pod?"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["refused"] is False
    assert data["answer"]
    assert len(data["sources"]) > 0


def test_ask_refuses_out_of_scope_question(monkeypatch):

    mock_services(monkeypatch, has_results=False)

    response = client.post(
        "/ask",
        json={"question": "Who won the FIFA World Cup?"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["refused"] is True
    assert data["sources"] == []


def test_empty_question_returns_validation_error():

    response = client.post(
        "/ask",
        json={"question": ""}
    )

    assert response.status_code == 422


def test_missing_question_returns_validation_error():

    response = client.post(
        "/ask",
        json={}
    )

    assert response.status_code == 422


def test_invalid_question_type_returns_validation_error():

    response = client.post(
        "/ask",
        json={"question": 12345}
    )

    assert response.status_code == 422
