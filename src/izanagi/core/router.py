import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

Handler = Callable[..., Any]


@dataclass
class Route:
    method: str
    path: str
    handler: Handler
    pattern: re.Pattern
    parameter_names: list[str]
    middlewares: list[Handler] = field(default_factory=list)


class Router:
    def __init__(self) -> None:
        self.routes: list[Route] = []

    @staticmethod
    def _compile_path(path: str) -> tuple[re.Pattern, list[str]]:
        normalized = "/" + path.strip("/") if path != "/" else "/"
        names: list[str] = []
        parts: list[str] = []

        for segment in normalized.strip("/").split("/") if normalized != "/" else []:
            if segment.startswith("{") and segment.endswith("}"):
                name = segment[1:-1]

                if not name or not name.isidentifier():
                    raise ValueError(f"Invalid route parameter: {segment}")

                if name in names:
                    raise ValueError(f"Duplicate route parameter: {name}")

                names.append(name)
                parts.append(f"(?P<{name}>[^/]+)")
            else:
                parts.append(re.escape(segment))

        expression = "/" + "/".join(parts) if parts else "/"
        return re.compile(f"^{expression}/?$"), names

    def add(
        self,
        method: str,
        path: str,
        handler: Handler,
        middlewares: list[Handler] | None = None,
    ) -> None:
        pattern, names = self._compile_path(path)

        self.routes.append(
            Route(
                method=method.upper(),
                path=path,
                handler=handler,
                pattern=pattern,
                parameter_names=names,
                middlewares=list(middlewares or []),
            )
        )

    def match_route(
        self,
        method: str,
        path: str,
    ) -> tuple[Route, dict[str, str]] | None:
        for route in self.routes:
            if route.method != method.upper():
                continue

            result = route.pattern.fullmatch(path)

            if result:
                return route, result.groupdict()

        return None

    def match(self, method: str, path: str):
        result = self.match_route(method, path)

        if result is None:
            return None

        route, parameters = result
        return route.handler, parameters
