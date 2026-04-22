"""Context-local attribution stack and helpers."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import Any, Callable, Generator, Optional, TypeVar

ATTRIBUTION_FIELDS: frozenset[str] = frozenset({"agent", "user_id", "feature", "session_id"})

_tag_stack: ContextVar[tuple[dict[str, Any], ...]] = ContextVar("zolks_tags", default=())

F = TypeVar("F", bound=Callable[..., Any])


def current_tags() -> dict[str, Any]:
    """Return merged context tags where inner frames override outer values."""
    stack = _tag_stack.get()
    merged: dict[str, Any] = {}
    for frame in stack:
        merged.update(frame)
    return merged


@contextmanager
def tag(**kwargs: Any) -> Generator[None, None, None]:
    """Push a tag frame for the duration of the context block."""
    if not kwargs:
        yield
        return

    current = _tag_stack.get()
    token = _tag_stack.set(current + (kwargs,))
    try:
        yield
    finally:
        _tag_stack.reset(token)


def track(
    agent: Optional[str] = None,
    user_id: Optional[str] = None,
    feature: Optional[str] = None,
    session_id: Optional[str] = None,
    **extra: Any,
) -> Callable[[F], F]:
    """Decorator helper that wraps sync and async functions in a tag context."""
    fields: dict[str, Any] = {}
    if agent is not None:
        fields["agent"] = agent
    if user_id is not None:
        fields["user_id"] = user_id
    if feature is not None:
        fields["feature"] = feature
    if session_id is not None:
        fields["session_id"] = session_id
    fields.update(extra)

    def decorator(func: F) -> F:
        if asyncio.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                with tag(**fields):
                    return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            with tag(**fields):
                return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator
