from pathlib import Path
from textwrap import dedent

import pytest

from izanagi import Application
from izanagi.context import create_context


def test_create_context_views_extend_default_layout(tmp_path: Path):
    (tmp_path / "main.py").write_text(
        "from izanagi import Application\napp = Application()\n",
        encoding="utf-8",
    )

    connection = tmp_path / "database" / "connection.py"
    connection.parent.mkdir(parents=True)
    connection.write_text(
        dedent(
            """\
            from pathlib import Path

            from izanagi import Database

            BASE_DIR = Path(__file__).resolve().parent.parent
            DATABASE_PATH = BASE_DIR / "database" / "izanagi.db"

            _database = Database(DATABASE_PATH)

            def get_database() -> Database:
                return _database
            """
        ),
        encoding="utf-8",
    )

    views = tmp_path / "app" / "view"
    (views / "layouts").mkdir(parents=True)

    (views / "layouts" / "app.html").write_text(
        """
        <!DOCTYPE html>
        <html>
        <head>
            <title>{% block title %}Izanagi{% endblock %}</title>
        </head>
        <body>
            <header>Shared Layout</header>
            <main>{% block content %}{% endblock %}</main>
        </body>
        </html>
        """,
        encoding="utf-8",
    )

    created = create_context(tmp_path, "product")

    assert created
    assert (views / "products" / "index.html").is_file()

    app = Application(project_root=tmp_path)

    cases = [
        ("products/index.html", {"items": [{"id": 1, "title": "Keyboard"}]}),
        ("products/create.html", {"error": None}),
        (
            "products/edit.html",
            {
                "item": {
                    "id": 1,
                    "title": "Keyboard",
                    "description": "Mechanical",
                    "is_active": 1,
                },
                "error": None,
            },
        ),
        (
            "products/show.html",
            {
                "item": {
                    "id": 1,
                    "title": "Keyboard",
                    "description": "Mechanical",
                    "is_active": 1,
                }
            },
        ),
    ]

    for template, context in cases:
        response = app.render(template, context)
        html = response.body.decode()

        assert response.status_code == 200
        assert "<header>Shared Layout</header>" in html

    index = app.render(
        "products/index.html",
        {"items": [{"id": 1, "title": "Keyboard"}]},
    ).body.decode()

    assert "Keyboard" in index


def test_create_context_requires_izanagi_project(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="main.py"):
        create_context(tmp_path, "product")
