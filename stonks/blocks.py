"""Block Kit rendering for quotes. Pure functions, easy to test."""

from __future__ import annotations

import re

from . import __version__
from .finnhub import Profile, Quote

SYMBOL_RE = re.compile(r"^[A-Z0-9.\-:^=]{1,20}$")
MAX_SYMBOLS = 5

HELP_WORDS = ("--HELP", "-H", "HELP", "?")
HELP_TEXT = (
    "*/stonks* — stock quotes, stonks and tendies 🍗🚀\n"
    "*Usage:* `/stonks <symbol> [symbol ...]`\n"
    "• `/stonks AAPL` · one quote\n"
    "• `/stonks tsla gme nvda` · up to "
    f"{MAX_SYMBOLS} at once (spaces or commas, `$` optional)\n"
    "• `/stonks --help` · this help\n"
    "Each quote shows price, daily change, open, day range and market cap. "
    "Quotes come from Finnhub. Not financial advice. 🦍\n"
    f"_stonks v{__version__}_"
)


def parse_symbols(text: str) -> list[str]:
    """Split the slash command text into clean, de-duplicated, upper-case symbols."""
    seen: list[str] = []
    for raw in re.split(r"[\s,]+", text or ""):
        sym = raw.strip().lstrip("$").upper()
        if sym and sym not in seen:
            seen.append(sym)
    return seen


def valid_symbol(sym: str) -> bool:
    return bool(SYMBOL_RE.match(sym))


def vibe(change_pct: float) -> tuple[str, str]:
    """(emoji, tagline) for a given daily move."""
    if change_pct >= 10:
        return "🚀🚀🚀", "to the moon, tendies for everyone"
    if change_pct >= 5:
        return "🚀🚀", "stonks only go up"
    if change_pct >= 1:
        return "🚀", "tendies secured"
    if change_pct > 0:
        return "📈", "green is green"
    if change_pct == 0:
        return "😐", "crab market"
    if change_pct > -1:
        return "📉", "just a dip"
    if change_pct > -5:
        return "📉🩸", "buy the dip?"
    if change_pct > -10:
        return "💎🙌", "diamond hands time"
    return "🔥🗑️🔥", "wendy's is hiring"


def fmt_money(v: float, currency: str = "USD") -> str:
    prefix = "$" if currency == "USD" else ""
    suffix = "" if currency == "USD" else f" {currency}"
    decimals = 4 if 0 < abs(v) < 1 else 2
    return f"{prefix}{v:,.{decimals}f}{suffix}"


def fmt_market_cap(millions: float | None) -> str | None:
    if not millions:
        return None
    dollars = millions * 1_000_000
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6)):
        if dollars >= div:
            return f"${dollars / div:,.2f}{unit}"
    return f"${dollars:,.0f}"


def short_exchange(name: str) -> str:
    """'NASDAQ NMS - GLOBAL MARKET' -> 'NASDAQ', 'NEW YORK STOCK EXCHANGE, INC.' stays readable."""
    name = name.split(" - ")[0].replace(" NMS", "").strip()
    return {"NEW YORK STOCK EXCHANGE, INC.": "NYSE"}.get(name, name)


def quote_blocks(q: Quote, p: Profile | None) -> list[dict]:
    """Compact layout: name line, price line, stats line, all in one block."""
    currency = p.currency if p else "USD"
    emoji, _ = vibe(q.change_pct)
    sign = "+" if q.change >= 0 else ""

    title = f"*{q.symbol}*" + (f" · {p.name}" if p else "")
    if p and p.exchange:
        title += f" · {short_exchange(p.exchange)}"

    stats = [
        f"Open {fmt_money(q.open, currency)}",
        f"Range {fmt_money(q.low, currency)} – {fmt_money(q.high, currency)}",
    ]
    mcap = fmt_market_cap(p.market_cap_m if p else None)
    if mcap:
        stats.append(f"Mkt cap {mcap}")

    # One block on purpose: Slack puts fixed spacing between blocks.
    text = (
        f"{title}\n"
        f"*{fmt_money(q.price, currency)}*  "
        f"{sign}{q.change:,.2f} ({sign}{q.change_pct:.2f}%) {emoji}\n"
        + "  ·  ".join(stats)
    )
    return [{"type": "section", "text": {"type": "mrkdwn", "text": text}}]


def error_block(text: str) -> dict:
    return {"type": "section", "text": {"type": "mrkdwn", "text": f":warning: {text}"}}
