class ASGIEngine:
    def __init__(self, application) -> None:
        self.application = application

    async def __call__(self, scope, receive, send) -> None:
        scope_type = scope.get("type")

        if scope_type == "http":
            await self.application._handle_http(scope, receive, send)
            return

        if scope_type == "lifespan":
            await self._handle_lifespan(receive, send)

    @staticmethod
    async def _handle_lifespan(receive, send) -> None:
        while True:
            message = await receive()

            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})

            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
