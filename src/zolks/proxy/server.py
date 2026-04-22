"""Starlette ASGI app that proxies Anthropic API calls and captures events."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Optional

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from .handlers import handle_catchall, handle_messages

DEFAULT_UPSTREAM = "https://api.anthropic.com"


def create_app(upstream_url: Optional[str] = None) -> Starlette:
    """Create proxy app with injectable upstream URL for tests."""
    upstream = upstream_url or os.environ.get("ZOLKS_UPSTREAM_URL", DEFAULT_UPSTREAM)
    client = httpx.AsyncClient(
        base_url=upstream,
        timeout=httpx.Timeout(600.0, connect=10.0),
        follow_redirects=False,
    )

    async def messages_route(request: Request) -> Response:
        return await handle_messages(request, client)

    async def catchall_route(request: Request) -> Response:
        return await handle_catchall(request, client)

    @asynccontextmanager
    async def lifespan(_app: Starlette):  # type: ignore[type-arg]
        try:
            yield
        finally:
            await client.aclose()

    return Starlette(
        routes=[
            Route("/v1/messages", messages_route, methods=["POST"]),
            Route(
                "/{path:path}",
                catchall_route,
                methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
            ),
        ],
        lifespan=lifespan,
    )
