"""Integration tests for the local proxy using httpx MockTransport."""

from __future__ import annotations

import gzip
import json
import sqlite3
from pathlib import Path
from typing import Any, Callable

import httpx
from starlette.testclient import TestClient

from zolks.core.buffer import get_buffer
from zolks.core.config import init


def _fake_anthropic(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content) if request.content else {}
    model = body.get("model", "claude-haiku-4-5")
    if body.get("stream"):
        return httpx.Response(
            200,
            content=b"event: message_stop\ndata: {}\n\n",
            headers={"content-type": "text/event-stream"},
        )
    return httpx.Response(
        200,
        json={
            "id": "msg_test",
            "model": model,
            "usage": {"input_tokens": 42, "output_tokens": 17},
            "content": [{"type": "text", "text": "hi"}],
        },
    )


def _make_app(
    monkeypatch: Any,
    upstream_fn: Callable[[httpx.Request], httpx.Response] = _fake_anthropic,
) -> Any:
    from zolks.proxy import server as server_mod

    transport = httpx.MockTransport(upstream_fn)
    original_cls = httpx.AsyncClient

    def patched(*args: Any, **kwargs: Any) -> Any:
        kwargs["transport"] = transport
        return original_cls(*args, **kwargs)

    monkeypatch.setattr(server_mod.httpx, "AsyncClient", patched)
    return server_mod.create_app(upstream_url="https://api.anthropic.com")


def test_proxy_non_streaming_emits_event(tmp_path: Path, monkeypatch: Any) -> None:
    db = tmp_path / "events.db"
    init(db_path=db, auto_patch=False)
    app = _make_app(monkeypatch)

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json={
                "model": "claude-haiku-4-5",
                "max_tokens": 10,
                "messages": [{"role": "user", "content": "hi"}],
            },
            headers={"user-agent": "claude-code/1.0.0"},
        )
    assert response.status_code == 200
    assert response.json()["usage"]["input_tokens"] == 42

    get_buffer().close()

    conn = sqlite3.connect(str(db))
    rows = conn.execute(
        "SELECT agent, input_tokens, output_tokens, cost_nanodollars FROM events"
    ).fetchall()
    conn.close()
    assert len(rows) == 1
    agent, inp, out, cost_nano = rows[0]
    assert agent == "claude-code"
    assert inp == 42
    assert out == 17
    assert cost_nano > 0


def test_explicit_zolks_headers_override_user_agent(tmp_path: Path, monkeypatch: Any) -> None:
    db = tmp_path / "events.db"
    init(db_path=db, auto_patch=False)
    app = _make_app(monkeypatch)

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json={"model": "claude-haiku-4-5", "max_tokens": 10, "messages": []},
            headers={
                "user-agent": "claude-code/1.0.0",
                "x-zolks-agent": "manual-override",
                "x-zolks-user": "u_999",
                "x-zolks-tag-environment": "prod",
            },
        )
    assert response.status_code == 200

    get_buffer().close()

    conn = sqlite3.connect(str(db))
    row = conn.execute("SELECT agent, user_id, tags_json FROM events").fetchone()
    conn.close()
    assert row is not None
    agent, user_id, tags_json = row
    assert agent == "manual-override"
    assert user_id == "u_999"
    tags = json.loads(tags_json)
    assert tags.get("environment") == "prod"


def test_streaming_emits_placeholder_event(tmp_path: Path, monkeypatch: Any) -> None:
    db = tmp_path / "events.db"
    init(db_path=db, auto_patch=False)
    app = _make_app(monkeypatch)

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json={"model": "claude-haiku-4-5", "stream": True, "messages": []},
            headers={"user-agent": "aider/0.50.0"},
        )
    assert response.status_code == 200

    get_buffer().close()

    conn = sqlite3.connect(str(db))
    row = conn.execute("SELECT agent, stream, input_tokens, output_tokens FROM events").fetchone()
    conn.close()
    assert row is not None
    agent, stream, inp, out = row
    assert agent == "aider"
    assert stream == 1
    assert inp == 0
    assert out == 0


def test_catchall_forwards_without_event(tmp_path: Path, monkeypatch: Any) -> None:
    db = tmp_path / "events.db"
    init(db_path=db, auto_patch=False)

    def count_tokens(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json={"input_tokens": 10})

    app = _make_app(monkeypatch, upstream_fn=count_tokens)
    with TestClient(app) as client:
        response = client.post(
            "/v1/messages/count_tokens",
            json={"model": "claude-haiku-4-5", "messages": []},
        )
    assert response.status_code == 200
    assert response.json() == {"input_tokens": 10}

    get_buffer().close()

    conn = sqlite3.connect(str(db))
    count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    assert count == 0


def test_proxy_strips_content_encoding_header(tmp_path: Path, monkeypatch: Any) -> None:
    db = tmp_path / "events.db"
    init(db_path=db, auto_patch=False)

    def compressed_like_response(request: httpx.Request) -> httpx.Response:
        del request
        payload = json.dumps(
            {"type": "error", "error": {"type": "authentication_error"}}
        ).encode()
        return httpx.Response(
            401,
            content=gzip.compress(payload),
            headers={"content-encoding": "gzip", "content-type": "application/json"},
        )

    app = _make_app(monkeypatch, upstream_fn=compressed_like_response)
    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json={"model": "claude-haiku-4-5", "max_tokens": 10, "messages": []},
        )

    assert response.status_code == 401
    assert "content-encoding" not in response.headers
