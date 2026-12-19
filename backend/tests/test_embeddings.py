"""The embedding model (app/core/embeddings.py): PRC-06, ADR-003.

These tests use the real model. Loading it takes about 15 seconds, once for this whole file, and the first
time it's downloaded (about 90 MB). Every other test uses a stand-in (tests/conftest.py).
"""

import math

import pytest

from app.core.config import get_settings
from app.core.embeddings import DIMENSIONS, Embed, load_embedder


@pytest.fixture(scope="module")
def embed() -> Embed:
    """scope="module": loaded once, for all the tests in this file."""
    return load_embedder(get_settings().embedding_model)


def similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity: 1 for the same direction, 0 for unrelated. With lengths of 1, the dot product."""
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_each_text_gets_an_embedding_of_length_1(embed: Embed) -> None:
    vectors = embed(["The first text.", "The second text."])

    assert len(vectors) == 2
    for vector in vectors:
        assert len(vector) == DIMENSIONS
        assert math.isclose(math.sqrt(math.fsum(x * x for x in vector)), 1.0, abs_tol=1e-5)


def test_similar_meanings_get_similar_embeddings(embed: Embed) -> None:
    question, answer, unrelated = embed(
        [
            "How do I change my password?",
            "To set a new password, open your account settings.",
            "Quarterly revenue grew by ten percent.",
        ]
    )

    # Different words, close meaning: that's what lets search find answers (Phase 6)
    assert similarity(question, answer) > 0.5
    assert similarity(question, unrelated) < 0.2


def test_a_text_gets_the_same_embedding_alone_or_with_others(embed: Embed) -> None:
    # The worker embeds chunks in batches; the API will embed each question alone. Both must agree.
    text = "Backups run every night at two o'clock."
    [alone] = embed([text])
    [_, together, _] = embed(["Something before.", text, "Something after, which is a little longer."])

    assert all(math.isclose(x, y, abs_tol=1e-5) for x, y in zip(alone, together, strict=True))


def test_no_texts_no_embeddings(embed: Embed) -> None:
    assert embed([]) == []
