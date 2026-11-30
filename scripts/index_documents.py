
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.indexer import run_indexing


if __name__ == "__main__":
    logging.info("Starting Kubernetes documentation indexing...")
    run_indexing()
