import json

import httpx
import pytest

from stonks.app import build_blocks
from stonks.blocks import fmt_market_cap, fmt_money, parse_symbols, valid_symbol, vibe
from stonks.finnhub import BASE_URL, Finnhub, QuoteError

QUOTES = {
    "AAPL": {"c": 250.5, "d": 3.25, "dp": 1.31, "h": 251.0, "l": 246.1, "o": 247.0, "pc": 247.25, "t": 1766000000},
    "GME": {"c": 20.0, "d": -2.5, "dp": -11.11, "h": 23.0, "l": 19.5, "o": 22.4, "pc": 22.5, "t": 1766000000},
    "NOPE": {"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0},
}
PROFILES = {
    "AAPL": {"name": "Apple Inc", "exchange": "NASDAQ NMS - GLOBAL MARKET", "currency": "USD",
             "marketCapitalization": 3_700_000.0, "logo": "https://example.com/aapl.png"},
}


def make_finnhub(calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Finnhub-Token"] == "test-key"
        sym = request.url.params["symbol"]
        if calls is not None:
            calls.append((request.url.path, sym))
        if request.url.path.endswith("/quote"):
            return httpx.Response(200, json=QUOTES.get(sym, QUOTES["NOPE"]))
        if request.url.path.endswith("/stock/profile2"):
            return httpx.Response(200, json=PROFILES.get(sym, {}))
        return httpx.Response(404)

    client = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    return Finnhub("test-key", client=client)


def test_parse_symbols():
    assert parse_symbols("  aapl, $tsla  AAPL gme ") == ["AAPL", "TSLA", "GME"]
    assert parse_symbols("") == []


def test_valid_symbol():
    for ok in ("AAPL", "BRK.B", "BINANCE:BTCUSDT", "^GSPC"):
        assert valid_symbol(ok)
    for bad in ("<SCRIPT>", "A" * 21, "AA PL"):
        assert not valid_symbol(bad)


def test_formatting():
    assert fmt_money(1234.5) == "$1,234.50"
    assert fmt_money(0.12345) == "$0.1235"
    assert fmt_money(10, "EUR") == "10.00 EUR"
    assert fmt_market_cap(3_700_000.0) == "$3.70T"
    assert fmt_market_cap(None) is None
    assert vibe(12)[0] == "🚀🚀🚀"
    assert vibe(-12)[0] == "🔥🗑️🔥"


def test_quote_and_profile_cache():
    calls = []
    fh = make_finnhub(calls)
    q = fh.quote("AAPL")
    assert q.price == 250.5 and q.change_pct == 1.31
    fh.profile("AAPL")
    fh.profile("AAPL")
    assert calls.count(("/api/v1/stock/profile2", "AAPL")) == 1


def test_unknown_symbol():
    with pytest.raises(QuoteError):
        make_finnhub().quote("NOPE")


def test_rate_limit():
    client = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(lambda r: httpx.Response(429)))
    with pytest.raises(QuoteError, match="rate limit"):
        Finnhub("k", client=client).quote("AAPL")


def test_build_blocks_multi():
    blocks, fallback = build_blocks(make_finnhub(), "aapl gme nope <x>")
    text = json.dumps(blocks, ensure_ascii=False)
    assert "Apple Inc" in text and "$250.50" in text and "🚀" in text
    assert "🔥🗑️🔥" in text
    assert "Mkt cap $3.70T" in text and "Range $246.10 – $251.00" in text
    assert "· NASDAQ" in text and "GLOBAL MARKET" not in text
    assert "accessory" not in text and "context" not in text  # one compact block per quote
    assert "no quote found for `NOPE`" in text
    assert "doesn't look like a ticker" in text
    assert fallback == "AAPL 250.50 (+1.31%) · GME 20.00 (-11.11%)"


def test_build_blocks_help():
    blocks, _ = build_blocks(make_finnhub(), "")
    assert "Usage" in blocks[0]["text"]["text"]


def test_read_git_sha(tmp_path):
    from stonks.version import read_git_sha

    git = tmp_path / ".git"
    (git / "refs/heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    assert read_git_sha(tmp_path) is None
    (git / "packed-refs").write_text("# pack-refs\nabc123 refs/heads/main\n")
    assert read_git_sha(tmp_path) == "abc123"
    (git / "refs/heads/main").write_text("def456\n")
    assert read_git_sha(tmp_path) == "def456"
    assert read_git_sha(tmp_path / "nope") is None


def test_version():
    import stonks

    assert stonks.__version__ == "1.0.3"


def test_github_sha_fallback(monkeypatch):
    import io
    import json as _json

    from stonks import version

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(version.urllib.request, "urlopen", lambda req, timeout: Resp(_json.dumps({"sha": "feed1234"}).encode()))
    assert version.github_sha() == "feed1234"

    def boom(req, timeout):
        raise OSError("offline")

    monkeypatch.setattr(version.urllib.request, "urlopen", boom)
    assert version.github_sha() is None


@pytest.mark.parametrize("text", ["", "help", "--help", "-h", "?"])
def test_help_variants(text):
    blocks, fallback = build_blocks(make_finnhub(), text)
    assert fallback == "stonks help" and "--help" in blocks[0]["text"]["text"]
