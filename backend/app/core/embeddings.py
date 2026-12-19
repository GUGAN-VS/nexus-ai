"""The embedding model (ADR-002, ADR-003): turns a text into 384 numbers that capture its meaning.

Texts with similar meanings get similar numbers, even in different words. That's how search finds the
passages that answer a question (CHT-02). The worker embeds every chunk (PRC-06), and the API every
question. Both must use the same model: numbers from different models can't be compared.

The model runs on the CPU. Importing sentence-transformers, which brings PyTorch, takes about 15 seconds,
so it happens when the model is first needed, not whenever this module is imported. The worker loads it
when it starts; the API at the first question, so restarting it during development stays quick.
"""

import threading
from collections.abc import Callable
from functools import lru_cache

# The size of all-MiniLM-L6-v2's embeddings, and of the document_chunks.embedding column
DIMENSIONS = 384
# How many texts the model reads at once. Bigger batches are a little faster, and use more memory.
BATCH_SIZE = 32

# Turns texts into their embeddings, in the same order
Embed = Callable[[list[str]], list[list[float]]]

_loading = threading.Lock()


def load_embedder(model_name: str) -> Embed:
    """The model's embed function. The model (about 90 MB) is downloaded from Hugging Face the first time.

    Safe to call from several threads at once, as the API does: one loads the model, the others wait for it
    instead of loading their own copy.
    """
    with _loading:
        return _load_embedder(model_name)


@lru_cache
def _load_embedder(model_name: str) -> Embed:
    from sentence_transformers import SentenceTransformer  # slow: see the top of this file

    model = SentenceTransformer(model_name, device="cpu")
    dimensions = model.get_embedding_dimension()
    if dimensions != DIMENSIONS:
        raise RuntimeError(
            f"The embedding model {model_name} makes embeddings of {dimensions} numbers, "
            f"but the database stores {DIMENSIONS}. Check EMBEDDING_MODEL."
        )

    def embed(texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        # Normalized: every embedding has length 1, so comparing two compares only their direction,
        # which is what carries the meaning (cosine distance, ADR-003)
        vectors = model.encode(texts, batch_size=BATCH_SIZE, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()

    return embed
