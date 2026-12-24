import json

import pytest

from izanagi import Application, Auth, Database, Response
from izanagi.middleware import (
    AuthMiddleware,
    GuestMiddleware,
    RequireAuthMiddleware,
)


@pytest.fixture
def database():
    db = Database()

    db.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    db.execute(
        """
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )

    yield db
    db.close()


@pytest.fixture
def auth(database):
    return Auth(database)


async def make_request(
    app,
    path="/",
    method="GET",
    headers=None,
):
    messages = [
        {
            "type": "http.request",
            "body": b"",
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


def get_header(messages, name):
    return next(
        value.decode("latin-1")
        for key, value in messages[0]["headers"]
        if key.decode("latin-1").lower() == name.lower()
    )


@pytest.mark.asyncio
async def test_auth_middleware_resolves_authenticated_user(auth):
    registered = auth.register(
        "Administrator",
        "admin@example.com",
        "secret123",
    )

    _, token = auth.login(
        "admin@example.com",
        "secret123",
    )

    app = Application()
    app.middleware(AuthMiddleware(auth))

    @app.get("/profile")
    async def profile(request):
        return Response.json(request.user)

    messages = await make_request(
        app,
        "/profile",
        headers=[
            (
                b"cookie",
                f"{auth.cookie_name}={token}".encode(),
            ),
        ],
    )

    user = json.loads(messages[-1]["body"])

    assert messages[0]["status"] == 200
    assert user["id"] == registered["id"]
    assert user["email"] == "admin@example.com"
    assert "password_hash" not in user


@pytest.mark.asyncio
async def test_protected_route_redirects_guest(auth):
    app = Application()

    app.middleware(AuthMiddleware(auth))
    app.middleware_group(
        "authenticated",
        [RequireAuthMiddleware()],
    )

    @app.get("/dashboard", middleware=["authenticated"])
    async def dashboard(request):
        return "Dashboard"

    messages = await make_request(app, "/dashboard")

    assert messages[0]["status"] == 303
    assert get_header(messages, "location") == "/login"


@pytest.mark.asyncio
async def test_authenticated_user_can_access_protected_route(auth):
    auth.register("Admin", "admin@example.com", "secret123")
    _, token = auth.login("admin@example.com", "secret123")

    app = Application()

    app.middleware(AuthMiddleware(auth))
    app.middleware_group(
        "authenticated",
        [RequireAuthMiddleware()],
    )

    @app.get("/dashboard", middleware=["authenticated"])
    async def dashboard(request):
        return Response.json({"user": request.user["email"]})

    messages = await make_request(
        app,
        "/dashboard",
        headers=[
            (
                b"cookie",
                f"{auth.cookie_name}={token}".encode(),
            ),
        ],
    )

    assert messages[0]["status"] == 200
    assert json.loads(messages[-1]["body"]) == {
        "user": "admin@example.com",
    }


@pytest.mark.asyncio
async def test_guest_middleware_redirects_authenticated_user(auth):
    auth.register("Admin", "admin@example.com", "secret123")
    _, token = auth.login("admin@example.com", "secret123")

    app = Application()

    app.middleware(AuthMiddleware(auth))
    app.middleware_group(
        "guest",
        [GuestMiddleware()],
    )

    @app.get("/login", middleware=["guest"])
    async def login_page(request):
        return "Login Page"

    messages = await make_request(
        app,
        "/login",
        headers=[
            (
                b"cookie",
                f"{auth.cookie_name}={token}".encode(),
            ),
        ],
    )

    assert messages[0]["status"] == 303
    assert get_header(messages, "location") == "/dashboard"


@pytest.mark.asyncio
async def test_guest_can_access_login_page(auth):
    app = Application()

    app.middleware(AuthMiddleware(auth))
    app.middleware_group(
        "guest",
        [GuestMiddleware()],
    )

    @app.get("/login", middleware=["guest"])
    async def login_page(request):
        return "Login Page"

    messages = await make_request(app, "/login")

    assert messages[0]["status"] == 200
    assert messages[-1]["body"] == b"Login Page"


@pytest.mark.asyncio
async def test_logout_revokes_session_and_clears_cookie(auth):
    auth.register("Admin", "admin@example.com", "secret123")
    _, token = auth.login("admin@example.com", "secret123")

    app = Application()
    app.middleware(AuthMiddleware(auth))

    @app.post("/logout")
    async def logout(request):
        auth.logout(request.cookies.get(auth.cookie_name))

        response = Response.redirect("/login")
        response.headers["set-cookie"] = auth.clear_cookie()

        return response

    messages = await make_request(
        app,
        "/logout",
        method="POST",
        headers=[
            (
                b"cookie",
                f"{auth.cookie_name}={token}".encode(),
            ),
        ],
    )

    assert messages[0]["status"] == 303
    assert "Max-Age=0" in get_header(messages, "set-cookie")
    assert auth.get_user(token) is None
