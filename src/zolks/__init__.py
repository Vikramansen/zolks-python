"""Public package API for zolks."""

from ._version import __version__
from .core.config import init, tag
from .integrations.anthropic import patch_anthropic


def _auto_patch() -> None:
    """Patch integrations automatically when enabled."""
    from .core.config import get_config

    if get_config().auto_patch:
        patch_anthropic()


_auto_patch()

__all__ = ["init", "tag", "__version__"]
