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
        context: dict[str, Any] | None = None,
        status_code: int = 200,
    ) -> Response:
        rendered = self.environment.get_template(template).render(**(context or {}))

        return Response.html(
            rendered,
            status_code=status_code,
        )
