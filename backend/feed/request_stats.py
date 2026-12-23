from collections import Counter

from starlette.types import ASGIApp, Receive, Scope, Send


class RequestStatsMiddleware:
    """Count handled requests of this process per route path."""

    def __init__(self, app: ASGIApp, counter: Counter[str]) -> None:
        self.app = app
        self.counter = counter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await self.app(scope, receive, send)
        finally:
            # The router stores the matched route in the scope; unknown paths are not counted
            route = scope.get("route")
            if route is not None:
                self.counter[route.path] += 1
