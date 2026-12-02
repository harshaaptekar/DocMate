"""Readiness checks for dependencies. Each check is small; `run()` adds timing + timeout."""

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from redis.asyncio import Redis

from app.db.session import Database


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    ok: bool
    latency_ms: float
    error: str | None = None


class HealthCheck(ABC):
    name: str
    timeout_seconds: float = 2.0

    async def run(self) -> CheckResult:
        started = time.perf_counter()
        try:
            async with asyncio.timeout(self.timeout_seconds):
                await self._probe()
            error = None
        except TimeoutError:
            error = "timeout"
        except Exception as exc:  # report any failure, never crash the health endpoint
            error = type(exc).__name__
        latency = round((time.perf_counter() - started) * 1000, 2)
        return CheckResult(self.name, error is None, latency, error)

    @abstractmethod
    async def _probe(self) -> None: ...


class DatabaseCheck(HealthCheck):
    name = "database"

    def __init__(self, database: Database):
        self._database = database

    async def _probe(self) -> None:
        await self._database.ping()


class CacheCheck(HealthCheck):
    name = "cache"

    def __init__(self, redis: Redis):
        self._redis = redis

    async def _probe(self) -> None:
        await self._redis.ping()
