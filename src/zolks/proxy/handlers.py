"""Per-endpoint proxy handlers."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
from starlette.requests import Request
from starlette.responses import Response

from .._version import __version__
from ..core.buffer import get_buffer
from ..core.config import get_config
from ..core.event import Event, SOURCE_PROXY
from ..core.pricing import CURRENT_PRICING_VERSION
from .attribution import extract_attribution
from .event_builder import build_and_enqueue_event

HOP_BY_HOP = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "content-encoding",
    }
)


def _filter_request_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in HOP_BY_HOP}


def _filter_response_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in HOP_BY_HOP}


async def handle_messages(request: Request, client: httpx.AsyncClient) -> Response:
    body_bytes = await request.body()
    headers = _filter_request_headers(dict(request.headers))
    body_json: dict[str, Any] = {}
    is_stream = False

    try:
        if body_bytes:
            body_json = json.loads(body_bytes)
            is_stream = bool(body_json.get("stream", False))
    except (json.JSONDecodeError, ValueError):
        body_json = {}

    attribution = extract_attribution(request, body_json)
    start = time.monotonic()

    if is_stream:
        return await _handle_streaming(client, body_bytes, headers, body_json, attribution, start)
    return await _handle_non_streaming(client, body_bytes, headers, body_json, attribution, start)


async def _handle_non_streaming(
    client: httpx.AsyncClient,
    body_bytes: bytes,
    headers: dict[str, str],
    body_json: dict[str, Any],
    attribution: dict[str, Any],
    start: float,
) -> Response:
    try:
        upstream_response = await client.post("/v1/messages", content=body_bytes, headers=headers)
    except httpx.RequestError as exc:
        latency_ms = int((time.monotonic() - start) * 1000)
        asyncio.create_task(
            _emit_failure_event(body_json, attribution, latency_ms, type(exc).__name__)
        )
        return Response(
            content=json.dumps({"error": {"type": "proxy_error", "message": str(exc)}}).encode(),
            status_code=502,
            media_type="application/json",
        )

    latency_ms = int((time.monotonic() - start) * 1000)
    asyncio.create_task(
        build_and_enqueue_event(
            response=upstream_response,
            request_body=body_json,
            attribution=attribution,
            latency_ms=latency_ms,
            is_stream=False,
        )
    )

    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=_filter_response_headers(dict(upstream_response.headers)),
    )


async def _handle_streaming(
    client: httpx.AsyncClient,
    body_bytes: bytes,
    headers: dict[str, str],
    body_json: dict[str, Any],
    attribution: dict[str, Any],
    start: float,
) -> Response:
    """Passthrough stream responses and emit placeholder metadata."""
    try:
        upstream_response = await client.post("/v1/messages", content=body_bytes, headers=headers)
    except httpx.RequestError as exc:
        latency_ms = int((time.monotonic() - start) * 1000)
        asyncio.create_task(_emit_failure_event(body_json, attribution, latency_ms, type(exc).__name__))
        return Response(
            content=json.dumps({"error": {"type": "proxy_error", "message": str(exc)}}).encode(),
            status_code=502,
            media_type="application/json",
        )

    latency_ms = int((time.monotonic() - start) * 1000)
    asyncio.create_task(_emit_streaming_placeholder_event(body_json, attribution, latency_ms))
    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=_filter_response_headers(dict(upstream_response.headers)),
        media_type="text/event-stream",
    )


async def handle_catchall(request: Request, client: httpx.AsyncClient) -> Response:
    """Forward non-messages endpoints without event emission."""
    body_bytes = await request.body()
    headers = _filter_request_headers(dict(request.headers))
    path = request.url.path
    query = str(request.url.query) if request.url.query else None
    target = path + ("?" + query if query else "")

    try:
        upstream_response = await client.request(
            request.method,
            target,
            content=body_bytes,
            headers=headers,
        )
    except httpx.RequestError as exc:
        return Response(
            content=json.dumps({"error": {"type": "proxy_error", "message": str(exc)}}).encode(),
            status_code=502,
            media_type="application/json",
        )

    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=_filter_response_headers(dict(upstream_response.headers)),
    )


async def _emit_streaming_placeholder_event(
    body_json: dict[str, Any],
    attribution: dict[str, Any],
    latency_ms: int,
) -> None:
    try:
        event = Event(
            id=str(uuid4()),
            timestamp=datetime.now(timezone.utc),
            provider="anthropic",
            model=body_json.get("model", "unknown"),
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            pricing_version=CURRENT_PRICING_VERSION,
            latency_ms=latency_ms,
            agent=attribution.get("agent"),
            user_id=attribution.get("user_id"),
            feature=attribution.get("feature"),
            session_id=attribution.get("session_id"),
            tags={k: str(v) for k, v in attribution.get("tags", {}).items()},
            stream=True,
            success=True,
            source=SOURCE_PROXY,
            sdk_version=__version__,
            env=get_config().env,
        )
        get_buffer().enqueue(event)
    except Exception:
        return


async def _emit_failure_event(
    body_json: dict[str, Any],
    attribution: dict[str, Any],
    latency_ms: int,
    error_type: str,
) -> None:
    try:
        event = Event(
            id=str(uuid4()),
            timestamp=datetime.now(timezone.utc),
            provider="anthropic",
            model=body_json.get("model", "unknown"),
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            pricing_version=CURRENT_PRICING_VERSION,
            latency_ms=latency_ms,
            agent=attribution.get("agent"),
            user_id=attribution.get("user_id"),
            feature=attribution.get("feature"),
            session_id=attribution.get("session_id"),
            tags={k: str(v) for k, v in attribution.get("tags", {}).items()},
            stream=False,
            success=False,
            error_type=error_type,
            source=SOURCE_PROXY,
            sdk_version=__version__,
            env=get_config().env,
        )
        get_buffer().enqueue(event)
    except Exception:
        return
