
import json
import logging

from pathlib import Path
from typing import List, Dict, Any

import numpy as np

from sentence_transformers import SentenceTransformer


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

CHUNKS_FILE = BASE_DIR / "data" / "chunks.json"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

BATCH_SIZE = 32

EXPECTED_DIMENSION = 384


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# Embedding Service
# --------------------------------------------------

class EmbeddingService:
    """
    Generates embeddings for documentation chunks
    and user questions using Sentence Transformers.
    """

    def __init__(
        self,
        model_name=MODEL_NAME,
        device=None,
        batch_size=BATCH_SIZE
    ):

        self.model_name = model_name
        self.batch_size = batch_size

        logger.info(
            "Loading embedding model: %s",
            model_name
        )

        # Load the model only once.
        self.model = SentenceTransformer(
            model_name,
            device=device
        )

        self.dimension = (
            self.model.get_embedding_dimension()
        )

        if self.dimension != EXPECTED_DIMENSION:

            raise ValueError(
                f"Unexpected embedding dimension: "
                f"{self.dimension}"
            )

        logger.info(
            "Embedding model loaded successfully."
        )

        logger.info(
            "Embedding dimensions: %s",
            self.dimension
        )

    # --------------------------------------------------
    # Prepare document text
    # --------------------------------------------------

    @staticmethod
    def prepare_document_text(chunk: Dict[str, Any]) -> str:
        """
        Prepare text that will be converted into an embedding.

        Prefer embedding_text generated during chunking.
        """

        embedding_text = chunk.get("embedding_text")

        if embedding_text:
            return embedding_text.strip()

        # Fallback if embedding_text is missing.
        page_title = chunk.get(
            "page_title",
            ""
        )

        heading = chunk.get(
            "heading",
            ""
        )

        content = chunk.get(
            "content",
            ""
        )

        return (
            f"Document: {page_title}\n"
            f"Section: {heading}\n\n"
            f"{content}"
        ).strip()

    # --------------------------------------------------
    # Check token length
    # --------------------------------------------------

    def check_token_lengths(self, texts):
        """
        Warn when input text exceeds model token limit.

        The model may truncate longer inputs.
        """

        max_length = self.model.max_seq_length

        for index, text in enumerate(texts):

            tokens = self.model.tokenizer(
                text,
                add_special_tokens=True,
                truncation=False
            )["input_ids"]

            if len(tokens) > max_length:

                logger.warning(
                    "Text at index %s has %s tokens. "
                    "Model limit is %s. Input may be truncated.",
                    index,
                    len(tokens),
                    max_length
                )

    # --------------------------------------------------
    # Generate embeddings for multiple texts
    # --------------------------------------------------

    def encode_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Convert multiple texts into normalized embeddings.

        Returns:
            List of numerical vectors.
        """

        if not texts:
            return []

        cleaned_texts = []

        for index, text in enumerate(texts):

            if not isinstance(text, str):
                raise TypeError(
                    f"Text at index {index} must be a string"
                )

            text = text.strip()

            if not text:
                raise ValueError(
                    f"Text at index {index} is empty"
                )

            cleaned_texts.append(text)

        # Warn about possible model truncation.
        self.check_token_lengths(cleaned_texts)

        logger.info(
            "Generating embeddings for %s texts.",
            len(cleaned_texts)
        )

        embeddings = self.model.encode(
            cleaned_texts,
            batch_size=self.batch_size,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        # Validate the generated embeddings.
        if embeddings.ndim != 2:
            raise ValueError(
                "Embeddings must be a 2-dimensional array"
            )

        if embeddings.shape[1] != self.dimension:
            raise ValueError(
                "Incorrect embedding dimensions"
            )

        if not np.isfinite(embeddings).all():
            raise ValueError(
                "Embeddings contain invalid numerical values"
            )

        logger.info(
            "Generated embedding shape: %s",
            embeddings.shape
        )

        # ChromaDB accepts list-of-lists.
        return embeddings.tolist()

    # --------------------------------------------------
    # Generate embeddings for document chunks
    # --------------------------------------------------

    def encode_documents(
        self,
        chunks: List[Dict[str, Any]]
    ) -> List[List[float]]:
        """
        Generate embeddings for document chunks.

        Each generated vector corresponds to the chunk
        at the same index.
        """

        if not chunks:
            return []

        texts = [
            self.prepare_document_text(chunk)
            for chunk in chunks
        ]

        return self.encode_texts(texts)

    # --------------------------------------------------
    # Generate embedding for user question
    # --------------------------------------------------

    def encode_query(self, question: str) -> List[float]:
        """
        Generate an embedding for a user's question.
        """

        if not isinstance(question, str):
            raise TypeError(
                "Question must be a string"
            )

        question = question.strip()

        if not question:
            raise ValueError(
                "Question cannot be empty"
            )

        embeddings = self.encode_texts([question])

        return embeddings[0]


# --------------------------------------------------
# Load chunks from JSON
# --------------------------------------------------

def load_chunks():

    if not CHUNKS_FILE.exists():

        raise FileNotFoundError(
            f"Chunks file not found: {CHUNKS_FILE}"
        )

    with open(
        CHUNKS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        chunks = json.load(file)

    if not isinstance(chunks, list):

        raise ValueError(
            "chunks.json must contain a JSON list"
        )

    return chunks


# --------------------------------------------------
# Run embedding test
# --------------------------------------------------

def run_embedding_test():

    chunks = load_chunks()

    if not chunks:

        logger.warning(
            "No chunks available for embedding."
        )

        return

    embedding_service = EmbeddingService()

    embeddings = embedding_service.encode_documents(
        chunks
    )

    print("\n========== EMBEDDING SUMMARY ==========")

    print(f"Total chunks: {len(chunks)}")

    print(f"Total embeddings: {len(embeddings)}")

    print(
        f"Embedding dimensions: "
        f"{len(embeddings[0])}"
    )

    print("\nFirst embedding sample:")

    print(embeddings[0][:10])

    print(
        "\nFirst embedding vector length:",
        len(embeddings[0])
    )


if __name__ == "__main__":

    run_embedding_test()
