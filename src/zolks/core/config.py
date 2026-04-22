"""Runtime config and public init/tag API."""

from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import ContextManager, Optional


@dataclass
class Config:
    """Runtime configuration for SDK behavior."""

    db_path: Path = Path("~/.zolks/events.db").expanduser()
    enabled: bool = True
    env: Optional[str] = None
    auto_patch: bool = True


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


def tag(**_: str) -> ContextManager[None]:
    """Temporary no-op tag context manager for weekend 1 scaffolding."""
    return nullcontext()
