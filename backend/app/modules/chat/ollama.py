"""The client for Ollama, which runs the language model that writes the answers (CHT-03, ADR-010).

Ollama is a separate program with an HTTP API, at OLLAMA_URL. The answer comes back a few words at a time
("streaming"), as lines of JSON, so it can be shown as it's written (CHT-04).
"""

import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated

import httpx
from fastapi import Depends, Request

from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

# ADR-010: room for a prompt of about 1,500 tokens plus the answer
CONTEXT_TOKENS = 4096
# The rules ask for four sentences at most. This stops a model that runs on, e.g. repeating itself.
MAX_ANSWER_TOKENS = 300
# Always the most likely next word, as in the benchmark: the same question gets the same answer, which
# also makes the evaluation (Phase 8) repeatable
TEMPERATURE = 0
# Seconds. Ollama is on the same machine, so connecting is quick; but before the first word it reads the
# whole prompt, about 20 seconds on this CPU, and longer if it first has to load the model.
TIMEOUT = httpx.Timeout(10.0, read=120.0)

# A chat message for the model: {"role": "system" | "user" | "assistant", "content": "..."}
Message = dict[str, str]


class ModelUnavailableError(ServiceUnavailableError):
    """503 `service_unavailable`, with a message about answers."""

    detail = "Answers aren't available right now. Try again in a minute, and if it keeps happening, tell your Admin."


class OllamaClient:
    """Sends chat requests to Ollama. One client for the whole API, so its connections are reused."""

    def __init__(self, base_url: str, model: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        # transport: tests pass one that answers like Ollama, without Ollama
        self.model = model
        self._client = httpx.AsyncClient(base_url=base_url, timeout=TIMEOUT, transport=transport)

    async def stream_chat(self, messages: list[Message]) -> AsyncIterator[str]:
        """The model's reply to `messages`, piece by piece. Raises ModelUnavailableError if Ollama fails."""
        body = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            # qwen3 "thinks" before answering by default: hundreds of hidden tokens, far too slow on a CPU
            "think": False,
            "options": {"num_ctx": CONTEXT_TOKENS, "num_predict": MAX_ANSWER_TOKENS, "temperature": TEMPERATURE},
        }
        try:
            async with self._client.stream("POST", "/api/chat", json=body) as response:
                if response.status_code != 200:
                    # E.g. 404 when the model isn't downloaded: the details are for the log, not the user
                    details = (await response.aread()).decode(errors="replace")
                    logger.error("Ollama answered %s: %s", response.status_code, details)
                    raise ModelUnavailableError()
                # One JSON object per line. The last one has "done": true, and Ollama's own measurements.
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if "error" in chunk:
                        # Something went wrong after the answer started, e.g. Ollama ran out of memory
                        logger.error("Ollama failed while answering: %s", chunk["error"])
                        raise ModelUnavailableError()
                    if piece := chunk.get("message", {}).get("content", ""):
                        yield piece
                    if chunk.get("done"):
                        if chunk.get("done_reason") == "length":
                            logger.warning("The answer was cut off at %s tokens", MAX_ANSWER_TOKENS)
                        return
        except httpx.HTTPError as error:
            # Ollama isn't running, or took longer than TIMEOUT
            logger.error("Can't get an answer from Ollama at %s: %r", self._client.base_url, error)
            raise ModelUnavailableError() from error

    async def aclose(self) -> None:
        await self._client.aclose()


def get_llm(request: Request) -> OllamaClient:
    """The client the API created when it started (app/main.py). Tests replace it with a stand-in."""
    return request.app.state.llm


Llm = Annotated[OllamaClient, Depends(get_llm)]
