from pathlib import Path

import pytest

from izanagi import Application


def write_template(root: Path, name: str, content: str) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def test_layout_inheritance_and_component_slot(tmp_path: Path):
    views = tmp_path / "app" / "view"

    write_template(
        views,
        "layouts/app.html",
        """
        <!DOCTYPE html>
        <html>
        <head>
            <title>{% block title %}Default{% endblock %}</title>
        </head>
        <body>
            <header>Application Header</header>
            <main>{% block content %}{% endblock %}</main>
        </body>
        </html>
        """,
    )

    write_template(
        views,
        "components/card.html",
        """
        {% macro card(title) %}
            <section class="card">
                <h2>{{ title }}</h2>
                <div class="card-content">{{ caller() }}</div>
            </section>
        {% endmacro %}
        """,
    )

    write_template(
        views,
        "users/profile.html",
        """
        {% extends "layouts/app.html" %}
        {% from "components/card.html" import card %}

        {% block title %}{{ page_title }}{% endblock %}

        {% block content %}
            {% call card("User Profile") %}
                <p>{{ user.name }}</p>
            {% endcall %}
        {% endblock %}
        """,
    )

    app = Application(project_root=tmp_path)

    response = app.render(
        "users/profile.html",
        {
            "page_title": "Profile - Izanagi",
            "user": {"name": "<script>alert('xss')</script>"},
        },
    )

    html = response.body.decode()

    assert response.status_code == 200
    assert "<title>Profile - Izanagi</title>" in html
    assert "Application Header" in html
    assert '<section class="card">' in html
    assert "<h2>User Profile</h2>" in html
    assert "&lt;script&gt;" in html
    assert "<script>alert('xss')</script>" not in html


def test_render_accepts_keyword_data(tmp_path: Path):
    views = tmp_path / "app" / "view"
    write_template(views, "hello.html", "<h1>{{ title }}</h1>")

    app = Application(project_root=tmp_path)

    response = app.render("hello.html", title="Hello Izanagi")

    assert response.body == b"<h1>Hello Izanagi</h1>"


def test_keyword_data_overrides_context(tmp_path: Path):
    views = tmp_path / "app" / "view"
    write_template(views, "hello.html", "<h1>{{ title }}</h1>")

    app = Application(project_root=tmp_path)

    response = app.render(
        "hello.html",
        {"title": "Old title"},
        title="New title",
    )

    assert response.body == b"<h1>New title</h1>"


def test_render_supports_template_globals(tmp_path: Path):
    views = tmp_path / "app" / "view"
    write_template(views, "hello.html", "<h1>{{ app_name }}</h1>")

    app = Application(project_root=tmp_path)
    app.template_global("app_name", "Izanagi")

    response = app.render("hello.html")

    assert response.body == b"<h1>Izanagi</h1>"


def test_render_supports_custom_template_filters(tmp_path: Path):
    views = tmp_path / "app" / "view"
    write_template(views, "hello.html", "{{ name | uppercase }}")

    app = Application(project_root=tmp_path)
    app.template_filter("uppercase", str.upper)

    response = app.render("hello.html", name="izanagi")

    assert response.body == b"IZANAGI"


def test_template_filter_requires_callable(tmp_path: Path):
    app = Application(project_root=tmp_path)

    with pytest.raises(TypeError, match="must be callable"):
        app.template_filter("invalid", "not a function")


def test_render_rejects_invalid_context(tmp_path: Path):
    views = tmp_path / "app" / "view"
    write_template(views, "hello.html", "Hello")

    app = Application(project_root=tmp_path)

    with pytest.raises(TypeError, match="must be a mapping"):
        app.render("hello.html", ["invalid"])
