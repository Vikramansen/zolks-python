# zolks

Cost observability for AI agents.

## Install

```bash
uv add zolks anthropic
# or
pip install zolks
```

## Usage

```python
import zolks
zolks.init()

from anthropic import Anthropic
client = Anthropic()
_ = client.messages.create(
    model="claude-haiku-4-5",
    max_tokens=10,
    messages=[{"role": "user", "content": "hi"}],
)
```

Then inspect usage:

```bash
zolks top
```

## What you get

- `zolks stats --since 24h|7d|30d`
- `zolks top --group-by agent|user|feature|model`
- `zolks tail`

Screenshot path (to be updated with a real capture): `docs/images/zolks-top.png`.

## How it works

`zolks.init()` enables local capture and auto-patches Anthropic message creation so each completed call emits a structured event into a background buffer that flushes to SQLite.

## Status

`0.1.0` — Anthropic only, SQLite only, no cloud yet. Roadmap in `ROADMAP.md`.
Known limitations are tracked in `KNOWN_LIMITATIONS.md`.

## License

MIT
