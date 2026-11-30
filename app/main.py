
import logging

from fastapi import FastAPI

from app.api.routes import router


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

app = FastAPI(
    title="Kubernetes Documentation RAG API",
    description=(
        "A Retrieval-Augmented Generation API that answers "
        "questions using Kubernetes documentation."
    ),
    version="1.0.0"
)

app.include_router(router)


@app.get("/")
def root():

    return {
        "message": "Kubernetes Documentation RAG API",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health")
def health():

    try:
        from app.api.routes import get_services

        search_service, _ = get_services()

        count = search_service.collection.count()

        return {
            "status": "healthy",
            "vector_database": "connected",
            "indexed_chunks": count
        }

    except Exception:
        logging.exception("Health check failed.")

        return {
            "status": "unhealthy",
            "vector_database": "unavailable"
        }
