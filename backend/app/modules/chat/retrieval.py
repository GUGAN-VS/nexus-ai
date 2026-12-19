"""Permission-filtered search (CHT-02, SEC-02, ADR-003): the passages most similar to a question.

A question is embedded with the same model as the chunks. PostgreSQL then compares it with every chunk
the user may read and returns the closest ones. "May read" is part of that one query, not a filter
applied to its results: filtering afterwards could drop all 5 results and leave nothing, and a bug there
would show another user's text (docs/DATABASE.md §7).
"""

import asyncio
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import embeddings
from app.core.config import get_settings
from app.modules.documents import service as documents_service
from app.modules.documents.models import Document
from app.modules.processing.models import DocumentChunk
from app.modules.users.models import User

# How many passages a search returns: enough to answer most questions, few enough for qwen3:1.7b's
# prompt of about 1,500 tokens (ADR-010)
TOP_K = 5


@dataclass(frozen=True)
class Passage:
    """A chunk found by a search, with what a citation needs (CHT-05)."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    # None for a TXT file
    page_number: int | None
    content: str
    # From -1 to 1: 1 means the same meaning as the question, 0 unrelated
    similarity: float


async def embed_question(question: str) -> list[float]:
    """The question's embedding. The model is loaded at the first question, which takes about 20 seconds.

    Both steps keep the CPU busy, so they run in another thread, and the API answers other requests meanwhile.
    """
    embed = await asyncio.to_thread(embeddings.load_embedder, get_settings().embedding_model)
    [vector] = await asyncio.to_thread(embed, [question])
    return vector


async def find_passages(
    db: AsyncSession, user: User, question_embedding: list[float], limit: int = TOP_K
) -> list[Passage]:
    """The `limit` passages most similar to the question, the most similar first.

    Only from Ready documents in the user's library: their own and those shared with them. That includes
    Admins (SRS §4).
    """
    # pgvector's <=> operator: the cosine distance, 0 for the same direction. Similarity is 1 minus it.
    distance = DocumentChunk.embedding.cosine_distance(question_embedding)
    query = (
        select(
            DocumentChunk.id,
            DocumentChunk.document_id,
            Document.original_filename,
            DocumentChunk.page_number,
            DocumentChunk.content,
            (1 - distance).label("similarity"),
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.status == "ready", documents_service.in_library_of(user))
        # Ties, which are rare, in reading order, so the same search always gives the same answer
        .order_by(distance, DocumentChunk.document_id, DocumentChunk.chunk_index)
        .limit(limit)
    )
    return [
        Passage(
            chunk_id=row.id,
            document_id=row.document_id,
            document_name=row.original_filename,
            page_number=row.page_number,
            content=row.content,
            similarity=row.similarity,
        )
        for row in await db.execute(query)
    ]
