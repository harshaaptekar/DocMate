import fakeredis
import pytest

from app.ratelimit import InMemoryRateLimiter, RateLimiter, RateLimitPolicy, RedisRateLimiter

POLICY = RateLimitPolicy(capacity=3, refill_per_second=1.0)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


async def test_in_memory_allows_burst_then_blocks() -> None:
    limiter = InMemoryRateLimiter(POLICY, clock=FakeClock())
    decisions = [await limiter.hit("a") for _ in range(4)]
    assert [d.allowed for d in decisions] == [True, True, True, False]
    assert [d.remaining for d in decisions[:3]] == [2, 1, 0]
    assert decisions[3].retry_after_seconds == 1


async def test_in_memory_refills_over_time() -> None:
    clock = FakeClock()
    limiter = InMemoryRateLimiter(POLICY, clock=clock)
    for _ in range(3):
        await limiter.hit("a")
    assert not (await limiter.hit("a")).allowed
    clock.now += 2
    assert (await limiter.hit("a")).allowed


async def test_in_memory_never_exceeds_capacity() -> None:
    clock = FakeClock()
    limiter = InMemoryRateLimiter(POLICY, clock=clock)
    await limiter.hit("a")
    clock.now += 1000
    assert (await limiter.hit("a")).remaining == POLICY.capacity - 1


@pytest.fixture
async def redis_limiter() -> RateLimiter:
    redis = fakeredis.FakeAsyncRedis(decode_responses=True)
    return RedisRateLimiter(POLICY, redis)


async def test_redis_allows_burst_then_blocks(redis_limiter: RateLimiter) -> None:
    decisions = [await redis_limiter.hit("a") for _ in range(4)]
    assert [d.allowed for d in decisions] == [True, True, True, False]
    assert decisions[3].retry_after_seconds >= 1


async def test_redis_keys_are_independent(redis_limiter: RateLimiter) -> None:
    for _ in range(3):
        await redis_limiter.hit("a")
    assert (await redis_limiter.hit("b")).allowed
