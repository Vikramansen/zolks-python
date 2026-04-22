"""Build Event records from upstream Anthropic responses."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx

from .._version import __version__
from ..core.buffer import get_buffer
from ..core.config import get_config
from ..core.event import Event, SOURCE_PROXY
from ..core.pricing import CURRENT_PRICING_VERSION, compute_cost


async def build_and_enqueue_event(
    response: httpx.Response,
    request_body: dict[str, Any],
    attribution: dict[str, Any],
    latency_ms: int,
    is_stream: bool,
) -> None:
    success = 200 <= response.status_code < 300
    error_type = None if success else _classify_error(response)
    input_tokens = 0
    output_tokens = 0
    cache_creation = 0
    cache_read = 0
    model = request_body.get("model", "unknown")

    if success:
        try:
            data = response.json()
        except (json.JSONDecodeError, ValueError):
            data = {}
        usage = data.get("usage") or {}
        input_tokens = int(usage.get("input_tokens", 0) or 0)
        output_tokens = int(usage.get("output_tokens", 0) or 0)
        cache_creation = int(usage.get("cache_creation_input_tokens", 0) or 0)
        cache_read = int(usage.get("cache_read_input_tokens", 0) or 0)
        model = data.get("model", model)

    cost = compute_cost(
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_creation_tokens=cache_creation,
        cache_read_tokens=cache_read,
    )

    try:
        event = Event(
            id=str(uuid4()),
            timestamp=datetime.now(timezone.utc),
            provider="anthropic",
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=cache_creation,
            cache_read_tokens=cache_read,
            cost_usd=cost,
            pricing_version=CURRENT_PRICING_VERSION,
            latency_ms=latency_ms,
            agent=attribution.get("agent"),
            user_id=attribution.get("user_id"),
            feature=attribution.get("feature"),
            session_id=attribution.get("session_id"),
            tags={k: str(v) for k, v in attribution.get("tags", {}).items()},
            stream=is_stream,
            success=success,
            error_type=error_type,
            source=SOURCE_PROXY,
            sdk_version=__version__,
            env=get_config().env,
        )
        get_buffer().enqueue(event)
    except Exception:
        return


def _classify_error(response: httpx.Response) -> str:
    code = response.status_code
    if code == 429:
        return "rate_limit"
    if code == 401:
        return "auth_error"
    if code == 400:
        return "invalid_request"
    if code == 404:
        return "not_found"
    if 500 <= code < 600:
        return "upstream_error"
    return f"http_{code}"
