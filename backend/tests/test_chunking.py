"""Chunking (app/modules/processing/chunking.py): PRC-05, ADR-009.

Most tests use a stand-in tokenizer with one token per word, and chunks of 10 tokens at most, so the
expected chunks are easy to work out by hand. The last test uses the embedding model's real tokenizer.
"""

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace, WhitespaceSplit

from app.core.config import get_settings
from app.modules.processing import chunking
from app.modules.processing.chunking import Chunk, find_sentences, split_into_chunks
from app.modules.processing.extraction import Page


def word_tokenizer(split_punctuation: bool = False) -> Tokenizer:
    """One token per word. With split_punctuation, punctuation marks are tokens of their own too."""
    # Its vocabulary is empty, so every token is "unknown", but where each token is in the text is all that counts
    tokenizer = Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace() if split_punctuation else WhitespaceSplit()
    return tokenizer


WORDS = word_tokenizer()


@pytest.fixture
def small_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Chunks of 10 tokens at most, with up to 4 tokens of overlap, so the tests stay short."""
    monkeypatch.setattr(chunking, "MAX_TOKENS", 10)
    monkeypatch.setattr(chunking, "OVERLAP_TOKENS", 4)


def contents(chunks: list[Chunk]) -> list[str]:
    return [chunk.content for chunk in chunks]


@pytest.mark.usefixtures("small_chunks")
def test_a_short_page_is_one_chunk() -> None:
    chunks = split_into_chunks([Page(1, "A short page. Two sentences.")], WORDS)

    assert chunks == [Chunk(1, "A short page. Two sentences.", 5)]


@pytest.mark.usefixtures("small_chunks")
def test_chunks_break_between_sentences_and_overlap() -> None:
    text = "One two three four. Five six seven. Eight nine ten eleven. Twelve thirteen. Fourteen fifteen sixteen."

    chunks = split_into_chunks([Page(1, text)], WORDS)

    assert [(chunk.content, chunk.token_count) for chunk in chunks] == [
        ("One two three four. Five six seven.", 7),
        # It starts with the last sentence before it, which fits in the 4 tokens of overlap
        ("Five six seven. Eight nine ten eleven. Twelve thirteen.", 9),
        # Only "Twelve thirteen." fits in the overlap: with the sentence before, it would be 6 tokens
        ("Twelve thirteen. Fourteen fifteen sixteen.", 5),
    ]


@pytest.mark.usefixtures("small_chunks")
def test_the_overlap_leaves_room_for_the_next_sentence() -> None:
    last = "Ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen."
    text = f"One two three four five six seven. Eight nine. {last}"

    chunks = split_into_chunks([Page(1, text)], WORDS)

    # "Eight nine." would fit in the overlap, but not together with the 9 tokens after it
    assert contents(chunks) == ["One two three four five six seven. Eight nine.", last]


@pytest.mark.usefixtures("small_chunks")
def test_chunks_never_cross_pages() -> None:
    pages = [Page(1, "One two."), Page(2, "Three four.")]

    # Both would fit in one chunk, but each chunk cites a single page
    assert split_into_chunks(pages, WORDS) == [Chunk(1, "One two.", 2), Chunk(2, "Three four.", 2)]


@pytest.mark.usefixtures("small_chunks")
def test_a_blank_line_ends_a_sentence() -> None:
    text = "A heading without a full stop\n\nOne two three four five six seven eight."

    assert contents(split_into_chunks([Page(1, text)], WORDS)) == [
        "A heading without a full stop",
        "One two three four five six seven eight.",
    ]


@pytest.mark.usefixtures("small_chunks")
def test_a_chunk_keeps_its_text_as_it_is() -> None:
    text = "First line\nof a sentence. Second\nsentence."

    assert contents(split_into_chunks([Page(None, text)], WORDS)) == [text]


@pytest.mark.usefixtures("small_chunks")
def test_a_long_sentence_is_cut() -> None:
    words = [f"w{number}" for number in range(1, 26)]

    chunks = split_into_chunks([Page(1, " ".join(words) + ".")], WORDS)

    assert contents(chunks) == [" ".join(words[:10]), " ".join(words[10:20]), " ".join(words[20:]) + "."]


@pytest.mark.usefixtures("small_chunks")
def test_a_long_sentence_is_cut_where_a_word_starts() -> None:
    # 14 tokens: "ten-eleven" is 3 and "twelve." is 2
    text = "One two three four five six seven eight nine ten-eleven twelve."

    chunks = split_into_chunks([Page(1, text)], word_tokenizer(split_punctuation=True))

    # After 10 tokens comes "-". Cutting there would split "ten-eleven", so the cut moves back before "ten".
    assert [(chunk.content, chunk.token_count) for chunk in chunks] == [
        ("One two three four five six seven eight nine", 9),
        ("ten-eleven twelve.", 5),
    ]


@pytest.mark.usefixtures("small_chunks")
def test_a_word_longer_than_a_chunk_is_cut_anyway() -> None:
    chunks = split_into_chunks([Page(1, "a-b-c-d-e-f-g")], word_tokenizer(split_punctuation=True))

    assert [(chunk.content, chunk.token_count) for chunk in chunks] == [("a-b-c-d-e-", 10), ("f-g", 3)]


@pytest.mark.parametrize(
    ("text", "sentences"),
    [
        pytest.param("One. Two! Three? Four", ["One.", "Two!", "Three?", "Four"], id="sentence ends"),
        pytest.param(
            'He said "Stop." Then (he left.) Done', ['He said "Stop."', "Then (he left.)", "Done"], id="quotes"
        ),
        pytest.param("It costs 3.50 at example.com today.", ["It costs 3.50 at example.com today."], id="no space"),
        pytest.param("Title\n\nBody text\nover two lines.", ["Title", "Body text\nover two lines."], id="blank line"),
        pytest.param(" \n\n ", [], id="nothing"),
    ],
)
def test_find_sentences(text: str, sentences: list[str]) -> None:
    assert [text[start:end] for start, end in find_sentences(text)] == sentences


def test_every_chunk_fits_the_real_model() -> None:
    # Downloaded from Hugging Face the first time, then read from its cache
    tokenizer = chunking.load_tokenizer(get_settings().embedding_model)
    sentence = "The quarterly report covers revenue, costs and the outlook for next year."
    text = "\n\n".join(
        [
            " ".join([sentence] * 40),
            # A list without full stops: one very long "sentence"
            "\n".join(f"Item {number} of the list" for number in range(150)),
            # Hundreds of tokens without a space
            "-".join(["x"] * 300),
        ]
    )

    chunks = split_into_chunks([Page(1, text)], tokenizer)

    for chunk in chunks:
        assert chunk.token_count <= chunking.MAX_TOKENS
        # Counted again on its own, with the 2 tokens the model adds: within the 256 it reads
        assert len(tokenizer.encode(chunk.content).ids) <= 256
    # The whole text was counted, not only the first 128 tokens the tokenizer file is set up for
    assert chunks[0].content.startswith("The quarterly report")
    assert chunks[-1].content.endswith("x-x-x")
    assert sum(chunk.token_count for chunk in chunks) >= len(tokenizer.encode(text, add_special_tokens=False).ids)
