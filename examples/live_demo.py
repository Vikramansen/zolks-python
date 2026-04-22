"""Interactive live demo for Zolks + Anthropic capture."""

from __future__ import annotations

from getpass import getpass
import os
import sys


def main() -> int:
    print("Zolks live demo")
    print("-------------")

    api_key = getpass("Anthropic API key (hidden): ").strip()
    if not api_key:
        print("No API key provided. Exiting.")
        return 1

    message = input("Message to send: ").strip()
    if not message:
        print("No message entered. Exiting.")
        return 1

    agent = input("Agent name (default: live-demo): ").strip() or "live-demo"

    os.environ["ANTHROPIC_API_KEY"] = api_key

    import zolks
    from anthropic import Anthropic
    from zolks.core.config import get_config
    from zolks.cli.stats import stats_cmd
    from zolks.cli.top import top_cmd

    zolks.init(enabled=True, auto_patch=True, env="local-demo")
    cfg = get_config()

    client = Anthropic()
    print("\nSending request to Anthropic...")
    try:
        with zolks.tag(agent=agent, feature="live-demo"):
            response = client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=180,
                messages=[{"role": "user", "content": message}],
            )
    except Exception as exc:  # noqa: BLE001
        print(f"\nRequest failed: {type(exc).__name__}: {exc}")
        print("Tip: verify API key, network, and Anthropic account access to the model.")
        return 1

    print("\nModel reply:")
    # Anthropic SDK returns structured content blocks; this keeps weekend-1 demo simple.
    text_chunks: list[str] = []
    for block in getattr(response, "content", []):
        block_type = getattr(block, "type", "")
        if block_type == "text" and hasattr(block, "text"):
            text_chunks.append(str(getattr(block, "text")))
            continue
        if isinstance(block, dict) and block.get("type") == "text":
            text_chunks.append(str(block.get("text", "")))
    rendered = "\n".join(text_chunks).strip()
    if rendered:
        print(rendered)
    else:
        print("(No text content detected; raw response below)")
        print(response)

    print("\nCaptured usage summary:")
    stats_cmd.main(args=["--since", "24h"], prog_name="zolks stats", standalone_mode=False)
    print("\nTop spenders:")
    top_cmd.main(
        args=["--group-by", "agent", "--since", "24h", "--limit", "5"],
        prog_name="zolks top",
        standalone_mode=False,
    )

    print(f"\nEvent DB: {cfg.db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
