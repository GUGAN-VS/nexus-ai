"""Check that CPU-only PyTorch and the embedding model work.

Run it from the backend folder, with the virtual environment active:
    python scripts/check_embeddings.py

The first run downloads all-MiniLM-L6-v2 (about 90 MB) from Hugging Face; after that it works offline.
"""

import time

import torch
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

SENTENCES = [
    "How many days of annual leave do new employees get?",
    "Every permanent employee is entitled to eighteen days of paid annual leave each year.",
    "The VPN must be active whenever company systems are accessed from outside the office.",
]


def main() -> None:
    # Expect a version ending in +cpu, and False: no GPU libraries were installed
    print(f"PyTorch {torch.__version__}, GPU (CUDA) available: {torch.cuda.is_available()}")

    started = time.perf_counter()
    model = SentenceTransformer(get_settings().embedding_model, device="cpu")
    seconds = time.perf_counter() - started
    print(f"Embedding model loaded in {seconds:.1f} s; it reads up to {model.max_seq_length} tokens")

    # normalize_embeddings=True scales every vector to length 1 (ADR-003)
    vectors = model.encode(SENTENCES, normalize_embeddings=True)
    print(f"Each sentence became {vectors.shape[1]} numbers.")
    print(f"The first five for sentence 1: {vectors[0][:5].round(3)}")

    # For vectors of length 1, the dot product is the cosine similarity:
    # close to 1 means similar meaning, close to 0 means unrelated
    similarity = vectors @ vectors.T
    print("\nSimilarity to the question:")
    print(f"  leave passage: {similarity[0, 1]:.2f}")
    print(f"  VPN passage:   {similarity[0, 2]:.2f}")


if __name__ == "__main__":
    main()
