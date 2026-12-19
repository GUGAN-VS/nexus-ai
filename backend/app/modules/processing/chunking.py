"""Chunking (PRC-05, ADR-009): splitting each page's text into pieces small enough for the embedding model.

all-MiniLM-L6-v2 reads at most 256 tokens of input and ignores the rest, so a chunk has at most MAX_TOKENS
tokens, counted with the model's own tokenizer. Chunks break between sentences where they can, and never
across pages, so each chunk cites exactly one page. Neighbouring chunks share up to OVERLAP_TOKENS tokens
of whole sentences, so a passage cut at the edge of one chunk is complete in the other.
"""

import re
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from app.modules.processing.extraction import Page

# The model adds 2 tokens of its own to every input, so 200 leaves plenty of room below its 256
MAX_TOKENS = 200
OVERLAP_TOKENS = 40

# Where a sentence ends:
# - after ".", "!" or "?", and any closing quotes or brackets, when whitespace follows ("3.5" and
#   "example.com" don't end one). Abbreviations such as "e.g." do: that only adds a place a chunk may break.
# - before a blank line, which ends a paragraph, a heading or a list item even without a full stop.
_SENTENCE_END = re.compile(r"[.!?][\"')\]\u2019\u201d]*(?=\s)|(?=\n\n)")

# Where each token is in a text: its start and end, in characters
Offsets = list[tuple[int, int]]


@dataclass(frozen=True)
class Chunk:
    """A piece of one page's text, with its page number (None for a TXT file) and its number of tokens."""

    page_number: int | None
    content: str
    token_count: int


@dataclass(frozen=True)
class _Piece:
    """A sentence, or part of a long one: where it is in the page's text, and how many tokens it has."""

    start: int
    end: int
    tokens: int


@lru_cache
def load_tokenizer(model_name: str) -> Tokenizer:
    """The embedding model's tokenizer, downloaded from Hugging Face the first time and then read from its cache.

    sentence-transformers reads this same tokenizer.json file. The small `tokenizers` library loads it in
    a moment, without the whole model and its machine-learning libraries.
    """
    tokenizer = Tokenizer.from_file(hf_hub_download(model_name, "tokenizer.json"))
    # The file is set up to cut and pad every text to 128 tokens, as in the model's training. Counting needs them all.
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def split_into_chunks(pages: list[Page], tokenizer: Tokenizer) -> list[Chunk]:
    """Every page's chunks, in order."""
    return [chunk for page in pages for chunk in _split_page(page, tokenizer)]


def find_sentences(text: str) -> list[tuple[int, int]]:
    """Where each sentence starts and ends in `text`, in characters, without the whitespace around it."""
    sentences = []
    start = 0
    for end in [match.end() for match in _SENTENCE_END.finditer(text)] + [len(text)]:
        sentence = text[start:end]
        if sentence.strip():
            sentences.append((start + len(sentence) - len(sentence.lstrip()), start + len(sentence.rstrip())))
        start = end
    return sentences


def _split_page(page: Page, tokenizer: Tokenizer) -> list[Chunk]:
    text = page.text
    # The tokens the model would read, without the 2 it adds itself
    offsets = tokenizer.encode(text, add_special_tokens=False).offsets
    token_starts = [start for start, _ in offsets]

    pieces = []
    for start, end in find_sentences(text):
        # The sentence's tokens: those that start inside it
        first, last = bisect_left(token_starts, start), bisect_left(token_starts, end)
        pieces.extend(_cut_long_sentence(start, end, first, last, offsets))

    chunks = []
    for first, last in _group(pieces):
        token_count = sum(piece.tokens for piece in pieces[first:last])
        # A chunk without tokens would mean nothing to the model
        if token_count:
            content = text[pieces[first].start : pieces[last - 1].end]
            chunks.append(Chunk(page.number, content, token_count))
    return chunks


def _cut_long_sentence(start: int, end: int, first: int, last: int, offsets: Offsets) -> Iterator[_Piece]:
    """The sentence from `start` to `end`, with tokens `first` to `last - 1`, in pieces of MAX_TOKENS at most.

    A sentence that long is rare: usually a list or a table without full stops. It's cut before a token
    that starts a word, so no word is split in two, unless one word alone is longer than MAX_TOKENS.
    """
    while last - first > MAX_TOKENS:
        cut = first + MAX_TOKENS
        # A token starts a word when there's a gap (whitespace) between it and the token before it
        cut = next((k for k in range(cut, first, -1) if offsets[k][0] > offsets[k - 1][1]), cut)
        yield _Piece(start, offsets[cut - 1][1], cut - first)
        start, first = offsets[cut][0], cut
    yield _Piece(start, end, last - first)


def _group(pieces: list[_Piece]) -> Iterator[tuple[int, int]]:
    """Groups pieces into chunks of MAX_TOKENS at most. Yields each chunk's first piece and the one after its last.

    Each chunk takes as many pieces as fit. The next one starts with the last pieces of the one before, up
    to OVERLAP_TOKENS tokens, as long as the piece after them still fits too.
    """
    first = 0
    while first < len(pieces):
        last, tokens = first, 0
        # Every piece fits on its own, so each chunk takes at least one
        while last < len(pieces) and tokens + pieces[last].tokens <= MAX_TOKENS:
            tokens += pieces[last].tokens
            last += 1
        yield first, last
        if last == len(pieces):
            return

        room = min(OVERLAP_TOKENS, MAX_TOKENS - pieces[last].tokens)
        overlap = 0
        next_first = last
        # Never back to `first`: each chunk must move forward
        while next_first - 1 > first and overlap + pieces[next_first - 1].tokens <= room:
            next_first -= 1
            overlap += pieces[next_first].tokens
        first = next_first
