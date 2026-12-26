import json
from pathlib import Path

import pytest

from izanagi.core.assets import ViteAssets


def setup_vite_project(tmp_path: Path) -> None:
    (tmp_path / "vite.config.js").write_text(
        "export default {};",
        encoding="utf-8",
    )


def test_vite_returns_empty_without_configuration(tmp_path: Path):
    assets = ViteAssets(tmp_path)

    assert str(assets.render()) == ""


def test_vite_development_assets(tmp_path: Path, monkeypatch):
    setup_vite_project(tmp_path)

    monkeypatch.setenv(
        "VITE_DEV_SERVER_URL",
        "http://localhost:5173",
    )

    assets = ViteAssets(tmp_path, debug=True)
    result = str(assets.render())

    assert "http://localhost:5173/@vite/client" in result
    assert "http://localhost:5173/resources/js/app.js" in result


def test_vite_rejects_invalid_development_url(tmp_path: Path, monkeypatch):
    setup_vite_project(tmp_path)

    monkeypatch.setenv(
        "VITE_DEV_SERVER_URL",
        "javascript:alert(1)",
    )

    assets = ViteAssets(tmp_path, debug=True)

    with pytest.raises(ValueError, match="valid HTTP or HTTPS URL"):
        assets.render()


def test_vite_production_manifest(tmp_path: Path):
    setup_vite_project(tmp_path)

    build = tmp_path / "public" / "build"
    build.mkdir(parents=True)

    manifest = {
        "resources/js/app.js": {
            "file": "assets/app-123.js",
            "src": "resources/js/app.js",
            "isEntry": True,
            "imports": ["_shared.js"],
            "css": ["assets/app-123.css"],
        },
        "_shared.js": {
            "file": "assets/shared-123.js",
            "css": ["assets/shared-123.css"],
        },
    }

    (build / "manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    assets = ViteAssets(tmp_path, debug=False)
    result = str(assets.render())

    assert "/build/assets/app-123.css" in result
    assert "/build/assets/shared-123.css" in result
    assert "/build/assets/shared-123.js" in result
    assert "/build/assets/app-123.js" in result


def test_vite_production_requires_manifest(tmp_path: Path):
    setup_vite_project(tmp_path)

    assets = ViteAssets(tmp_path, debug=False)

    with pytest.raises(RuntimeError, match="manifest not found"):
        assets.render()


def test_vite_rejects_path_traversal(tmp_path: Path):
    assets = ViteAssets(tmp_path)

    with pytest.raises(ValueError, match="parent directory traversal"):
        assets.render("../../secret.js")


def test_vite_rejects_missing_manifest_entry(tmp_path: Path):
    setup_vite_project(tmp_path)

    build = tmp_path / "public" / "build"
    build.mkdir(parents=True)

    (build / "manifest.json").write_text(
        "{}",
        encoding="utf-8",
    )

    assets = ViteAssets(tmp_path, debug=False)

    with pytest.raises(RuntimeError, match="not found in the manifest"):
        assets.render()


def test_vite_rejects_manifest_asset_traversal(tmp_path: Path):
    setup_vite_project(tmp_path)

    build = tmp_path / "public" / "build"
    build.mkdir(parents=True)

    manifest = {
        "resources/js/app.js": {
            "file": "../../secret.js",
        },
    }

    (build / "manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    assets = ViteAssets(tmp_path, debug=False)

    with pytest.raises(ValueError, match="Invalid asset path"):
        assets.render()


def test_vite_rejects_invalid_manifest_structure(tmp_path: Path):
    setup_vite_project(tmp_path)

    build = tmp_path / "public" / "build"
    build.mkdir(parents=True)

    (build / "manifest.json").write_text(
        json.dumps({
            "resources/js/app.js": {
                "file": "assets/app.js",
                "css": "not-a-list",
            },
        }),
        encoding="utf-8",
    )

    assets = ViteAssets(tmp_path, debug=False)

    with pytest.raises(TypeError, match="Invalid CSS entries"):
        assets.render()
