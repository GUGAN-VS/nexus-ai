"""Answering a question (CHT-01 to CHT-03, CHT-06): search, then the relevance check, then the model.

A question with no passage similar enough to it is answered "I couldn't find this in your documents."
without asking the model at all. That's quicker, and it means the model never answers from passages that
have nothing to do with the question. A passage that is similar but still doesn't hold the answer is
caught by the prompt's rule 3, which asks the model to say the same.
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat import prompt, retrieval
from app.modules.chat.ollama import OllamaClient
from app.modules.chat.retrieval import Passage
from app.modules.users.models import User

# Passages less similar than this to the question are left out. A starting value, chosen on 19 Dec 2026
# with the benchmark's passages: questions they answer scored 0.31 to 0.79, questions they don't mostly
# 0.09 to 0.22. Tuned with the evaluation set in Phase 8 (QLT-02, QLT-03).
MIN_SIMILARITY = 0.25


@dataclass(frozen=True)
class Answer:
    text: str
    # The passages the answer is based on, numbered from 1 as in the prompt. Empty when none was relevant.
    passages: list[Passage]


async def answer_question(db: AsyncSession, user: User, question: str, llm: OllamaClient) -> Answer:
    """Answers the question from the user's documents. Raises ModelUnavailableError if Ollama can't."""
    question_embedding = await retrieval.embed_question(question)
    found = await retrieval.find_passages(db, user, question_embedding)
    passages = [passage for passage in found if passage.similarity >= MIN_SIMILARITY]
    # Done with the database: end the transaction, so its connection isn't held while the model writes,
    # which takes 15 to 30 seconds
    await db.commit()

    if not passages:
        return Answer(prompt.NOT_FOUND, [])
    pieces = [piece async for piece in llm.stream_chat(prompt.build_messages(question, passages))]
    return Answer("".join(pieces).strip(), passages)
