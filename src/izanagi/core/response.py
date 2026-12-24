import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit


@dataclass
class Response:
    body: str | bytes = b""
    status_code: int = 200
    headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.body, str):
            self.body = self.body.encode("utf-8")

    @classmethod
    def text(
        cls,
        content: str,
        status_code: int = 200,
    ) -> "Response":
        return cls(
            body=content,
            status_code=status_code,
            headers={"content-type": "text/plain; charset=utf-8"},
        )

    @classmethod
    def html(
        cls,
        content: str,
        status_code: int = 200,
    ) -> "Response":
        return cls(
            body=content,
            status_code=status_code,
            headers={"content-type": "text/html; charset=utf-8"},
        )

    @classmethod
    def json(
        cls,
        data: Any,
        status_code: int = 200,
    ) -> "Response":
        return cls(
            body=json.dumps(data, ensure_ascii=False),
            status_code=status_code,
            headers={"content-type": "application/json; charset=utf-8"},
        )

    @classmethod
    def redirect(
        cls,
        location: str,
        status_code: int = 303,
    ) -> "Response":
        if status_code not in {301, 302, 303, 307, 308}:
            raise ValueError("Invalid redirect status code.")

        parsed = urlsplit(location)

        if parsed.scheme or parsed.netloc or not location.startswith("/"):
            raise ValueError("Redirect location must be a local absolute path.")

        return cls(
            status_code=status_code,
            headers={"location": location},
        )

    @classmethod
    def not_found(cls) -> "Response":
        return cls.html("<h1>404 - Not Found</h1>", status_code=404)
