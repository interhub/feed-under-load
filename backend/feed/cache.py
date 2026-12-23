from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

CONNECT_TIMEOUT_SECONDS = 0.2
REQUEST_SOCKET_TIMEOUT_SECONDS = 0.5
# Longer than the blocking read of the event stream
WORKER_SOCKET_TIMEOUT_SECONDS = 5.0


def create_redis(redis_url: str, socket_timeout_seconds: float) -> Redis:
    """Build a client without its own retries: a dead Redis must fail fast."""
    return Redis.from_url(
        redis_url,
        decode_responses=True,
        protocol=2,
        socket_connect_timeout=CONNECT_TIMEOUT_SECONDS,
        socket_timeout=socket_timeout_seconds,
        retry=Retry(NoBackoff(), 0),
    )
