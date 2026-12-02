from collections.abc import Callable, Iterator

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from app.db.session import Database
from app.health import HealthCheck
from app.integrations.ai_client import AIClient, ChatMessage, ChatResult
from app.main import create_app
from app.ratelimit import InMemoryRateLimiter, RateLimitPolicy
from app.resources import Resources
from app.shared.config import Settings
from app.shared.errors import NotFoundError


class FakeAIClient(AIClient):
    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> ChatResult:
        return ChatResult("fake reply", model or "fake", 1, 1)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0, 1.0] for _ in texts]

    async def aclose(self) -> None:
        pass


class StaticCheck(HealthCheck):
    def __init__(self, name: str, fail: bool = False):
        self.name = name
        self._fail = fail

    async def _probe(self) -> None:
        if self._fail:
            raise ConnectionError


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        cache_url="memory://",
        database_url="postgresql+asyncpg://unused:unused@localhost:1/unused",
        rate_limit_capacity=5,
        rate_limit_refill_per_second=0.001,
    )


# Extra routes used only by tests, to exercise the error paths.
test_router = APIRouter()


@test_router.get("/boom")
async def boom() -> None:
    raise RuntimeError("secret internal detail")


@test_router.get("/missing")
async def missing() -> None:
    raise NotFoundError("File not found")


@test_router.get("/items/{item_id}")
async def get_item(item_id: int) -> dict[str, int]:
    return {"item_id": item_id}


AppFactory = Callable[..., FastAPI]


@pytest.fixture
def make_app(settings: Settings) -> AppFactory:
    def factory(checks: list[HealthCheck] | None = None) -> FastAPI:
        resources = Resources(
            database=Database(settings.database_url),
            ai=FakeAIClient(),
            rate_limiter=InMemoryRateLimiter(
                RateLimitPolicy(settings.rate_limit_capacity, settings.rate_limit_refill_per_second)
            ),
            health_checks=checks if checks is not None else [StaticCheck("database")],
        )
        app = create_app(settings, resources)
        app.include_router(test_router)
        return app

    return factory


@pytest.fixture
def client(make_app: AppFactory) -> Iterator[TestClient]:
    with TestClient(make_app()) as test_client:
        yield test_client
