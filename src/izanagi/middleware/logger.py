import logging
from collections.abc import Callable
from time import perf_counter

from izanagi.core.request import Request
from izanagi.core.response import Response


class RequestLoggerMiddleware:
    def __init__(
        self,
        logger: logging.Logger | None = None,
    ) -> None:
        self.logger = logger or logging.getLogger("izanagi.access")

    async def __call__(
        self,
        request: Request,
        next: Callable,
    ) -> Response:
        started_at = perf_counter()

        try:
            response = await next(request)
        except Exception:
            duration = (perf_counter() - started_at) * 1000

            self.logger.exception(
                "%s %s failed after %.2fms",
                request.method,
                request.path,
                duration,
            )
            raise

        duration = (perf_counter() - started_at) * 1000

        self.logger.info(
            "%s %s %s %.2fms",
            request.method,
            request.path,
            response.status_code,
            duration,
        )

        return response
