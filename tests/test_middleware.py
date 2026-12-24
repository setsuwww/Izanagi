import pytest

from izanagi import Application, Response
from izanagi.middleware import (
    CORSMiddleware,
    RequestLoggerMiddleware,
    SecurityHeadersMiddleware,
)


async def make_request(
    app,
    path="/",
    method="GET",
    headers=None,
):
    messages = []

    async def receive():
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": [
            (key.lower().encode(), value.encode()) for key, value in (headers or {}).items()
        ],
    }

    await app(scope, receive, send)
    return messages


@pytest.mark.asyncio
async def test_cors_allows_configured_origin():
    app = Application()

    app.middleware(
        CORSMiddleware(
            allowed_origins=["http://localhost:3000"],
        )
    )

    @app.get("/")
    async def home(request):
        return "Hello"

    messages = await make_request(
        app,
        headers={"origin": "http://localhost:3000"},
    )

    assert messages[0]["status"] == 200
    assert (
        b"access-control-allow-origin",
        b"http://localhost:3000",
    ) in messages[0]["headers"]


@pytest.mark.asyncio
async def test_cors_rejects_disallowed_preflight_origin():
    app = Application()

    app.middleware(
        CORSMiddleware(
            allowed_origins=["http://localhost:3000"],
        )
    )

    messages = await make_request(
        app,
        method="OPTIONS",
        headers={
            "origin": "http://evil.example",
            "access-control-request-method": "POST",
        },
    )

    assert messages[0]["status"] == 403


@pytest.mark.asyncio
async def test_cors_handles_preflight_request():
    app = Application()

    app.middleware(
        CORSMiddleware(
            allowed_origins=["http://localhost:3000"],
            allow_methods=["GET", "POST"],
            allow_headers=["content-type"],
            max_age=300,
        )
    )

    messages = await make_request(
        app,
        method="OPTIONS",
        headers={
            "origin": "http://localhost:3000",
            "access-control-request-method": "POST",
            "access-control-request-headers": "content-type",
        },
    )

    assert messages[0]["status"] == 204
    assert (
        b"access-control-allow-methods",
        b"GET, POST",
    ) in messages[0]["headers"]
    assert (
        b"access-control-max-age",
        b"300",
    ) in messages[0]["headers"]


def test_cors_rejects_wildcard_with_credentials():
    with pytest.raises(ValueError, match="Wildcard origins"):
        CORSMiddleware(
            allowed_origins=["*"],
            allow_credentials=True,
        )


@pytest.mark.asyncio
async def test_security_headers_are_added():
    app = Application()
    app.middleware(SecurityHeadersMiddleware())

    @app.get("/")
    async def home(request):
        return "Hello"

    messages = await make_request(app)

    assert messages[0]["status"] == 200
    assert (
        b"x-content-type-options",
        b"nosniff",
    ) in messages[0]["headers"]
    assert (
        b"x-frame-options",
        b"DENY",
    ) in messages[0]["headers"]


@pytest.mark.asyncio
async def test_security_headers_preserve_existing_headers():
    app = Application()
    app.middleware(SecurityHeadersMiddleware())

    @app.get("/")
    async def home(request):
        return Response(
            body="Hello",
            headers={"x-frame-options": "SAMEORIGIN"},
        )

    messages = await make_request(app)

    assert (
        b"x-frame-options",
        b"SAMEORIGIN",
    ) in messages[0]["headers"]


@pytest.mark.asyncio
async def test_request_logger_logs_response(caplog):
    app = Application()
    app.middleware(RequestLoggerMiddleware())

    @app.get("/hello")
    async def hello(request):
        return "Hello"

    with caplog.at_level("INFO", logger="izanagi.access"):
        messages = await make_request(app, "/hello")

    assert messages[0]["status"] == 200
    assert "GET /hello 200" in caplog.text
