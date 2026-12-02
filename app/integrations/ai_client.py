"""AI access through any OpenAI-compatible API (OpenAI, Control Center, Ollama). See ADR 0004."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

import httpx

from app.shared.config import Settings
from app.shared.context import get_request_id

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class ChatResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int


class AIClient(ABC):
    @abstractmethod
    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        """Return one complete reply."""

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input text, in the same order."""

    @abstractmethod
    async def aclose(self) -> None: ...


class AIClientError(Exception):
    """The AI provider failed or returned something unusable."""


class OpenAICompatibleClient(AIClient):
    def __init__(self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
        headers = {}
        if settings.ai_api_key:
            headers["Authorization"] = f"Bearer {settings.ai_api_key.get_secret_value()}"
        self._http = httpx.AsyncClient(
            base_url=settings.ai_base_url.rstrip("/") + "/",
            headers=headers,
            timeout=settings.ai_timeout_seconds,
            transport=transport,
        )
        self._chat_model = settings.ai_chat_model
        self._embedding_model = settings.ai_embedding_model

    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        body = {
            "model": model or self._chat_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        data = await self._post("chat/completions", body)
        try:
            usage = data.get("usage") or {}
            return ChatResult(
                text=data["choices"][0]["message"]["content"] or "",
                model=data.get("model", body["model"]),
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise AIClientError("Unexpected chat response shape") from exc

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        data = await self._post("embeddings", {"model": self._embedding_model, "input": texts})
        try:
            items = sorted(data["data"], key=lambda item: item["index"])
            return [item["embedding"] for item in items]
        except (KeyError, TypeError) as exc:
            raise AIClientError("Unexpected embeddings response shape") from exc

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        # Pass the request id so Control Center traces link back to this request.
        headers = {"X-Request-ID": rid} if (rid := get_request_id()) else {}
        try:
            response = await self._http.post(path, json=body, headers=headers)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise AIClientError(f"AI provider returned {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise AIClientError(f"AI provider unreachable: {type(exc).__name__}") from exc
        result: dict[str, Any] = response.json()
        return result
