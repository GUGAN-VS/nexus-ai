"""The background worker (ADR-001, ADR-005), started from backend/ next to the API:

    python -m app.worker

It processes uploaded documents one at a time (app/modules/processing/worker.py). Press Ctrl+C to stop
it: it finishes the current document first.
"""

import logging
import signal
import sys
import threading
from types import FrameType

from sqlalchemy.orm import sessionmaker

from app.core import embeddings
from app.core.config import get_settings
from app.core.database import create_sync_engine
from app.modules.processing import chunking, worker

logger = logging.getLogger("app.worker")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()

    def request_stop(signum: int, frame: FrameType | None) -> None:
        logger.info("Stopping after the current document...")
        stop.set()

    # Ctrl+C (SIGINT), and Docker's stop signal (SIGTERM, Phase 9), ask the loop to stop when it's ready
    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    try:
        engine = create_sync_engine()
    except RuntimeError as error:  # DATABASE_URL is missing
        print(error, file=sys.stderr)
        return 1
    session_factory = sessionmaker(engine, expire_on_commit=False)

    # Now rather than at the first document, which would wait for it. The first time, they're downloaded.
    logger.info("Loading the embedding model...")
    model_name = get_settings().embedding_model
    chunking.load_tokenizer(model_name)
    embeddings.load_embedder(model_name)

    logger.info("Worker started. Waiting for documents to process.")
    try:
        worker.run(session_factory, stop)
    finally:
        engine.dispose()
    logger.info("Worker stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
