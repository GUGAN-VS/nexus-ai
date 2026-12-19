"""The Ollama client (app/modules/chat/ollama.py): CHT-03, ADR-010.

Ollama isn't needed: httpx.MockTransport answers the client's requests the way Ollama would.
"""

import json
from collections.abc import Callable

import httpx
import pytest

from app.modules.chat.ollama import ModelUnavailableError, OllamaClient

pytestmark = pytest.mark.anyio

MESSAGES = [{"role": "user", "content": "Hello"}]


def streamed(*chunks: dict[str, object]) -> bytes:
    """A streamed answer as Ollama sends it: one JSON object per line."""
    return b"".join(json.dumps(chunk).encode() + b"\n" for chunk in chunks)


def piece(text: str) -> dict[str, object]:
    return {"message": {"role": "assistant", "content": text}, "done": False}


DONE = {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop"}


async def reply(handler: Callable[[httpx.Request], httpx.Response]) -> list[str]:
    """Asks a client whose requests `handler` answers. Returns the pieces of its reply."""
    client = OllamaClient("http://ollama.test", "qwen3:1.7b", transport=httpx.MockTransport(handler))
    try:
        return [text async for text in client.stream_chat(MESSAGES)]
    finally:
        await client.aclose()


async def test_the_answer_arrives_piece_by_piece() -> None:
    requests: list[httpx.Request] = []

    def ollama(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=streamed(piece("Eighteen "), piece("days [1]."), DONE))

    assert await reply(ollama) == ["Eighteen ", "days [1]."]

    [request] = requests
    assert (request.method, request.url.path) == ("POST", "/api/chat")
    body = json.loads(request.content)
    assert (body["model"], body["messages"], body["stream"]) == ("qwen3:1.7b", MESSAGES, True)
    # The settings of ADR-010: no thinking, and a 4,096-token context window
    assert body["think"] is False
    assert body["options"]["num_ctx"] == 4096


async def test_a_model_that_isnt_downloaded_is_unavailable() -> None:
    def ollama(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model 'qwen3:1.7b' not found"})

    with pytest.raises(ModelUnavailableError):
        await reply(ollama)


async def test_ollama_not_running_is_unavailable() -> None:
    def ollama(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("All connection attempts failed")

    with pytest.raises(ModelUnavailableError):
        await reply(ollama)


async def test_an_error_partway_through_is_unavailable() -> None:
    def ollama(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=streamed(piece("Eigh"), {"error": "out of memory"}))

    with pytest.raises(ModelUnavailableError):
        await reply(ollama)
