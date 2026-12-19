"""The shape of questions and answers in requests and responses."""

import uuid
from typing import Annotated

from pydantic import BaseModel, StringConstraints

# About 250 tokens: long enough for any real question, short enough to keep the prompt within its budget (ADR-010)
MAX_QUESTION_LENGTH = 1000


class Question(BaseModel):
    # Spaces at either end are removed; a question of only spaces is then empty, and refused
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_LENGTH)]


class PassageDetails(BaseModel):
    """A passage the answer is based on. `number` is the one the answer cites, as in [1]."""

    number: int
    document_id: uuid.UUID
    document_name: str
    # Null for a TXT file
    page_number: int | None
    content: str
    # How close it is to the question: 1 is the same meaning, 0 unrelated
    similarity: float


class AnswerDetails(BaseModel):
    answer: str
    # Empty when nothing in the user's documents was relevant
    passages: list[PassageDetails]
