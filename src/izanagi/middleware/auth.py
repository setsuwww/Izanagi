from collections.abc import Awaitable, Callable

from izanagi.auth import Auth
from izanagi.core.request import Request
from izanagi.core.response import Response

NextHandler = Callable[[Request], Awaitable[Response]]


class AuthMiddleware:
    """Resolve the authenticated user from the session cookie."""

    def __init__(self, auth: Auth) -> None:
        self.auth = auth

    async def __call__(
        self,
        request: Request,
        call_next: NextHandler,
    ) -> Response:
        token = request.cookies.get(self.auth.cookie_name)
        request.user = self.auth.get_user(token)

        return await call_next(request)


class RequireAuthMiddleware:
    """Restrict access to authenticated users."""

    def __init__(self, login_url: str = "/login") -> None:
        self.login_url = login_url

    async def __call__(
        self,
        request: Request,
        call_next: NextHandler,
    ) -> Response:
        if request.user is None:
            return Response.redirect(self.login_url)

        return await call_next(request)


class GuestMiddleware:
    """Restrict access to guests only."""

    def __init__(self, redirect_url: str = "/dashboard") -> None:
        self.redirect_url = redirect_url

    async def __call__(
        self,
        request: Request,
        call_next: NextHandler,
    ) -> Response:
        if request.user is not None:
            return Response.redirect(self.redirect_url)

        return await call_next(request)
