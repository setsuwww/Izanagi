import json
from pathlib import Path

import pytest
from jinja2.exceptions import TemplateNotFound

from izanagi import Application, Response


async def make_request(
    app,
    path="/",
    method="GET",
    body=b"",
    headers=None,
):
    messages = [
        {
            "type": "http.request",
            "body": body,
            "more_body": False,
        }
    ]
    sent = []

    async def receive():
        return messages.pop(0)

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": headers or [],
    }

    await app(scope, receive, send)
    return sent


def response_body(messages):
    return messages[-1]["body"]


@pytest.mark.asyncio
async def test_custom_route():
    app = Application()

    @app.get("/hello")
    async def hello(request):
        return Response.text("Hello Izanagi")

    messages = await make_request(app, "/hello")

    assert messages[0]["status"] == 200
    assert response_body(messages) == b"Hello Izanagi"


@pytest.mark.asyncio
async def test_dynamic_route_parameters():
    app = Application()

    @app.get("/users/{user_id}")
    async def user(request):
        return Response.json({"id": request.path_params["user_id"]})

    messages = await make_request(app, "/users/42")

    assert json.loads(response_body(messages)) == {"id": "42"}


@pytest.mark.asyncio
async def test_view_routing(tmp_path: Path):
    views = tmp_path / "app" / "view"
    views.mkdir(parents=True)

    (views / "index.html").write_text(
        "<h1>Home</h1>",
        encoding="utf-8",
    )
    (views / "user.html").write_text(
        "<h1>User</h1>",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)

    home = await make_request(app, "/")
    user = await make_request(app, "/user")

    assert response_body(home) == b"<h1>Home</h1>"
    assert response_body(user) == b"<h1>User</h1>"


@pytest.mark.asyncio
async def test_nested_view_routing(tmp_path: Path):
    views = tmp_path / "app" / "view" / "users"
    views.mkdir(parents=True)

    (views / "profile.html").write_text(
        "<h1>Profile</h1>",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)
    messages = await make_request(app, "/users/profile")

    assert response_body(messages) == b"<h1>Profile</h1>"


@pytest.mark.asyncio
async def test_custom_route_has_priority_over_view(tmp_path: Path):
    views = tmp_path / "app" / "view"
    views.mkdir(parents=True)

    (views / "index.html").write_text(
        "<h1>View</h1>",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)

    @app.get("/")
    async def home(request):
        return Response.text("Custom route")

    messages = await make_request(app, "/")

    assert response_body(messages) == b"Custom route"


@pytest.mark.asyncio
async def test_not_found():
    app = Application()
    messages = await make_request(app, "/missing")

    assert messages[0]["status"] == 404


@pytest.mark.asyncio
async def test_request_body():
    app = Application()

    @app.post("/users")
    async def create_user(request):
        data = await request.json()
        return Response.json(data)

    messages = await make_request(
        app,
        path="/users",
        method="POST",
        body=b'{"name":"Izanagi"}',
    )

    assert json.loads(response_body(messages)) == {"name": "Izanagi"}


@pytest.mark.asyncio
async def test_view_path_traversal_is_blocked(tmp_path: Path):
    app = Application(project_root=tmp_path)
    messages = await make_request(app, "/../../outside")

    assert messages[0]["status"] == 404


@pytest.mark.asyncio
async def test_middleware_execution_order():
    app = Application()
    execution_order = []

    @app.middleware
    async def first(request, next):
        execution_order.append("first:before")
        response = await next(request)
        execution_order.append("first:after")
        return response

    @app.middleware
    async def second(request, next):
        execution_order.append("second:before")
        response = await next(request)
        execution_order.append("second:after")
        return response

    @app.get("/")
    async def home(request):
        execution_order.append("handler")
        return "Hello"

    await make_request(app)

    assert execution_order == [
        "first:before",
        "second:before",
        "handler",
        "second:after",
        "first:after",
    ]


@pytest.mark.asyncio
async def test_middleware_can_modify_response():
    app = Application()

    @app.middleware
    async def powered_by(request, next):
        response = await next(request)
        response.headers["x-powered-by"] = "Izanagi"
        return response

    @app.get("/")
    async def home(request):
        return "Hello"

    messages = await make_request(app)

    assert (b"x-powered-by", b"Izanagi") in messages[0]["headers"]


@pytest.mark.asyncio
async def test_middleware_can_stop_request():
    app = Application()

    @app.middleware
    async def authentication(request, next):
        if request.headers.get("authorization") != "Bearer secret":
            return Response.text("Unauthorized", status_code=401)

        return await next(request)

    @app.get("/dashboard")
    async def dashboard(request):
        return "Dashboard"

    messages = await make_request(app, "/dashboard")

    assert messages[0]["status"] == 401
    assert response_body(messages) == b"Unauthorized"


