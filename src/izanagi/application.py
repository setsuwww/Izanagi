import importlib.util
import inspect
import mimetypes
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from izanagi.core.assets import ViteAssets
from izanagi.core.config import Config
from izanagi.core.request import Request
from izanagi.core.response import Response
from izanagi.core.router import Router
from izanagi.core.templates import TemplateRenderer
from izanagi.engine.asgi import ASGIEngine

Middleware = Callable[..., Any]


class Application:
    def __init__(
        self,
        project_root: Path | str | None = None,
        view_directory: Path | str | None = None,
        debug: bool = True,
    ) -> None:
        self.config = Config.from_project(
            project_root=project_root,
            view_directory=view_directory,
            debug=debug,
        )
        self.templates = TemplateRenderer(self.config.view_directory)
        self.assets = ViteAssets(
            project_root=self.config.project_root,
            debug=self.config.debug,
        )
        self.templates.add_global("vite", self.assets.render)
        self.router = Router()
        self.middlewares: list[Middleware] = []
        self.middleware_groups: dict[str, list[Middleware]] = {}
        self.engine = ASGIEngine(self)
        self._load_project_routes()

    def _load_project_routes(self) -> None:
        route_directory = self.config.project_root / "app" / "route"

        if not route_directory.is_dir():
            return

        project_root = str(self.config.project_root)
        added_to_path = project_root not in sys.path

        if added_to_path:
            sys.path.insert(0, project_root)

        previous_modules = set(sys.modules)

        try:
            for path in sorted(route_directory.glob("*_route.py")):
                module_name = f"_izanagi_project_route_{path.stem}"

                spec = importlib.util.spec_from_file_location(
                    module_name,
                    path,
                )

                if spec is None or spec.loader is None:
                    raise ImportError(f"Cannot load route module: {path.name}")

                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module

                spec.loader.exec_module(module)

                register = getattr(module, "register", None)

                if not callable(register):
                    raise TypeError(f"Route module '{path.name}' must define register(app).")

                register(self)

        finally:
            if added_to_path:
                sys.path.remove(project_root)

            for module_name in set(sys.modules) - previous_modules:
                module = sys.modules[module_name]
                module_file = getattr(module, "__file__", None)

                if module_file is None:
                    continue

                try:
                    Path(module_file).resolve().relative_to(self.config.project_root)
                except ValueError:
                    continue

                sys.modules.pop(module_name, None)

    def render(
        self,
        template: str,
        context: dict[str, Any] | None = None,
        status_code: int = 200,
        **data: Any,
    ) -> Response:
        return self.templates.render(
            template,
            context=context,
            status_code=status_code,
            **data,
        )

    def template_global(self, name: str, value: Any) -> None:
        self.templates.add_global(name, value)

    def template_filter(self, name: str, function: Callable) -> None:
        self.templates.add_filter(name, function)

    def _resolve_build_asset(self, path: str) -> Response | None:
        if not path.startswith("/build/"):
            return None

        relative_path = Path(path.removeprefix("/build/"))
        build_root = (self.config.project_root / "public" / "build").resolve()
        candidate = (build_root / relative_path).resolve()

        if not candidate.is_relative_to(build_root):
            return Response.not_found()

        if not candidate.is_file():
            return Response.not_found()

        content_type, _ = mimetypes.guess_type(candidate.name)

        return Response(
            body=candidate.read_bytes(),
            headers={
                "content-type": content_type or "application/octet-stream",
                "cache-control": "public, max-age=31536000, immutable",
            },
        )

    def middleware(self, handler: Middleware) -> Middleware:
        if not callable(handler):
            raise TypeError("Middleware must be callable.")

        self.middlewares.append(handler)
        return handler

    def middleware_group(
        self,
        name: str,
        middlewares: list[Middleware],
    ) -> None:
        if not name or not name.isidentifier():
            raise ValueError(f"Invalid middleware group name: {name}")

        if name in self.middleware_groups:
            raise ValueError(f"Middleware group '{name}' already exists.")

        if not all(callable(item) for item in middlewares):
            raise TypeError("All middleware group members must be callable.")

        self.middleware_groups[name] = list(middlewares)

    def _resolve_route_middlewares(
        self,
        group_names: list[str] | None,
    ) -> list[Middleware]:
        resolved: list[Middleware] = []

        for name in group_names or []:
            if name not in self.middleware_groups:
                raise ValueError(f"Unknown middleware group: '{name}'.")

            resolved.extend(self.middleware_groups[name])

        return resolved

    def route(
        self,
        path: str,
        methods: list[str] | None = None,
        middleware: list[str] | None = None,
    ):
        allowed_methods = methods or ["GET"]

        def decorator(handler: Callable):
            route_middlewares = self._resolve_route_middlewares(middleware)

            for method in allowed_methods:
                self.router.add(
                    method,
                    path,
                    handler,
                    middlewares=route_middlewares,
                )

            return handler

        return decorator

    def get(self, path: str, middleware: list[str] | None = None):
        return self.route(path, ["GET"], middleware)

    def post(self, path: str, middleware: list[str] | None = None):
        return self.route(path, ["POST"], middleware)

    def put(self, path: str, middleware: list[str] | None = None):
        return self.route(path, ["PUT"], middleware)

    def patch(self, path: str, middleware: list[str] | None = None):
        return self.route(path, ["PATCH"], middleware)

    def delete(self, path: str, middleware: list[str] | None = None):
        return self.route(path, ["DELETE"], middleware)

    async def _resolve_handler(
        self,
        handler: Callable,
        request: Request,
    ) -> Response:
        result = handler(request)

        if inspect.isawaitable(result):
            result = await result

        return self._make_response(result)

    @staticmethod
    def _make_response(result: Any) -> Response:
        if isinstance(result, Response):
            return result

        if isinstance(result, (dict, list)):
            return Response.json(result)

        if isinstance(result, bytes):
            return Response(body=result)

        if isinstance(result, str):
            return Response.text(result)

        if result is None:
            return Response(status_code=204)

        raise TypeError(f"Unsupported response type: {type(result).__name__}")

    def _resolve_view(self, path: str) -> Response | None:
        view_root = self.config.view_directory.resolve()

        build_asset = self._resolve_build_asset(path)

        if build_asset is not None:
            return build_asset

        if path == "/":
            relative_path = Path("index.html")
        else:
            relative_path = Path(path.lstrip("/"))

            if relative_path.parts and relative_path.parts[0] in {
                "layouts",
                "components",
            }:
                return None

            if relative_path.suffix == "":
                nested_index = view_root / relative_path / "index.html"

                if nested_index.is_file():
                    relative_path = relative_path / "index.html"
                else:
                    relative_path = relative_path.with_suffix(".html")

        candidate = (view_root / relative_path).resolve()

        if not candidate.is_relative_to(view_root):
            return None

        if not candidate.is_file():
            return None

        content_type, _ = mimetypes.guess_type(candidate.name)

        if candidate.suffix.lower() in {".html", ".htm", ".xml"}:
            return self.templates.render(relative_path.as_posix())

        return Response(
            body=candidate.read_bytes(),
            headers={
                "content-type": content_type or "application/octet-stream",
            },
        )

    async def _dispatch_request(self, request: Request) -> Response:
        match = self.router.match_route(request.method, request.path)

        if match:
            route, parameters = match
            request.path_params = parameters

            return await self._run_middlewares(
                request,
                [*self.middlewares, *route.middlewares],
                endpoint=lambda: self._resolve_handler(route.handler, request),
            )

        async def resolve_view() -> Response:
            response = self._resolve_view(request.path)
            return response if response is not None else Response.not_found()

        return await self._run_middlewares(
            request,
            self.middlewares,
            endpoint=resolve_view,
        )

    async def _run_middlewares(
        self,
        request: Request,
        middlewares: list[Middleware],
        endpoint: Callable[[], Any],
        index: int = 0,
    ) -> Response:
        if index >= len(middlewares):
            result = endpoint()

            if inspect.isawaitable(result):
                result = await result

            return self._make_response(result)

        middleware = middlewares[index]

        async def call_next(next_request: Request) -> Response:
            return await self._run_middlewares(
                next_request,
                middlewares,
                endpoint,
                index + 1,
            )

        result = middleware(request, call_next)

        if inspect.isawaitable(result):
            result = await result

        return self._make_response(result)

    async def _handle_http(self, scope: dict, receive, send) -> None:
        request = Request(scope, receive)

        try:
            response = await self._dispatch_request(request)
        except Exception:
            if self.config.debug:
                raise

            response = Response.text(
                "Internal Server Error",
                status_code=500,
            )

        headers = {
            **response.headers,
            "content-length": str(len(response.body)),
        }

        raw_headers = [
            (key.lower().encode("latin-1"), value.encode("latin-1"))
            for key, value in headers.items()
        ]

        await send(
            {
                "type": "http.response.start",
                "status": response.status_code,
                "headers": raw_headers,
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b"" if request.method == "HEAD" else response.body,
            }
        )

    async def __call__(self, scope, receive, send) -> None:
        await self.engine(scope, receive, send)
