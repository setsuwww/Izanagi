import json
from collections.abc import Callable
from http.cookies import SimpleCookie
from typing import Any
from urllib.parse import parse_qs


class Request:
    def __init__(
        self,
        scope: dict[str, Any],
        receive: Callable,
    ) -> None:
        self.scope = scope
        self._receive = receive
        self._body: bytes | None = None
        self._form: dict[str, str] | None = None

        self.method = scope.get("method", "GET").upper()
        self.path = scope.get("path", "/")

        self.headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }

        self.cookies = self._parse_cookies()
        self.user: dict[str, Any] | None = None
        self.path_params: dict[str, str] = {}

        raw_query = scope.get("query_string", b"").decode("latin-1")
        self.query_params = {
            key: values[-1] if values else ""
            for key, values in parse_qs(
                raw_query,
                keep_blank_values=True,
            ).items()
        }

    def _parse_cookies(self) -> dict[str, str]:
        cookie = SimpleCookie()

        try:
            cookie.load(self.headers.get("cookie", ""))
        except (ValueError, TypeError):
            return {}

        return {key: morsel.value for key, morsel in cookie.items()}

    async def body(self) -> bytes:
        if self._body is None:
            chunks: list[bytes] = []

            while True:
                message = await self._receive()

                if message["type"] != "http.request":
                    continue

                chunks.append(message.get("body", b""))

                if not message.get("more_body", False):
                    break

            self._body = b"".join(chunks)

        return self._body

    async def text(self, encoding: str = "utf-8") -> str:
        return (await self.body()).decode(encoding)

    async def json(self) -> Any:
        return json.loads(await self.text())

    async def form(self, encoding: str = "utf-8") -> dict[str, str]:
        if self._form is not None:
            return self._form

        content_type = self.headers.get("content-type", "")
        media_type = content_type.split(";", maxsplit=1)[0].strip().lower()

        if media_type != "application/x-www-form-urlencoded":
            self._form = {}
            return self._form

        decoded_body = (await self.body()).decode(encoding)

        self._form = {
            key: values[-1] if values else ""
            for key, values in parse_qs(
                decoded_body,
                keep_blank_values=True,
            ).items()
        }

        return self._form