@pytest.mark.asyncio
async def test_sync_middleware():
    app = Application()

    @app.middleware
    def simple_logger(request, next):
        return next(request)

    @app.get("/")
    async def home(request):
        return "Hello"

    messages = await make_request(app)

    assert messages[0]["status"] == 200
    assert response_body(messages) == b"Hello"


@pytest.mark.asyncio
async def test_middleware_runs_on_not_found():
    app = Application()
    executed = []

    @app.middleware
    async def logger(request, next):
        executed.append(request.path)
        return await next(request)

    messages = await make_request(app, "/missing")

    assert messages[0]["status"] == 404
    assert executed == ["/missing"]


@pytest.mark.asyncio
async def test_middleware_can_handle_downstream_exception():
    app = Application()

    @app.middleware
    async def error_handler(request, next):
        try:
            return await next(request)
        except ValueError:
            return Response.text("Handled error", status_code=400)

    @app.get("/error")
    async def error(request):
        raise ValueError("Something went wrong")

    messages = await make_request(app, "/error")

    assert messages[0]["status"] == 400
    assert response_body(messages) == b"Handled error"


@pytest.mark.asyncio
async def test_middleware_error_returns_500_when_debug_disabled():
    app = Application(debug=False)

    @app.middleware
    async def broken(request, next):
        raise RuntimeError("Middleware failure")

    messages = await make_request(app)

    assert messages[0]["status"] == 500
    assert response_body(messages) == b"Internal Server Error"


@pytest.mark.asyncio
async def test_middleware_group_on_route():
    app = Application()
    execution_order = []

    @app.middleware
    async def global_logger(request, next):
        execution_order.append("global")
        return await next(request)

    async def authentication(request, next):
        execution_order.append("auth")
        return await next(request)

    app.middleware_group("auth", [authentication])

    @app.get("/dashboard", middleware=["auth"])
    async def dashboard(request):
        execution_order.append("controller")
        return "Dashboard"

    messages = await make_request(app, "/dashboard")

    assert messages[0]["status"] == 200
    assert execution_order == ["global", "auth", "controller"]


@pytest.mark.asyncio
async def test_route_without_group_uses_only_global_middleware():
    app = Application()
    execution_order = []

    @app.middleware
    async def global_logger(request, next):
        execution_order.append("global")
        return await next(request)

    async def authentication(request, next):
        execution_order.append("auth")
        return await next(request)

    app.middleware_group("auth", [authentication])

    @app.get("/public")
    async def public(request):
        execution_order.append("controller")
        return "Public"

    await make_request(app, "/public")

    assert execution_order == ["global", "controller"]


@pytest.mark.asyncio
async def test_route_can_use_multiple_middleware_groups():
    app = Application()
    execution_order = []

    async def authentication(request, next):
        execution_order.append("auth")
        return await next(request)

    async def rate_limit(request, next):
        execution_order.append("rate_limit")
        return await next(request)

    app.middleware_group("auth", [authentication])
    app.middleware_group("api", [rate_limit])

    @app.get("/api", middleware=["auth", "api"])
    async def endpoint(request):
        execution_order.append("controller")
        return "OK"

    await make_request(app, "/api")

    assert execution_order == [
        "auth",
        "rate_limit",
        "controller",
    ]


@pytest.mark.asyncio
async def test_request_form():
    app = Application()

    @app.post("/submit")
    async def submit(request):
        data = await request.form()
        return Response.json(data)

    messages = await make_request(
        app,
        path="/submit",
        method="POST",
        body=b"name=Izanagi&description=Python+Framework",
        headers=[
            (
                b"content-type",
                b"application/x-www-form-urlencoded",
            ),
        ],
    )

    assert json.loads(response_body(messages)) == {
        "name": "Izanagi",
        "description": "Python Framework",
    }


@pytest.mark.asyncio
async def test_response_redirect():
    app = Application()

    @app.post("/submit")
    async def submit(request):
        return Response.redirect("/success")

    messages = await make_request(
        app,
        path="/submit",
        method="POST",
    )

    assert messages[0]["status"] == 303
    assert (b"location", b"/success") in messages[0]["headers"]


