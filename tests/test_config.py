"""Tests for config singleton and init wiring."""

from __future__ import annotations

from pathlib import Path

from zolks.core.buffer import get_buffer
from zolks.core.config import get_config, init


def test_init_applies_runtime_overrides(tmp_path: Path) -> None:
    db_path = tmp_path / "custom.db"
    init(db_path=db_path, env="test", enabled=True, auto_patch=False)

    cfg = get_config()
    assert cfg.db_path == db_path
    assert cfg.env == "test"
    assert cfg.enabled is True
    assert cfg.auto_patch is False

    buffer = get_buffer()
    # if init wiring failed, get_buffer would raise.
    assert buffer is not None
