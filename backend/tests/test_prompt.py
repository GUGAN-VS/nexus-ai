"""The prompt (app/modules/chat/prompt.py): CHT-03, CHT-06, ADR-010."""

import uuid

from app.modules.chat.prompt import NOT_FOUND, RULES, build_messages
from app.modules.chat.retrieval import Passage


def passage(document_name: str, page_number: int | None, content: str) -> Passage:
    return Passage(uuid.uuid4(), uuid.uuid4(), document_name, page_number, content, similarity=0.5)


def test_the_passages_are_numbered_with_their_source() -> None:
    passages = [passage("Leave Policy.pdf", 3, "Eighteen days a year."), passage("notes.txt", None, "Ask HR.")]

    system, user = build_messages("How much leave do I get?", passages)

    assert system == {"role": "system", "content": RULES}
    assert user["role"] == "user"
    # A TXT file has no page number
    assert user["content"] == (
        "Passages:\n\n"
        "[1] Leave Policy.pdf, page 3\nEighteen days a year.\n\n"
        "[2] notes.txt\nAsk HR.\n\n"
        "Question: How much leave do I get?"
    )


def test_the_rules_ask_for_citations_and_the_not_found_reply() -> None:
    assert "[1]" in RULES
    # Exactly the reply the API gives without asking the model, so the two can't differ (CHT-06)
    assert NOT_FOUND in RULES
