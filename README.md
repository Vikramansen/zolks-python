# zolks

Cost observability for AI agents.

## Install

```bash
uv add zolks
# or
pip install zolks
```

## Usage

```python
import zolks
zolks.init()
```

Then use Anthropic as usual; Zolks auto-captures events to local SQLite.

## What you get

- `zolks stats`
- `zolks top`
- `zolks tail`

Screenshot of `zolks top` will be added during milestone 8.

## How it works

`zolks.init()` enables local capture and auto-patches Anthropic message creation so each completed call emits a structured event into a background buffer that flushes to SQLite.

## Status

`0.1.0` — Anthropic only, SQLite only, no cloud yet. Roadmap in `ROADMAP.md`.

## License

MIT
