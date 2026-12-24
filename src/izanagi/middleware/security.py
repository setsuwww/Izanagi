from collections.abc import Callable

from izanagi.core.request import Request
from izanagi.core.response import Response


class SecurityHeadersMiddleware:
    def __init__(
        self,
        content_security_policy: str | None = None,
        frame_options: str = "DENY",
        referrer_policy: str = "strict-origin-when-cross-origin",
        permissions_policy: str | None = None,
    ) -> None:
        self.headers = {
            "x-content-type-options": "nosniff",
            "x-frame-options": frame_options,
            "referrer-policy": referrer_policy,
        }

        if content_security_policy is not None:
            self.headers["content-security-policy"] = content_security_policy

        if permissions_policy is not None:
            self.headers["permissions-policy"] = permissions_policy

    async def __call__(
        self,
        request: Request,
        next: Callable,
    ) -> Response:
        response = await next(request)

        for name, value in self.headers.items():
            response.headers.setdefault(name, value)

        return response
