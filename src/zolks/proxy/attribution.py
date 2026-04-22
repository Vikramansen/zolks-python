"""Attribution helpers for proxied traffic."""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

USER_AGENT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"claude-code", re.IGNORECASE), "claude-code"),
    (re.compile(r"aider", re.IGNORECASE), "aider"),
    (re.compile(r"cursor", re.IGNORECASE), "cursor"),
    (re.compile(r"windsurf", re.IGNORECASE), "windsurf"),
    (re.compile(r"cline", re.IGNORECASE), "cline"),
    (re.compile(r"continue", re.IGNORECASE), "continue"),
    (re.compile(r"zed", re.IGNORECASE), "zed"),
    (re.compile(r"anthropic-python", re.IGNORECASE), "python-sdk"),
    (re.compile(r"anthropic-typescript", re.IGNORECASE), "typescript-sdk"),
    (re.compile(r"anthropic-sdk", re.IGNORECASE), "anthropic-sdk"),
]


def _agent_from_user_agent(user_agent: str) -> Optional[str]:
    if not user_agent:
        return None
    for pattern, name in USER_AGENT_PATTERNS:
        if pattern.search(user_agent):
            return name
    return None


def extract_attribution(request: Any, body_json: dict[str, Any]) -> dict[str, Any]:
    """Infer attribution from explicit headers first, then User-Agent heuristics."""
    headers: Mapping[str, str] = request.headers
    explicit_agent = headers.get("x-zolks-agent")
    explicit_user = headers.get("x-zolks-user")
    explicit_feature = headers.get("x-zolks-feature")
    explicit_session = headers.get("x-zolks-session")

    detected_agent = _agent_from_user_agent(headers.get("user-agent", ""))
    agent = explicit_agent or detected_agent

    custom_tags: dict[str, str] = {}
    for name, value in headers.items():
        lowered = name.lower()
        if lowered.startswith("x-zolks-tag-"):
            key = lowered[len("x-zolks-tag-") :]
            if key:
                custom_tags[key] = value

    return {
        "agent": agent,
        "user_id": explicit_user,
        "feature": explicit_feature,
        "session_id": explicit_session,
        "tags": custom_tags,
    }
