import html
import json
import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

from markupsafe import Markup


class ViteAssets:
    def __init__(
        self,
        project_root: Path | str,
        debug: bool = True,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.debug = debug

        self.build_directory = self.project_root / "public" / "build"
        self.manifest_path = self.build_directory / "manifest.json"
        self.config_path = self.project_root / "vite.config.js"

        self.dev_server_url = os.getenv(
            "VITE_DEV_SERVER_URL",
            "http://127.0.0.1:5173",
        ).rstrip("/")

    @staticmethod
    def _validate_entry(entry: str) -> str:
        if not isinstance(entry, str) or not entry.strip():
            raise ValueError("Vite entry must be a non-empty string.")

        normalized = entry.replace("\\", "/").lstrip("/")

        if ".." in Path(normalized).parts:
            raise ValueError("Vite entry cannot contain parent directory traversal.")

        if not re.fullmatch(r"[a-zA-Z0-9_./@-]+", normalized):
            raise ValueError("Invalid Vite entry path.")

        return normalized

    @staticmethod
    def _validate_asset_path(path: str) -> str:
        if not isinstance(path, str) or not path.strip():
            raise TypeError("Vite asset path must be a non-empty string.")

        normalized = path.replace("\\", "/")

        if normalized.startswith("/") or ".." in Path(normalized).parts:
            raise ValueError("Invalid asset path in Vite manifest.")

        if not re.fullmatch(r"[a-zA-Z0-9_./@-]+", normalized):
            raise ValueError("Invalid asset path in Vite manifest.")

        return normalized

    @classmethod
    def _url(cls, path: str) -> str:
        normalized = cls._validate_asset_path(path)
        return "/build/" + quote(normalized, safe="/@._-")

    def render(self, entry: str = "resources/js/app.js") -> Markup:
        entry = self._validate_entry(entry)

        if not self.config_path.is_file():
            return Markup("")

        if self.debug:
            return self._render_development(entry)

        return self._render_production(entry)

    def _render_development(self, entry: str) -> Markup:
        parsed = urlsplit(self.dev_server_url)

        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("VITE_DEV_SERVER_URL must be a valid HTTP or HTTPS URL.")

        base_url = self.dev_server_url

        client_url = html.escape(f"{base_url}/@vite/client", quote=True)
        entry_url = html.escape(
            f"{base_url}/{quote(entry, safe='/@._-')}",
            quote=True,
        )

        return Markup(
            f'<script type="module" src="{client_url}"></script>\n'
            f'<script type="module" src="{entry_url}"></script>'
        )

    def _load_manifest(self) -> dict:
        if not self.manifest_path.is_file():
            raise RuntimeError(
                "Vite manifest not found. Run `npm run build` before "
                "starting Izanagi in production."
            )

        try:
            manifest = json.loads(
                self.manifest_path.read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError("Unable to read the Vite manifest.") from error

        if not isinstance(manifest, dict):
            raise TypeError("Invalid Vite manifest format.")

        return manifest

    def _render_production(self, entry: str) -> Markup:
        manifest = self._load_manifest()

        if entry not in manifest:
            raise RuntimeError(
                f"Vite entry '{entry}' was not found in the manifest."
            )

        css_files: list[str] = []
        module_files: list[str] = []
        visited: set[str] = set()

        def collect(key: str) -> None:
            if key in visited:
                return

            visited.add(key)

            chunk = manifest.get(key)

            if not isinstance(chunk, dict):
                raise TypeError(f"Invalid Vite manifest entry: {key}")

            css_entries = chunk.get("css", [])
            imports = chunk.get("imports", [])

            if not isinstance(css_entries, list):
                raise TypeError(f"Invalid CSS entries in manifest: {key}")

            if not isinstance(imports, list):
                raise TypeError(f"Invalid imports in manifest: {key}")

            for css_file in css_entries:
                validated = self._validate_asset_path(css_file)

                if validated not in css_files:
                    css_files.append(validated)

            for imported in imports:
                if not isinstance(imported, str):
                    raise TypeError(f"Invalid import entry in manifest: {key}")

                collect(imported)

                imported_chunk = manifest[imported]
                imported_file = imported_chunk.get("file")

                if imported_file:
                    validated = self._validate_asset_path(imported_file)

                    if validated not in module_files:
                        module_files.append(validated)

        collect(entry)

        main_chunk = manifest[entry]

        if not isinstance(main_chunk, dict):
            raise TypeError(f"Invalid Vite manifest entry: {entry}")

        main_file = main_chunk.get("file")

        if not isinstance(main_file, str):
            raise TypeError(f"Vite entry '{entry}' has no output file.")

        main_file = self._validate_asset_path(main_file)

        tags: list[str] = []

        for css_file in css_files:
            tags.append(
                f'<link rel="stylesheet" href="{self._url(css_file)}">'
            )

        for module_file in module_files:
            tags.append(
                f'<link rel="modulepreload" href="{self._url(module_file)}">'
            )

        if main_file.endswith(".css"):
            tags.append(
                f'<link rel="stylesheet" href="{self._url(main_file)}">'
            )
        else:
            tags.append(
                f'<script type="module" src="{self._url(main_file)}"></script>'
            )

        return Markup("\n".join(tags))
