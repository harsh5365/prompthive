"""Fixed 60-second windows shared across protected API routes."""

from collections import OrderedDict
from collections.abc import Callable
from math import ceil
from threading import Lock
from time import monotonic

from redis import Redis


# Check every quota before charging any of them, even with concurrent workers.
_CONSUME = """
local result = {0}
for i, key in ipairs(KEYS) do
    local remaining = tonumber(ARGV[i]) - tonumber(redis.call('GET', key) or 0)
    result[i + 1] = math.max(0, remaining)
    if remaining <= 0 then
        result[1] = math.max(result[1], math.ceil(redis.call('PTTL', key) / 1000), 1)
    end
end
if result[1] == 0 then
    for i, key in ipairs(KEYS) do
        if redis.call('INCR', key) == 1 then redis.call('EXPIRE', key, 60) end
        result[i + 1] = result[i + 1] - 1
    end
end
return result
"""


def rate_limit[**P, R](per_minute: int) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Declare a protected endpoint's quota without wrapping its FastAPI signature."""
    if type(per_minute) is not int or per_minute < 1:
        raise ValueError("per_minute must be a positive integer")

    def decorate(endpoint: Callable[P, R]) -> Callable[P, R]:
        setattr(endpoint, "__requests_per_minute__", per_minute)
        return endpoint

    return decorate


def parse_route_limits(setting: str, routes: set[str]) -> dict[str, int]:
    limits: dict[str, int] = {}
    for entry in setting.split(",") if setting.strip() else ():
        route, _, value = entry.strip().partition("=")
        if route not in routes or route in limits or not value.isdecimal() or int(value) < 1:
            raise ValueError(f"Invalid API_ROUTE_LIMITS entry: {entry}")
        limits[route] = int(value)
    return limits


class RateLimiter:
    def __init__(self, limit: int, redis_url: str | None = None) -> None:
        if limit < 1:
            raise ValueError("API_REQUESTS_PER_MINUTE must be positive")
        self.limit = limit
        self.route_limits: dict[str, int] = {}
        self.redis = Redis.from_url(
            redis_url, socket_connect_timeout=1, socket_timeout=1
        ) if redis_url else None
        self._windows: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self._lock = Lock()

    def close(self) -> None:
        if self.redis is not None:
            self.redis.close()

    def consume(
        self, identity: str, route: str = "", route_limit: int | None = None
    ) -> tuple[int, list[int]]:
        """Return retry delay (zero if admitted) and remaining global/route counts."""
        key = f"prompthive:rate:{identity}"
        quotas = {key: self.limit}
        if route_limit is not None:
            quotas[f"{key}:{route}"] = route_limit
        if self.redis is not None:
            retry, *remaining = self.redis.eval(_CONSUME, len(quotas), *quotas, *quotas.values())
            return retry, remaining

        with self._lock:
            now = monotonic()
            # Insertion order matches expiry order because hits never extend a window.
            while self._windows and next(iter(self._windows.values()))[0] <= now:
                self._windows.popitem(last=False)
            retry = 0
            remaining = []
            for name, limit in quotas.items():
                expires, count = self._windows.get(name, (now + 60, 0))
                remaining.append(max(0, limit - count))
                if count >= limit:
                    retry = max(retry, ceil(expires - now))
            if retry:
                return retry, remaining
            for name in quotas:
                expires, count = self._windows.get(name, (now + 60, 0))
                self._windows[name] = expires, count + 1
            return 0, [left - 1 for left in remaining]
