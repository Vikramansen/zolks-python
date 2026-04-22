"""Anthropic integration monkey patch."""

from __future__ import annotations

from datetime import datetime, timezone
from importlib import import_module
import time
from typing import Any, Optional
from uuid import uuid4

from zolks._version import __version__
from zolks.core.buffer import get_buffer
from zolks.core.config import get_config
from zolks.core.context import ATTRIBUTION_FIELDS, current_tags
from zolks.core.event import Event, SOURCE_SDK
from zolks.core.pricing import CURRENT_PRICING_VERSION, compute_cost

_patched = False


def patch_anthropic() -> None:
    """Patch Anthropic message create calls.

    This function is safe to call repeatedly.
    """
    global _patched
    if _patched:
        return

    try:
        anthropic = import_module("anthropic")
    except ImportError:
        return

    _patch_messages(anthropic.Anthropic, is_async=False)
    async_class = getattr(anthropic, "AsyncAnthropic", None)
    if async_class is not None:
        _patch_messages(async_class, is_async=True)

    _patched = True


def _patch_messages(_client_class: type[object], is_async: bool = False) -> None:
    messages_module = import_module("anthropic.resources.messages")
    target_class = getattr(messages_module, "AsyncMessages" if is_async else "Messages")

    if getattr(target_class, "_zolks_patched", False):
        return

    original_create = target_class.create

    if is_async:

        async def wrapped_create(self: Any, *args: Any, **kwargs: Any) -> Any:
            start = time.monotonic()
            success = True
            error_type: Optional[str] = None
            response = None
            try:
                response = await original_create(self, *args, **kwargs)
                return response
            except Exception as exc:  # pragma: no cover - exercised in tests
                success = False
                error_type = type(exc).__name__
                raise
            finally:
                latency_ms = int((time.monotonic() - start) * 1000)
                _emit_event(kwargs, response, latency_ms, success, error_type)

    else:

        def wrapped_create(self: Any, *args: Any, **kwargs: Any) -> Any:
            start = time.monotonic()
            success = True
            error_type: Optional[str] = None
            response = None
            try:
                response = original_create(self, *args, **kwargs)
                return response
            except Exception as exc:
                success = False
                error_type = type(exc).__name__
                raise
            finally:
                latency_ms = int((time.monotonic() - start) * 1000)
                _emit_event(kwargs, response, latency_ms, success, error_type)

    target_class.create = wrapped_create
    target_class._zolks_patched = True


def _emit_event(
    kwargs: dict[str, Any],
    response: Any,
    latency_ms: int,
    success: bool,
    error_type: Optional[str],
) -> None:
    config = get_config()
    if not config.enabled:
        return

    model = kwargs.get("model", "unknown")
    stream = kwargs.get("stream", False)
    if stream:
        # Streaming support intentionally deferred.
        return

    input_tokens = 0
    output_tokens = 0
    cache_creation = 0
    cache_read = 0
    if response is not None and hasattr(response, "usage"):
        usage = response.usage
        input_tokens = getattr(usage, "input_tokens", 0) or 0
        output_tokens = getattr(usage, "output_tokens", 0) or 0
        cache_creation = getattr(usage, "cache_creation_input_tokens", 0) or 0
        cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0

    cost = compute_cost(
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_creation_tokens=cache_creation,
        cache_read_tokens=cache_read,
    )

    ctx = current_tags()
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
        agent=ctx.get("agent"),
        user_id=ctx.get("user_id"),
        feature=ctx.get("feature"),
        session_id=ctx.get("session_id"),
        tags={
            k: str(v)
            for k, v in ctx.items()
            if k not in ATTRIBUTION_FIELDS
        },
        stream=bool(stream),
        success=success,
        error_type=error_type,
        source=SOURCE_SDK,
        sdk_version=__version__,
        env=config.env,
    )
    get_buffer().enqueue(event)
