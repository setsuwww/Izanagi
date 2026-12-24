from collections.abc import Callable

from izanagi.core.request import Request
from izanagi.core.response import Response


class CORSMiddleware:
    def __init__(
        self,
        allowed_origins: list[str] | None = None,
        allow_methods: list[str] | None = None,
        allow_headers: list[str] | None = None,
        expose_headers: list[str] | None = None,
        allow_credentials: bool = False,
        max_age: int = 600,
    ) -> None:
        self.allowed_origins = allowed_origins or ["*"]
        self.allow_methods = [
            method.upper()
            for method in (allow_methods or ["GET", "POST", "PUT", "PATCH", "DELETE"])
        ]
        self.allow_headers = allow_headers or ["*"]
        self.expose_headers = expose_headers or []
        self.allow_credentials = allow_credentials
        self.max_age = max_age

        if allow_credentials and "*" in self.allowed_origins:
            raise ValueError("Wildcard origins cannot be used with credentials.")

        if max_age < 0:
            raise ValueError("CORS max_age cannot be negative.")

    def _allowed_origin(self, origin: str) -> str | None:
        if "*" in self.allowed_origins and not self.allow_credentials:
            return "*"

        if origin in self.allowed_origins:
            return origin

        return None

    @staticmethod
    def _add_vary(headers: dict[str, str], value: str) -> None:
        existing_key = next(
            (key for key in headers if key.lower() == "vary"),
            None,
        )

        if existing_key is None:
            headers["vary"] = value
            return

        values = [item.strip() for item in headers[existing_key].split(",")]

        if value.lower() not in {item.lower() for item in values}:
            values.append(value)

        headers[existing_key] = ", ".join(values)

    def _cors_headers(self, origin: str) -> dict[str, str]:
        allowed_origin = self._allowed_origin(origin)

        if allowed_origin is None:
            return {}

        headers = {
            "access-control-allow-origin": allowed_origin,
        }

        if self.allow_credentials:
            headers["access-control-allow-credentials"] = "true"

        if self.expose_headers:
            headers["access-control-expose-headers"] = ", ".join(self.expose_headers)

        if allowed_origin != "*":
            headers["vary"] = "Origin"

        return headers

    async def __call__(
        self,
        request: Request,
        next: Callable,
    ) -> Response:
        origin = request.headers.get("origin")

        if not origin:
            return await next(request)

        is_preflight = (
            request.method == "OPTIONS" and "access-control-request-method" in request.headers
        )

        if is_preflight:
            requested_method = request.headers["access-control-request-method"].upper()

            allowed_origin = self._allowed_origin(origin)

            if allowed_origin is None or requested_method not in self.allow_methods:
                return Response(status_code=403)

            requested_headers = [
                item.strip()
                for item in request.headers.get("access-control-request-headers", "").split(",")
                if item.strip()
            ]

            if "*" not in self.allow_headers:
                allowed_headers = {item.lower() for item in self.allow_headers}

                if any(item.lower() not in allowed_headers for item in requested_headers):
                    return Response(status_code=403)

            headers = self._cors_headers(origin)
            headers["access-control-allow-methods"] = ", ".join(self.allow_methods)

            if "*" in self.allow_headers:
                if requested_headers:
                    headers["access-control-allow-headers"] = ", ".join(requested_headers)
            elif self.allow_headers:
                headers["access-control-allow-headers"] = ", ".join(self.allow_headers)

            headers["access-control-max-age"] = str(self.max_age)
            self._add_vary(headers, "Origin")
            self._add_vary(
                headers,
                "Access-Control-Request-Method",
            )
            self._add_vary(
                headers,
                "Access-Control-Request-Headers",
            )

            return Response(status_code=204, headers=headers)

        response = await next(request)
        response.headers.update(self._cors_headers(origin))
        return response
