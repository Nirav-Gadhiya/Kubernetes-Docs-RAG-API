
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.retrieval.search import SemanticSearch
from app.generation.llm import GeminiAnswerGenerator

from google.genai.errors import ServerError

logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize services once, not on every request.
search_service = None
answer_generator = None


def get_services():
    global search_service, answer_generator

    if search_service is None:
        search_service = SemanticSearch()

    if answer_generator is None:
        answer_generator = GeminiAnswerGenerator()

    return search_service, answer_generator


class QuestionRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Question about Kubernetes documentation"
    )


class SourceResponse(BaseModel):
    page_title: str
    heading: str
    source_url: str


class QuestionResponse(BaseModel):
    question: str
    answer: str
    refused: bool
    sources: list[SourceResponse]


@router.post("/ask", response_model=QuestionResponse)
def ask_question(request: QuestionRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty."
        )

    try:
        search, generator = get_services()

        # Step 1: Retrieve relevant documentation.
        retrieval_result = search.search(question)

        retrieved_chunks = retrieval_result["results"]

        # Step 2: Refuse if retrieval finds no relevant content.
        if not retrieved_chunks:
            return {
                "question": question,
                "answer": (
                    "I cannot answer this question because "
                    "the available Kubernetes documentation "
                    "does not contain sufficiently relevant information."
                ),
                "refused": True,
                "sources": []
            }

        # Step 3: Generate an answer using retrieved context.
        generated = generator.generate_answer(
            question,
            retrieved_chunks
        )

        return {
            "question": question,
            "answer": generated["answer"],
            "refused": generated["refused"],
            "sources": generated["sources"]
        }

    except ServerError as exc:

        logger.error("Gemini service unavailable: %s", exc)

        raise HTTPException(
            status_code=503,
            detail={
                "message": "Answer generation service is temporarily unavailable.",
                "retryable": True
            }
        )

    except ValueError as exc:
        logger.warning("Invalid request: %s", exc)

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        )

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception(
            "Question processing failed. Error type: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail={
                "error": type(exc).__name__,
                "message": str(exc)
            }
        )


@router.post("/retrieve")
def retrieve_documents(request: QuestionRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty."
        )

    try:
        search, _ = get_services()

        result = search.search(question)

        return {
            "question": question,
            "results": result["results"],
            "has_relevant_results": result["has_relevant_results"],
            "message": result["message"]
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        )

    except Exception:
        logger.exception("Document retrieval failed.")

        raise HTTPException(
            status_code=500,
            detail="An error occurred during document retrieval."
        )
