"""Slack app: /stonks <symbol> over Socket Mode."""

from __future__ import annotations

import logging
import os
import sys

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from .blocks import HELP_TEXT, HELP_WORDS, MAX_SYMBOLS, error_block, parse_symbols, quote_blocks, valid_symbol
from . import __version__
from .finnhub import Finnhub, QuoteError
from .version import git_sha

log = logging.getLogger("stonks")


def build_blocks(finnhub: Finnhub, text: str) -> tuple[list[dict], str]:
    """Turn the slash command text into (blocks, fallback_text)."""
    symbols = parse_symbols(text)
    if not symbols or symbols[0] in HELP_WORDS:
        return [{"type": "section", "text": {"type": "mrkdwn", "text": HELP_TEXT}}], "stonks help"

    blocks: list[dict] = []
    summary: list[str] = []
    for i, sym in enumerate(symbols[:MAX_SYMBOLS]):
        if i:
            blocks.append({"type": "divider"})
        if not valid_symbol(sym):
            blocks.append(error_block(f"`{sym}` doesn't look like a ticker"))
            continue
        try:
            q = finnhub.quote(sym)
        except QuoteError as e:
            log.info("quote failed for %s: %s", sym, e)
            blocks.append(error_block(str(e)))
            continue
        blocks.extend(quote_blocks(q, finnhub.profile(sym)))
        summary.append(f"{sym} {q.price:,.2f} ({q.change_pct:+.2f}%)")

    if len(symbols) > MAX_SYMBOLS:
        blocks.append(error_block(f"only showing the first {MAX_SYMBOLS} symbols"))
    return blocks, " · ".join(summary) or "no quotes"


def create_app(finnhub: Finnhub, command: str = "/stonks", public: bool = True) -> App:
    app = App(token=os.environ["SLACK_BOT_TOKEN"])

    @app.command(command)
    def stonks(ack, command, respond):
        ack()  # Slack wants this within 3 seconds; the quote comes after.
        blocks, fallback = build_blocks(finnhub, command.get("text", ""))
        has_quote = fallback not in ("no quotes", "stonks help")
        respond(
            blocks=blocks,
            text=fallback,
            response_type="in_channel" if (public and has_quote) else "ephemeral",
        )

    return app


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    log.info("stonks v%s (commit %s)", __version__, git_sha())
    missing = [k for k in ("SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "FINNHUB_API_KEY") if not os.environ.get(k)]
    if missing:
        log.error("missing environment variables: %s", ", ".join(missing))
        sys.exit(f"missing environment variables: {', '.join(missing)}")

    finnhub = Finnhub(os.environ["FINNHUB_API_KEY"])
    public = os.environ.get("STONKS_PUBLIC", "true").lower() not in ("0", "false", "no")
    app = create_app(finnhub, command=os.environ.get("STONKS_COMMAND", "/stonks"), public=public)
    log.info("starting stonks in Socket Mode 🚀")
    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()


if __name__ == "__main__":
    main()
