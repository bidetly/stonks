# stonks 🚀

A Slack bot for a personal workspace. `/stonks AAPL` posts the current quote with price, change, day range, market cap and an appropriate amount of tendies energy.

```
/stonks AAPL
/stonks tsla gme nvda     # up to 5 at once
/stonks                   # help
```

It runs in **Socket Mode**: the bot opens an outbound WebSocket to Slack, so there's no public URL, no Cloudflare tunnel and no open ports. Run it on any box at home.

Quotes come from [Finnhub](https://finnhub.io) (free tier: 60 calls/min, US stocks in real time). Each lookup uses one call for the quote, plus one for the company profile, which is cached for a day.

## Setup

### 1. Finnhub key
Sign up at <https://finnhub.io/register> and copy your API key.

### 2. Slack app
1. Go to <https://api.slack.com/apps> → **Create New App** → **From a manifest**, pick your workspace, and paste [`slack-manifest.yaml`](slack-manifest.yaml).
2. **Basic Information** → **App-Level Tokens** → **Generate Token and Scopes**, add the `connections:write` scope. Copy the `xapp-...` token.
3. **Install App** → install to your workspace. Copy the **Bot User OAuth Token** (`xoxb-...`).

### 3. Run it
```sh
cp .env.example .env    # fill in the three values
docker compose up -d --build
docker compose logs -f  # should say "starting stonks in Socket Mode"
```

Then type `/stonks AAPL` in any channel.

### With Arcane (git sync)
1. **Settings → Git repositories** (or similar): add `https://github.com/bidetly/stonks` with a GitHub fine-grained token that has read-only *Contents* access to this repo.
2. Create a **GitOps sync** for a new project: branch `main`, compose path `compose.yml`, **directory mode** (so the Dockerfile and source get staged for `build: .`), and an auto-sync interval.
3. In the project's environment / `.env`, set `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN` and `FINNHUB_API_KEY`. Arcane keeps local `.env` values as an overlay, so syncs don't overwrite them.
4. Deploy. Pushes to `main` are picked up on the next sync.

### Without Docker
```sh
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
set -a; . ./.env; set +a
.venv/bin/python -m stonks
```

## Config

| Variable | Default | |
|---|---|---|
| `SLACK_BOT_TOKEN` | required | `xoxb-...` |
| `SLACK_APP_TOKEN` | required | `xapp-...` with `connections:write` |
| `FINNHUB_API_KEY` | required | |
| `STONKS_PUBLIC` | `true` | `false` makes replies visible only to you |
| `STONKS_COMMAND` | `/stonks` | if you rename the slash command |
| `LOG_LEVEL` | `INFO` | |

Errors (bad ticker, rate limit) are always sent only to the person who ran the command.

## Tests
```sh
.venv/bin/pytest
```

## Layout
- `stonks/app.py`: Bolt app, slash command handler, Socket Mode entrypoint
- `stonks/finnhub.py`: minimal Finnhub client (`/quote`, `/stock/profile2`)
- `stonks/blocks.py`: Block Kit formatting and the 🚀/📉 vibes

Not financial advice.

## Versioning
The version lives in `stonks/__init__.py` (semver, releases tagged `vX.Y.Z`). At startup the bot logs the version and the git commit it was built from, e.g. `stonks v1.0.0 (commit 34f73bb8456f)`. The commit is read from `.git` at image build time; pass `--build-arg GIT_SHA=...` (or set `STONKS_GIT_SHA`) to override it. `/stonks help` shows the version too.
