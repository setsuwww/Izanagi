from collections.abc import Mapping
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from izanagi.core.response import Response


class TemplateRenderer:
    def __init__(self, directory: Path | str) -> None:
        self.directory = Path(directory).resolve()

        self.environment = Environment(
            loader=FileSystemLoader(self.directory),
            autoescape=select_autoescape(
                enabled_extensions=("html", "htm", "xml"),
                default_for_string=True,
            ),
        )

    def render(
        self,
        template: str,
        context: Mapping[str, Any] | None = None,
        status_code: int = 200,
        **data: Any,
    ) -> Response:
        """
        Render a Jinja2 template into an HTML response.

        Values passed through **data override matching keys in context.
        """
        if context is not None and not isinstance(context, Mapping):
            raise TypeError("Template context must be a mapping.")

        template_context = dict(context or {})
        template_context.update(data)

        rendered = self.environment.get_template(template).render(**template_context)

        return Response.html(
            rendered,
            status_code=status_code,
        )

    def add_global(self, name: str, value: Any) -> None:
        """Register a global value or helper available in all templates."""
        if not name or not isinstance(name, str):
            raise ValueError("Template global name must be a non-empty string.")

        self.environment.globals[name] = value

    def add_filter(self, name: str, function: Any) -> None:
        """Register a custom Jinja2 filter."""
        if not name or not isinstance(name, str):
            raise ValueError("Template filter name must be a non-empty string.")

        if not callable(function):
            raise TypeError("Template filter must be callable.")

        self.environment.filters[name] = function
