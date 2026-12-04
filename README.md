# Ring-MCP

[![Tests](https://github.com/khabbazan/ring-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/khabbazan/ring-mcp/actions/workflows/tests.yml)
[![Ruff](https://github.com/khabbazan/ring-mcp/actions/workflows/ruff.yml/badge.svg)](https://github.com/khabbazan/ring-mcp/actions/workflows/ruff.yml)
[![PyPI](https://img.shields.io/pypi/v/ring-mcp)](https://pypi.org/project/ring-mcp/)
[![Python](https://img.shields.io/pypi/pyversions/ring-mcp)](https://pypi.org/project/ring-mcp/)
[![MCP Registry](https://img.shields.io/badge/MCP%20Registry-io.github.khabbazan%2Fring--mcp-7c3aed)](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.khabbazan/ring-mcp)
[![mcpfarsi: Ring MCP](https://mcpfarsi.ir/badge/ring-mcp.svg)](https://mcpfarsi.ir/servers/ring-mcp/)

**Give an AI agent a pair of eyes on [Ring](https://ring.ir) (رینگ), Iran's free classifieds app.**

Ring-MCP is an unofficial, read-only [MCP](https://modelcontextprotocol.io) server. Your agent can search ads in any city or province, open an ad in full, compare several ads, find the cheapest or best-value ones for a budget, judge whether a price is fair, and watch a search for new ads. All prices are in Toman. It works in Claude, Cursor, Copilot and any other MCP client.

<!-- mcp-name: io.github.khabbazan/ring-mcp -->

Ring's public API is small: it lists ads newest first and nothing else. No price sort, no result count, no similar-ads call, no single-ad endpoint. Everything that makes Ring-MCP useful beyond a plain listing (ranking, deal scoring, market statistics, appraisal, watches) is computed here, on the ads fetched during the call.

<p align="center"><img src="docs/demo.gif" alt="Chatting with an MCP client that calls Ring-MCP: a Persian table of the best-value Peugeot 206 ads under one billion Toman" width="760"></p>

## Contents

- [Quick start](#quick-start)
- [What you can ask](#what-you-can-ask)
- [Tools](#tools)
- [Prompts and resources](#prompts-and-resources)
- [Behaviour](#behaviour)
- [Limits](#limits)
- [Configuration](#configuration)
- [Development](#development)

## Quick start

Install from PyPI with `uvx`. **Do not clone the repository.** Needs [uv](https://docs.astral.sh/uv/) (uv fetches Python 3.12+ itself) and no account or token. The package is `ring-mcp`, the command is `uvx ring-mcp`, the server name is `ring`.

If you are an AI agent installing this for a user: pick the client below, run or write exactly that, then tell the user to restart the app. If the app can't find `uvx`, use its full path (`which uvx`, e.g. `/opt/homebrew/bin/uvx`; JSON does not expand `~`). Afterwards call `ring_status`: when it succeeds, tell the user Ring is connected (version, latency) and offer the example requests it returns (`example_requests`).

**Claude Code** (CLI): run

```bash
claude mcp add ring -- uvx ring-mcp
```

**Claude Desktop** (macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`, or Settings -> Developer -> Edit Config): add this under `mcpServers`, keep the other servers, then quit with Cmd+Q and reopen.

```json
{ "mcpServers": { "ring": { "command": "uvx", "args": ["ring-mcp"] } } }
```

**Codex** (CLI or app): run

```bash
codex mcp add ring -- uvx ring-mcp
```

or add to `~/.codex/config.toml`, then restart Codex:

```toml
[mcp_servers.ring]
command = "uvx"
args = ["ring-mcp"]
```

**Cursor and other clients** with an `mcpServers` file: use the same JSON as Claude Desktop.

Check the connection by asking the agent to call `ring_status`: it reports whether ring.ir is reachable and how fast. When it works, the agent also offers a few example requests to start with.

To run from source instead, see [Development](#development).

## What you can ask

- «یک پژو ۲۰۶ دست‌دوم در تهران زیر ۴۰۰ میلیون تومان پیدا کن و بگو کدام آگهی ارزش بیشتری دارد.»
- «۷۵۰ میلیون برای این آگهی منصفانه است؟ <لینک آگهی>»
- «آپارتمان اجاره‌ای در مشهد با ودیعه زیر ۳۰۰ میلیون نشان بده، فقط آگهی‌های ۶ ساعت اخیر.»
- «آگهی‌های تازه‌ی آیفون ۱۵ در اصفهان را زیر نظر بگیر و بگو از دفعه‌ی قبل چه چیزی اضافه شده.»
- «میانه‌ی قیمت پراید در روزهایی که بررسی کردم چطور تغییر کرده؟»

Persian queries work best; Arabic letter variants and Persian/Arabic digits are folded to match.

## Tools

Every tool is prefixed `ring_`. An ad card has `id`, `title`, `price` (sale) or `deposit` + `rent`, `info` (mileage, condition...), `zone` (neighbourhood), `age_h` (hours since publication), `photos`, `pinned`, `urgent`, `escrow` (secure payment offered), `seller_type`, `url`, and `suspect_price` when the price looks like a placeholder or an outlier. Absent flags mean false. Every list shows at most 10 ads per page.

Typical sequence: `ring_places` / `ring_categories` -> `ring_filters` -> `ring_search` -> `ring_post` -> `ring_similar` / `ring_appraise` / `ring_compare`.

### Find places and categories

| Tool | What it does |
|---|---|
| `ring_places` | Provinces and cities (31 + 1,173) with ids and slugs |
| `ring_categories` | The 240-node category tree; search by name, list children |
| `ring_filters` | Every filter of a category: key, kind (range / select / switch), label, unit, options |
| `ring_filter_options` | Allowed values of a select filter (brands, years, colours), with text search |
| `ring_suggest` | The search box's suggestions: categories and business accounts |

### Search and price

| Tool | What it does |
|---|---|
| `ring_search` | Search a city, province or all Iran by category, text, price, deposit, photo, urgency and any category filter; multi-page merge, client-side age, keyword and neighbourhood filters, cursor paging |
| `ring_cheapest` | The cheapest ads of a search; placeholder and outlier prices skipped |
| `ring_best_for_budget` | Within a budget: best value with an explainable `deal_score`, and the most you can get; bait titles skipped; flats for sale ranked per m2 when the title states the area; rentals ask first whether the deposit counts (`rent_basis`: `rent_only` or `with_deposit`) |
| `ring_find_deals` | Ads priced well below the median of a search, no budget needed |
| `ring_market` | Price statistics (min, quartiles, median, max) plus breakdown by neighbourhood and by day |
| `ring_appraise` | Is an ad's price (or a price you give) high or low versus similar ads: percentile, verdict, fair band, confidence |
| `ring_new_since` | Ads published after a timestamp: poll with the returned `latest` |
| `ring_export` | The ads of a search as CSV or JSON lines |
| `ring_watch` | Saved searches: create, then check to get only the ads newer than the last check (local file) |
| `ring_price_trend` | One median asking price per day for a search, kept locally |
| `ring_status` | Is Ring reachable, latency, caches, saved watches |

### One ad

| Tool | What it does |
|---|---|
| `ring_post` | Full ad: price, specs, description, images, category path, map point |
| `ring_posts` | Up to 10 ads in one call, compact |
| `ring_compare` | 2 to 6 ads side by side: prices and only the specs that differ |
| `ring_similar` | Ads of the same category and brand word, in the ad's province, then all Iran |

All tools only read from Ring. Only `ring_watch` and `ring_price_trend` write, and only to a local file of your own searches.

## Prompts and resources

Ready-made starting points for clients that show prompts and resources.

| Prompt | Use it to |
|---|---|
| `ring_find_deal` | Find the best deals on a product, optionally within a budget and a place |
| `ring_appraise_ad` | Judge one ad's price and decide: buy, negotiate (with a target price) or skip |
| `ring_watch_search` | Save a search and report only what is new on each check |

| Resource | Content |
|---|---|
| `ring://guide` | The tool workflow in a few lines |
| `ring://categories` | The ten top-level categories (JSON) |
| `ring://provinces` | The provinces with ids and slugs (JSON) |

## Behaviour

- **10 per page, then it asks.** Every list shows at most 10 items. When more exist, the answer ends with the question «آیا صفحه بعدی را نشان بدهم؟» and the agent puts it to the user instead of fetching more on its own. `ring_search` and `ring_new_since` continue with `cursor` (older ads); the ranked tools and the lists of places, categories and filter options continue with `page`.
- **Rentals ask about the deposit.** `ring_best_for_budget` on a rental category first asks whether the deposit should count; `rent_basis` is `rent_only` or `with_deposit` (deposit converted to monthly cost at `deposit_rate_pct`, default 3%).
- **Titles are the links.** In every table the ad title links to the ad on ring.ir; there is no separate link column. Long titles are cut at 32 characters.
- **Unrelated results are flagged, not hidden.** Ring's text search also reads descriptions, so some results may not match `query`. When many shown ads share no word with it, a 🔎 note under the table says so; pass `keywords` to filter strictly.
- **A footer under every table.** `توجه: این نتایج به صورت غیر رسمی از منبع رینگ بدست اومدند. github.com/khabbazan/ring-mcp` closes each table answer.
- **The notice is required.** The line above is also stated as a rule (never summarized, shortened or dropped) in the server instructions, every tool description, every prompt and the `ring://guide` resource. A client can still drop it from its final answer; to be sure, add the same rule to your own preferences or project instructions.
- **Three offers per scenario.** Every answer ends with three follow-up offers written for that tool's scenario (search, price check, compare, watch...), as bullet points under the line «اگر می‌خواهی می‌توانم کارهای زیر را انجام بدهم:», above the notice (`follow_up_options` field in JSON answers; the notice is `source_notice`). Every tool picks its offers from what its answer holds: no result, one ad, a thin price sample, a price far below or above market, an empty watch list, a first price point and so on. The server instructions and every tool description require the agent to show all three word for word and ask which one the user wants. The offers live in `src/services/offers.py`. `ring_status` is the exception: it carries neither the offers nor the notice, and the agent shows its three example requests as three bullet points, one per line.
- **Notes in Persian.** Hints such as "too few priced ads" or "no ad states a price" come back in Persian under the table.

## Limits

- **Asking prices only**, as typed by sellers. A missing price means negotiable. Nothing here is financial advice.
- **A sample, not the market.** Price tools see the newest `pages` pages (up to 300 ads), not every ad. Use a narrow `query` (one model, one area) and raise `pages` for a wider scan.
- **Places.** `place` takes a city (`تهران`), a province (`استان تهران`), a slug (`tehran-province`) or `سراسر ایران`. Ring has no public neighbourhood filter, so `neighbourhoods=['ونک']` matches the fetched ads' `zone` text on our side, whole words only; `ring_watch` and `ring_price_trend` do not take it.
- **Filters.** `ring_filters` lists a category's keys. Range: `{"mileage": {"min": 0, "max": 50000}}`; select: `{"gearbox_type": ["automatic"]}` with values from `ring_filter_options`; switch: `{"has_escrow_payment": true}`. Unknown keys and values are reported in `ignored`, never silently dropped.
- **Ad details.** ring.ir now serves the ad page as a bare shell and loads the data from a guarded endpoint (rate limit and CAPTCHA) that this server never calls. `ring_post`, `ring_posts`, `ring_compare`, `ring_similar` and `ring_appraise` (by id) therefore answer from the list card of an ad that a search showed in this session: price, place text, condition, photo count, without description, specs, images or map point (`source: search` in the answer). An ad no search has shown gets a clear error; run `ring_search` for it first. If the ad page serves its data again, the full page is used. The list API tools are the stable core.
- **Similar and appraisal** are category plus brand-word searches. They ignore year, mileage, area and condition: refine with `query` and `filters`.
- **No phone numbers, chat, favourites or map search.** Contact the seller on ring.ir via `url`.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `RING_MCP_PROXY` | unset | Optional HTTP proxy URL for requests to ring.ir; system proxy settings are ignored |
| `RING_MCP_STATE` | `~/.ring-mcp/state.json` | File for saved watches and price history |

## Development

Every pull request runs the **Ruff** workflow (`.github/workflows/ruff.yml`: `ruff check` and `ruff format --check`). To allow merging only after it passes, mark the `ruff` job as a required status check: on GitHub, *Settings -> Branches -> Add branch protection rule* for `main`, tick *Require status checks to pass before merging* and select `ruff`.

To run from source, clone into a folder that does not exist yet and point `--directory` at it (a wrong path makes the server exit at once with `No such file or directory`; in a JSON file use full paths for `command` and `--directory`):

```bash
git clone https://github.com/khabbazan/ring-mcp.git ~/ring-mcp
claude mcp add ring -- uv --directory ~/ring-mcp run ring-mcp
```

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest -q                  # offline, recorded fixtures
uv run pytest -m integration -q   # real ring.ir
```

### Releasing to PyPI

`.github/workflows/publish.yml` publishes with PyPI Trusted Publishing (no token). One-time setup: add a publisher for project `ring-mcp`, workflow `publish.yml`, environment `pypi` on pypi.org, and create the `pypi` environment in the GitHub repo settings. Then:

1. Bump `version` in `pyproject.toml` and the two `version` fields in `server.json` (the workflow checks they match the tag). Keep the `server.json` description at 100 characters or fewer (registry limit).
2. Run `uv run pytest -q` and `uv run ruff check .`, then commit and push to `main` and wait for CI to pass.
3. Tag and publish the release (the tag must be `v<version>`):

   ```bash
   git tag v<version> && git push origin v<version>
   gh release create v<version> --title "v<version>" --notes "what changed"
   ```

4. The workflow runs tests, builds, checks metadata and uploads to PyPI. After PyPI, the same workflow publishes `server.json` to the official MCP registry with GitHub OIDC (no token). Glama builds its own release from the GitHub release.

Versions on PyPI and the registry are immutable: a mistake needs a new version number.

A README-only fix needs no release: push to `main`, then press "Sync Server" in Glama (Admin -> Repository). The PyPI page only changes with a new version.

Run the workflow manually (Actions -> Publish to PyPI -> Run workflow) to push a build to TestPyPI first (needs a `testpypi` publisher/environment).

Everything lives directly under `src/` and is installed as the `ring_mcp` package:

| Path | Role |
|---|---|
| `server.py` | Setup only: instructions, registration of tools, prompts and resources, the entry point |
| `tools/` | One file per tool |
| `prompts/`, `resources/` | Prompt templates and read-only resources |
| `services/http.py` | The only HTTP code: shared client, retries, redirects |
| `services/core.py` | Text folding, prices, zones, categories, filters, query building, paged fetching |
| `services/posts.py` | Ad-page parser and comparable-ad search |
| `services/pricing.py` | Bait detection, deal score, price statistics |
| `services/store.py` | The local state file |
| `services/result.py` | The `Ok` / `Err` result type |
| `services/output.py` | Compact JSON for tool answers |

Services never raise for expected failures: they return `Err(message)`, and only the tool layer calls `.unwrap()` to turn it into a tool error the model can read.

Tests live in `tests/`, which mirrors `src/`, as `pytest_<subject>.py` files with `test_success_...` / `test_failed_...` names. Shared fixtures are in `tests/conftest.py`, recorded ring.ir responses in `tests/fixtures`, data builders in `tests/factory`. A test checks that the tool tables above match the tools the server actually lists.

### Glama listing

The server is listed on Glama: [glama.ai/mcp/servers/khabbazan/ring-mcp](https://glama.ai/mcp/servers/khabbazan/ring-mcp). There you can browse the tools, check the quality score and try the server online with [MCP Inspector](https://glama.ai/mcp/inspector).

<a href="https://glama.ai/mcp/servers/khabbazan/ring-mcp"><img width="380" alt="khabbazan/ring-mcp MCP server" src="https://glama.ai/mcp/servers/khabbazan/ring-mcp/badges/card.svg" /></a>

## Disclaimer

Unofficial and not affiliated with Ring. It reads public data through the endpoints of the ring.ir web app, which can change without notice. Everything it returns is asking prices typed by sellers, not advice. Keep request rates low.

MIT licensed.