@pytest.mark.asyncio
async def test_automatic_view_supports_jinja_layout(tmp_path: Path):
    views = tmp_path / "app" / "view"
    (views / "layouts").mkdir(parents=True)
    (views / "components").mkdir(parents=True)

    (views / "layouts" / "app.html").write_text(
        """
        <!DOCTYPE html>
        <html>
        <head>
            <title>{% block title %}Default{% endblock %}</title>
        </head>
        <body>
            {% include "components/navigation.html" %}
            <main>{% block content %}{% endblock %}</main>
        </body>
        </html>
        """,
        encoding="utf-8",
    )

    (views / "components" / "navigation.html").write_text(
        "<nav>Izanagi Navigation</nav>",
        encoding="utf-8",
    )

    (views / "index.html").write_text(
        """
        {% extends "layouts/app.html" %}
        {% block title %}Home | Izanagi{% endblock %}
        {% block content %}<h1>Welcome</h1>{% endblock %}
        """,
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)
    messages = await make_request(app, "/")

    html = response_body(messages).decode()

    assert messages[0]["status"] == 200
    assert "<title>Home | Izanagi</title>" in html
    assert "<nav>Izanagi Navigation</nav>" in html
    assert "<h1>Welcome</h1>" in html


@pytest.mark.asyncio
async def test_automatic_view_keeps_non_html_files_static(tmp_path: Path):
    views = tmp_path / "app" / "view"
    views.mkdir(parents=True)

    (views / "robots.txt").write_text(
        "User-agent: *\nAllow: /",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)
    messages = await make_request(app, "/robots.txt")

    assert messages[0]["status"] == 200
    assert response_body(messages) == b"User-agent: *\nAllow: /"
    assert (b"content-type", b"text/plain") in messages[0]["headers"]


@pytest.mark.asyncio
async def test_vite_build_assets_are_served(tmp_path: Path):
    build = tmp_path / "public" / "build" / "assets"
    build.mkdir(parents=True)

    asset = build / "app-123.js"
    asset.write_text(
        'console.log("Izanagi");',
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)

    messages = await make_request(
        app,
        "/build/assets/app-123.js",
    )

    assert messages[0]["status"] == 200
    assert response_body(messages) == b'console.log("Izanagi");'

    headers = dict(messages[0]["headers"])

    assert headers[b"cache-control"] == b"public, max-age=31536000, immutable"


@pytest.mark.asyncio
async def test_vite_build_asset_path_traversal_is_blocked(tmp_path: Path):
    outside = tmp_path / "secret.js"
    outside.write_text("secret", encoding="utf-8")

    app = Application(project_root=tmp_path)

    messages = await make_request(
        app,
        "/build/../../secret.js",
    )

    assert messages[0]["status"] == 404


def test_layout_and_component_directories_are_not_automatic_views(
    tmp_path: Path,
):
    views = tmp_path / "app" / "view"

    (views / "layouts").mkdir(parents=True)
    (views / "components").mkdir(parents=True)

    (views / "layouts" / "app.html").write_text(
        "<h1>Private Layout</h1>",
        encoding="utf-8",
    )

    (views / "components" / "card.html").write_text(
        "<h1>Private Component</h1>",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)

    assert app._resolve_view("/layouts/app") is None
    assert app._resolve_view("/components/card") is None

    assert "Private Layout" in app.render("layouts/app.html").body.decode()
    assert "Private Component" in app.render("components/card.html").body.decode()


def test_vite_helper_is_available_in_templates(tmp_path: Path):
    views = tmp_path / "app" / "view"
    views.mkdir(parents=True)

    (views / "hello.html").write_text(
        "{{ vite() }}",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)
    response = app.render("hello.html")

    assert response.body == b""


def test_response_redirect_rejects_external_url():
    with pytest.raises(ValueError, match="local absolute path"):
        Response.redirect("https://example.com")


def test_template_renderer(tmp_path: Path):
    views = tmp_path / "app" / "view"
    views.mkdir(parents=True)

    (views / "hello.html").write_text(
        "<h1>{{ title }}</h1><p>{{ content }}</p>",
        encoding="utf-8",
    )

    app = Application(project_root=tmp_path)

    response = app.render(
        "hello.html",
        {
            "title": "Izanagi",
            "content": "<script>alert('xss')</script>",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert b"<h1>Izanagi</h1>" in response.body
    assert b"&lt;script&gt;" in response.body


def test_template_renderer_rejects_missing_template(tmp_path: Path):
    app = Application(project_root=tmp_path)

    with pytest.raises(TemplateNotFound):
        app.render("missing.html")


def test_duplicate_middleware_group_is_rejected():
    app = Application()

    app.middleware_group("auth", [])

    with pytest.raises(ValueError, match="already exists"):
        app.middleware_group("auth", [])
