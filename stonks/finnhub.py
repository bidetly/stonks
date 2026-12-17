"""Tiny Finnhub client: just the two endpoints the bot needs."""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

BASE_URL = "https://finnhub.io/api/v1"


class QuoteError(Exception):
    """Raised when a quote can't be fetched or the symbol is unknown."""


@dataclass(frozen=True)
class Quote:
    symbol: str
    price: float
    change: float
    change_pct: float
    high: float
    low: float
    open: float
    prev_close: float
    timestamp: int


@dataclass(frozen=True)
class Profile:
    name: str
    exchange: str
    currency: str
    market_cap_m: float | None  # in millions, as Finnhub reports it
    logo: str | None
    weburl: str | None


class Finnhub:
    def __init__(
        self,
        api_key: str,
        client: httpx.Client | None = None,
        profile_ttl: float = 24 * 3600,
    ) -> None:
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=5.0)
        self._api_key = api_key
        self._profile_ttl = profile_ttl
        self._profiles: dict[str, tuple[float, Profile | None]] = {}

    def _get(self, path: str, symbol: str) -> dict:
        try:
            r = self._client.get(
                path,
                params={"symbol": symbol},
                headers={"X-Finnhub-Token": self._api_key},
            )
        except httpx.HTTPError as e:
            raise QuoteError(f"couldn't reach Finnhub: {e}") from e
        if r.status_code == 429:
            raise QuoteError("Finnhub rate limit hit, try again in a minute")
        if r.status_code in (401, 403):
            raise QuoteError("Finnhub rejected the API key (or this symbol needs a paid plan)")
        if r.status_code != 200:
            raise QuoteError(f"Finnhub returned HTTP {r.status_code}")
        return r.json() or {}

    def quote(self, symbol: str) -> Quote:
        d = self._get("/quote", symbol)
        # Finnhub returns all zeros / nulls for unknown symbols rather than a 404.
        if not d.get("c") or not d.get("t"):
            raise QuoteError(f"no quote found for `{symbol}`")
        return Quote(
            symbol=symbol,
            price=float(d["c"]),
            change=float(d.get("d") or 0.0),
            change_pct=float(d.get("dp") or 0.0),
            high=float(d.get("h") or 0.0),
            low=float(d.get("l") or 0.0),
            open=float(d.get("o") or 0.0),
            prev_close=float(d.get("pc") or 0.0),
            timestamp=int(d["t"]),
        )

    def profile(self, symbol: str) -> Profile | None:
        """Company profile, cached. Returns None for ETFs/crypto/etc. with no profile."""
        now = time.monotonic()
        hit = self._profiles.get(symbol)
        if hit and now - hit[0] < self._profile_ttl:
            return hit[1]
        try:
            d = self._get("/stock/profile2", symbol)
        except QuoteError:
            return None  # profile is decoration; never fail the quote over it
        prof = None
        if d.get("name"):
            prof = Profile(
                name=d["name"],
                exchange=d.get("exchange") or "",
                currency=d.get("currency") or "USD",
                market_cap_m=d.get("marketCapitalization") or None,
                logo=d.get("logo") or None,
                weburl=d.get("weburl") or None,
            )
        self._profiles[symbol] = (now, prof)
        return prof
