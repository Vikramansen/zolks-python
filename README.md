# zolks

Cost observability for AI agents.

## Install

```bash
uv sync --extra dev
# or with pip
pip install zolks
```

## Fastest live demo

```python
uv run python examples/live_demo.py
```

Paste API key, type one message, and it will show:
- model reply
- `zolks stats`
- `zolks top`

## Minimal usage in your code

```python
import zolks
zolks.init()
from anthropic import Anthropic
client = Anthropic()
client.messages.create(
    model="claude-haiku-4-5",
    max_tokens=20,
    messages=[{"role": "user", "content": "hi"}],
)
```

Then run:

```bash
zolks top
zolks stats
zolks tail
```

## Run tests quickly

```bash
./scripts/test.sh
```

## Status

`0.1.0` — Anthropic only, SQLite only, no cloud yet. Roadmap in `ROADMAP.md`.
Known limitations are tracked in `KNOWN_LIMITATIONS.md`.

## License

MIT
