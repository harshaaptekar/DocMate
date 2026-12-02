"""Builds the app's long-lived dependencies from settings (Factory) and closes them on shutdown."""

from dataclasses import dataclass, field

from redis.asyncio import Redis

from app.db.session import Database
from app.health import CacheCheck, DatabaseCheck, HealthCheck
from app.integrations.ai_client import AIClient, OpenAICompatibleClient
from app.ratelimit import InMemoryRateLimiter, RateLimiter, RateLimitPolicy, RedisRateLimiter
from app.shared.config import Settings

MEMORY_CACHE_URL = "memory://"


@dataclass
class Resources:
    database: Database
    ai: AIClient
    rate_limiter: RateLimiter
    redis: Redis | None = None
    health_checks: list[HealthCheck] = field(default_factory=list)

    @classmethod
    def from_settings(cls, settings: Settings) -> "Resources":
        database = Database(settings.database_url)
        policy = RateLimitPolicy(
            settings.rate_limit_capacity, settings.rate_limit_refill_per_second
        )
        checks: list[HealthCheck] = [DatabaseCheck(database)]

        redis: Redis | None = None
        limiter: RateLimiter
        if settings.cache_url == MEMORY_CACHE_URL:
            limiter = InMemoryRateLimiter(policy)
        else:
            redis = Redis.from_url(settings.cache_url, decode_responses=True)
            limiter = RedisRateLimiter(policy, redis)
            checks.append(CacheCheck(redis))

        return cls(
            database=database,
            ai=OpenAICompatibleClient(settings),
            rate_limiter=limiter,
            redis=redis,
            health_checks=checks,
        )

    async def close(self) -> None:
        await self.ai.aclose()
        if self.redis is not None:
            await self.redis.aclose()
        await self.database.dispose()
