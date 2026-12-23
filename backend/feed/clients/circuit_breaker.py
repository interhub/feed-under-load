import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto


@dataclass(frozen=True)
class CircuitBreakerSettings:
    window_seconds: float = 10.0
    min_calls: int = 10
    max_error_share: float = 0.5
    open_seconds: float = 5.0


class Permit(Enum):
    CALL = auto()
    PROBE = auto()


class CircuitBreaker:
    """Stops calls to a neighbour whose recent error share is too high.

    Each permit from `acquire` is finished with exactly one of `record` or `release`.
    """

    def __init__(
        self,
        settings: CircuitBreakerSettings,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._outcomes: deque[tuple[float, bool]] = deque()
        self._opened_at: float | None = None
        self._is_probing = False

    def acquire(self) -> Permit | None:
        """Return a permit for one call, or None while the breaker is open."""
        if self._opened_at is None:
            return Permit.CALL
        if self._is_probing or self._clock() - self._opened_at < self._settings.open_seconds:
            return None
        self._is_probing = True
        return Permit.PROBE

    def record(self, permit: Permit, *, succeeded: bool) -> None:
        if permit is Permit.PROBE:
            self._is_probing = False
            self._opened_at = None if succeeded else self._clock()
            return
        # A call admitted before the breaker opened does not change the open state.
        if self._opened_at is not None:
            return
        now = self._clock()
        self._outcomes.append((now, succeeded))
        while self._outcomes[0][0] <= now - self._settings.window_seconds:
            self._outcomes.popleft()
        failed_count = sum(not outcome for _, outcome in self._outcomes)
        if (
            len(self._outcomes) >= self._settings.min_calls
            and failed_count / len(self._outcomes) > self._settings.max_error_share
        ):
            self._opened_at = now
            self._outcomes.clear()

    def release(self, permit: Permit) -> None:
        """Give a permit back without an outcome, for a call abandoned by its caller."""
        if permit is Permit.PROBE:
            self._is_probing = False
