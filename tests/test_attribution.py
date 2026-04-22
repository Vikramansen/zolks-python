"""Tests for user-agent attribution helpers."""

from __future__ import annotations

import pytest

from zolks.proxy.attribution import _agent_from_user_agent


@pytest.mark.parametrize(
    ("ua", "expected"),
    [
        ("claude-code/1.2.3", "claude-code"),
        ("Claude-Code (darwin; arm64)", "claude-code"),
        ("aider/0.50.0 python/3.11", "aider"),
        ("Cursor/0.42.1 Electron/28.0", "cursor"),
        ("windsurf/1.0.0", "windsurf"),
        ("cline-extension/2.0", "cline"),
        ("anthropic-python/0.51.0", "python-sdk"),
        ("anthropic-typescript/0.30.0", "typescript-sdk"),
        ("curl/7.88.1", None),
        ("", None),
    ],
)
def test_agent_detection(ua: str, expected: str | None) -> None:
    assert _agent_from_user_agent(ua) == expected
