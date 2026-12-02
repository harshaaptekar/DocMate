import json

import httpx
import pytest
from pydantic import SecretStr

from app.integrations.ai_client import AIClientError, ChatMessage, OpenAICompatibleClient
from app.shared.config import Settings


def make_client(handler: httpx.MockTransport) -> OpenAICompatibleClient:
    settings = Settings(
        _env_file=None,
        ai_base_url="https://ai.test/v1",
        ai_api_key=SecretStr("sk-test"),
    )
    return OpenAICompatibleClient(settings, transport=handler)


async def test_chat_sends_openai_request_and_parses_reply() -> None:
    seen: dict[str, object] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["Authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "gpt-test",
                "choices": [{"message": {"role": "assistant", "content": "Hi!"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 2},
            },
        )

    client = make_client(httpx.MockTransport(handle))
    result = await client.chat([ChatMessage("user", "Hello")])

    assert seen["url"] == "https://ai.test/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"] == {
        "model": "gpt-4.1-mini",
        "messages": [{"role": "user", "content": "Hello"}],
    }
    assert (result.text, result.input_tokens, result.output_tokens) == ("Hi!", 7, 2)


async def test_embed_keeps_input_order() -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]}
        )

    client = make_client(httpx.MockTransport(handle))
    assert await client.embed(["a", "b"]) == [[1.0], [2.0]]
    assert await client.embed([]) == []


async def test_provider_error_becomes_ai_client_error() -> None:
    client = make_client(httpx.MockTransport(lambda _: httpx.Response(503)))
    with pytest.raises(AIClientError, match="503"):
        await client.chat([ChatMessage("user", "Hello")])
