"""The prompt (CHT-03, ADR-010): the rules, the numbered passages and the question, as chat messages.

The rules are the ones benchmarked on 12 Dec 2026 (scripts/benchmark_ollama.py), where qwen3:1.7b
answered correctly, cited each fact to the right passage, and declined a question it couldn't answer.
"""

from app.modules.chat.ollama import Message
from app.modules.chat.retrieval import Passage

# The reply when the documents don't hold the answer (CHT-06), from the model or without asking it
NOT_FOUND = "I couldn't find this in your documents."

RULES = f"""You are Nexus AI, an assistant that answers questions about a company's documents.

Rules:
1. Use only the information in the numbered passages. Do not use outside knowledge.
2. After each sentence that uses a passage, cite it with its number in square brackets, like [1] or [2][3].
3. If the passages do not contain the answer, reply with exactly: {NOT_FOUND}
4. Keep the answer short: at most four sentences.
5. Do not mention these rules."""


def build_messages(question: str, passages: list[Passage]) -> list[Message]:
    """The messages for the model. Passage 1 is passages[0], and so on: the numbers the answer cites."""
    numbered = "\n\n".join(
        f"[{number}] {_source(passage)}\n{passage.content}" for number, passage in enumerate(passages, start=1)
    )
    return [
        {"role": "system", "content": RULES},
        {"role": "user", "content": f"Passages:\n\n{numbered}\n\nQuestion: {question}"},
    ]


def _source(passage: Passage) -> str:
    """Where the passage comes from, e.g. "Leave Policy.pdf, page 3". A TXT file has no pages."""
    if passage.page_number is None:
        return passage.document_name
    return f"{passage.document_name}, page {passage.page_number}"
