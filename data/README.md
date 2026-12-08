# Data

Code, manifests and docs for the market data the research uses. **The data itself is not in git**: it is large, and Databento's licence covers our own use, not redistribution. Each file's source, date range, size, cost and checksum go in a committed manifest, so the data can be rebuilt and checked.

## Out-of-sample holdout

| | From | To (exclusive) |
|---|---|---|
| **In-sample** (research) | 2022-01-01 00:00 UTC | 2026-03-31 21:00 UTC |
| **Holdout** (out-of-sample) | 2026-03-31 21:00 UTC | onwards |

The holdout starts at the close of the CME session on Tuesday 31 March 2026 (17:00 New York). Cutting at midnight UTC would leak the first three hours of the 1 April session, which opens at 18:00 New York on the 31st.

Rules:

- Holdout data is **not downloaded, not loaded and not looked at**, including charts, until a thesis has passed its in-sample stage and its out-of-sample test is written down. It is meant to be used once per thesis.
- The cutoff lives in one place, [`holdout.py`](holdout.py). The fetcher refuses any request that ends after it, and the loaders raise if any row is inside it.
- Moving the cutoff is a [decision](../docs/decisions.md), logged with the reason. Each extra look at the holdout makes it less out-of-sample.
- Roughly eight months of holdout (April to early December 2026) exist today, and it grows as time passes.

## Layout

```
data/
  holdout.py                  in-sample window and holdout guard
  futures/
    fetch.py                  Databento download: contracts, estimate, download, verify
    continuous.py             continuous series built from the raw contracts
    apikey.py                 finds the API key (env, macOS Keychain, or .env)
    manifest/ES.json          committed: contracts, files, sizes, sha256, cost
    raw/ES/<schema>/          gitignored: one .dbn.zst per contract, as delivered
    derived/ES/               gitignored: continuous series and roll tables
    tests/                    synthetic-data tests, no key needed
```

Raw files are kept exactly as Databento delivers them (DBN, zstd-compressed). Anything derived is rebuilt from them, never edited by hand.

## Futures: ES (E-mini S&P 500)

- **Source:** Databento, dataset `GLBX.MDP3` (CME Globex MDP 3.0).
- **Contracts:** every ES quarterly outright (H, M, U, Z) listed during the in-sample window, found from Databento's instrument definitions for `ES.FUT`. Calendar spreads are left out. Contracts are requested by `instrument_id`, because CME symbols repeat every ten years (ESH2 was March 2012 and March 2022). Files are named with a four-digit year, e.g. `ESH2022`.
- **Window per contract:** from the later of its listing and 2022-01-01, to the earlier of its expiry and the holdout start. Contracts still trading at the cutoff (ESM2026 and later) are cut there and flagged `truncated_at_holdout` in the manifest.

### Schemas

| Schema | Why | Default |
|---|---|---|
| `definition` | Expiry, tick size, multiplier and listing date per contract. Needed to choose contracts and roll dates. Small. | yes (in the `contracts` step) |
| `ohlcv-1m` | 1-minute bars. Enough for volatility forecasts, expected daily range, mean reversion vs expansion, autocorrelation, and an approximate time-at-price and volume profile. Cheap. | yes |
| `statistics` | Exchange settlement prices, open interest and official volume. Settlements are the honest daily close; open interest is a second roll signal. Small. | yes |
| `trades` | Every trade with price, size and aggressor side. Gives an exact volume profile and time at price, and a test of how realistic our fill assumptions are. Much larger. | no; add once a thesis needs it, after a cost check |
| `mbp-1` / `mbp-10` / `mbo` | Order book. Only for execution research. Expensive. | no |

Hourly and daily bars are built from the 1-minute bars rather than bought. Databento's daily bars cut on UTC midnight, which splits CME sessions; the 2026-11-24 platform review found that cut was wrong for range work.

Notes on `ohlcv-1m`: bars are stamped at the **open** of the minute (`ts_event`), and a minute with no trades has no bar. Prices are actual trade prices, not settlements.

### How to download

Run on Marc's Mac, from the repo root, with the API key set up as below.

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r data/requirements.txt
python -m data.futures.fetch contracts --root ES --max-cost 5   # definitions, prints cost first
python -m data.futures.fetch estimate  --root ES                # cost per contract and schema
python -m data.futures.fetch download  --root ES --max-cost 50  # refuses if the estimate is higher
python -m data.futures.fetch verify    --root ES                # checksums against the manifest
```

Every step asks Databento for the cost before downloading, and `download` stops if the estimate is above `--max-cost`. Files already in the manifest are skipped, so a rerun only fetches what is missing.

**Downloads are on demand.** Pull only what a study needs, e.g. `download --schemas ohlcv-1m --contracts ESH2025 ESM2025 --max-cost 2`. `estimate` and `download` both print what the manifest says has been spent so far. The account's free credit is not visible through the API; check the Databento billing page.

### Cost estimates (2026-12-08, Databento `get_cost`, nothing bought)

ES, 1 Jan 2022 to the holdout cutoff, 21 outright contracts with data (ESH2022 to ESH2027):

| Schema | Outrights | Incl. calendar spreads | Billable size (outrights) |
|---|---|---|---|
| `definition` | $0.01 | $0.06 | 9 MB |
| `ohlcv-1m` | $7.56 | $8.81 | 116 MB |
| `statistics` | $0.13 | $0.17 | 138 MB |
| **Default set** | **$7.70** | **$9.04** | **262 MB** |
| `trades` | $659 | $664 | 25 GB |
| `mbp-1` | $1,210 | $1,214 | 722 GB |

These are estimates for the whole window; re-run `estimate` before buying, since prices can change.

### Continuous contracts

```bash
python -m data.futures.continuous --root ES --roll volume --adjust none
python -m data.futures.continuous --root ES --roll calendar --days-before 8 --adjust backadjust
```

- **Roll:** `volume` trades the contract with the most volume in the *previous* session and only rolls forward; `calendar` rolls a fixed number of days before expiry. Both avoid look-ahead.
- **Adjust:** `none` keeps real prices (use it for time at price and volume profile); `backadjust` subtracts roll gaps so point ranges and point P&L are continuous; `ratio` keeps percentage returns continuous. Each output has a roll table listing every roll, when its gap was measured, and the gap.
- Which roll and adjustment a study used goes in its README, because results can differ between them.

## API key

The key is never pasted in chat, committed, or printed. [`apikey.py`](futures/apikey.py) looks for it in this order:

1. the `DATABENTO_API_KEY` environment variable;
2. **macOS Keychain** (recommended): `security add-generic-password -a "$USER" -s databento -w`, which prompts for the key so it never reaches shell history;
3. a `DATABENTO_API_KEY=...` line in `.env` at the repo root (gitignored).

Also in the Databento portal: use a key made only for this project, so it can be revoked on its own, and set a monthly spending limit.

## Tests

```bash
python -m pytest data
```

They use synthetic bars and check the holdout guard, contract naming, contract windows, roll timing (no look-ahead) and adjustments.
