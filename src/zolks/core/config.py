"""Runtime config and public init/tag API."""

from contextlib import nullcontext
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import ContextManager, Optional

from .buffer import AsyncBuffer, get_buffer, set_buffer
from .writer import SQLiteWriter

@dataclass
class Config:
    """Runtime configuration for SDK behavior."""

    db_path: Path = Path(os.getenv("ZOLKS_DB_PATH", "~/.zolks/events.db")).expanduser()
    enabled: bool = True
    env: Optional[str] = os.getenv("ZOLKS_ENV")
    auto_patch: bool = True
    _tags_stack: list[dict[str, str]] = field(default_factory=list)

    def current_tags(self) -> dict[str, str]:
        """Return merged tags for current execution scope."""
        merged: dict[str, str] = {}
        for tags in self._tags_stack:
            merged.update(tags)
        return merged


_CONFIG = Config()


def get_config() -> Config:
    """Return singleton runtime config."""
    return _CONFIG


def init(
    db_path: Optional[Path] = None,
    env: Optional[str] = None,
    enabled: bool = True,
    auto_patch: bool = True,
) -> None:
    """Initialize runtime config values.

    Full behavior and buffer wiring are added in milestone 5.
    """
    _CONFIG.enabled = enabled
    _CONFIG.auto_patch = auto_patch
    _CONFIG.env = env
    if db_path is not None:
        _CONFIG.db_path = db_path

    writer = SQLiteWriter(_CONFIG.db_path)
    try:
        existing = get_buffer()
        existing.close()
    except RuntimeError:
        pass
    set_buffer(AsyncBuffer(writer=writer))

    if _CONFIG.auto_patch:
        from zolks.integrations.anthropic import patch_anthropic

        patch_anthropic()


def tag(**_: str) -> ContextManager[None]:
    """Temporary no-op tag context manager for weekend 1 scaffolding."""
    return nullcontext()
