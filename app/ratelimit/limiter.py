"""Token-bucket rate limiting.

Each client has a bucket holding up to `capacity` tokens. Every request takes one token.
Tokens refill at `refill_per_second`. Empty bucket → request is rejected with a retry time.

Two strategies share one interface:
- RedisRateLimiter: shared across all API instances/Lambdas (atomic Lua script in Valkey).
- InMemoryRateLimiter: single process only; for tests and quick local runs.
"""

import asyncio
import math
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, cast

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class RateLimitPolicy:
    capacity: int
    refill_per_second: float

    @property
    def full_refill_seconds(self) -> float:
        return self.capacity / self.refill_per_second


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after_seconds: int  # 0 when allowed


class RateLimiter(ABC):
    def __init__(self, policy: RateLimitPolicy):
        self.policy = policy

    @abstractmethod
    async def hit(self, key: str) -> RateLimitDecision:
        """Take one token for `key` and report whether the request may proceed."""


class InMemoryRateLimiter(RateLimiter):
    def __init__(self, policy: RateLimitPolicy, clock: Any = time.monotonic):
        super().__init__(policy)
        self._clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}  # key -> (tokens, last_refill)
        self._lock = asyncio.Lock()

    async def hit(self, key: str) -> RateLimitDecision:
        async with self._lock:
            now = self._clock()
            tokens, last = self._buckets.get(key, (float(self.policy.capacity), now))
            tokens = min(
                self.policy.capacity, tokens + (now - last) * self.policy.refill_per_second
            )
            if tokens >= 1:
                self._buckets[key] = (tokens - 1, now)
                return RateLimitDecision(True, math.floor(tokens - 1), 0)
            self._buckets[key] = (tokens, now)
            retry = math.ceil((1 - tokens) / self.policy.refill_per_second)
            return RateLimitDecision(False, 0, max(retry, 1))


# Runs atomically inside Valkey, so concurrent requests from many instances can't race.
# Uses the server clock (TIME) so instances with skewed clocks agree.
_TOKEN_BUCKET_LUA = """
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local state = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(state[1]) or capacity
local ts = tonumber(state[2]) or now
tokens = math.min(capacity, tokens + math.max(0, now - ts) * rate)
local allowed = 0
local retry = 0
if tokens >= 1 then
  tokens = tokens - 1
  allowed = 1
else
  retry = math.ceil((1 - tokens) / rate)
end
redis.call('HSET', KEYS[1], 'tokens', tostring(tokens), 'ts', tostring(now))
redis.call('EXPIRE', KEYS[1], math.ceil(capacity / rate) + 1)
return {allowed, math.floor(tokens), retry}
"""


class RedisRateLimiter(RateLimiter):
    def __init__(self, policy: RateLimitPolicy, redis: Redis, prefix: str = "rl"):
        super().__init__(policy)
        self._script = redis.register_script(_TOKEN_BUCKET_LUA)
        self._prefix = prefix

    async def hit(self, key: str) -> RateLimitDecision:
        result = await self._script(
            keys=[f"{self._prefix}:{key}"],
            args=[self.policy.capacity, self.policy.refill_per_second],
        )
        allowed, remaining, retry = (int(v) for v in cast(list[Any], result))
        return RateLimitDecision(bool(allowed), remaining, max(retry, 1) if not allowed else 0)
