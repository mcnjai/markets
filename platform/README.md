# Backtesting platform

**Status: the code is not in this repo yet.** It lives in a local git repo on Marc's Mac at `~/repos/fund-platform` (no remote, nothing pushed). This folder records what exists there, what was found, and what is missing, so the next step can import it here.

Scope: **futures first** (CME, via Databento). Global macro instruments come later, through the [rule-change process](../docs/fund-rulebook.md#how-a-fund-rule-is-added-or-changed).

## History

1. **moon-proto review (2026-11-24).** An earlier prototype in `~/repos/moon-proto`: NautilusTrader 1.219.0, about 1,600 lines of Python (about 400 of them Nautilus code), Databento CME futures data, and 15 experiment notes. It had no git, no tests, and couldn't be reproduced (missing 1-min and 5-min ES files and several scripts). The decision was to **start fresh** and carry over only the Databento fetcher, the downloaded data and the Apple Silicon setup notes. moon-proto was left unchanged.
2. **fund-platform scaffold (2026-11-24).** Built on Marc's Mac, committed locally.
3. **Expected-range groundwork (2026-11-24).** CME-session daily bars and no-look-ahead range forecasts added.

## What fund-platform has (as reported on 2026-11-24)

- **Stack:** NautilusTrader 1.219 (the newest that installs on macOS 14; newer releases need macOS 15), native arm64 Python, `uv` with a committed lockfile, `pytest`.
- **Layout:** `src/fundlab/` with `data/` (Databento fetcher, CSV-to-catalog), `instruments.py`, `costs.py`, `backtest/runner.py`, `reports.py`; `tests/`; `scripts/`.
- **Data:** a Nautilus Parquet catalog (kept out of git). ES 30-min bars from 2010; YM and 6E 30-min from 2016; daily bars for those plus CL, GC, ZN. Bar timestamps shifted from open time to close time, as Nautilus expects.
- **Instruments:** spec table for ES, MES, NQ, YM, 6E, 6J, CL, GC, ZN and EUR/USD, built into Nautilus objects rather than hard-coded.
- **Costs:** $2.25 per side commission plus 1 tick of slippage on market and stop orders (an ES round trip costs $29.50). Limit orders fill only when price trades through, not on a touch.
- **CME-session daily bars** (18:00–17:00 ET, stamped at session close, no Sunday rows) for ES, YM and 6E, rebuilt from 30-min bars. The original daily bars were cut on UTC days and are wrong for range work.
- **Range forecasts** with no look-ahead: 14-day average range, ATR(14), Parkinson. Tests check that the forecast for session t uses nothing from t or later.
- **Tests:** 55 passing at last report.

### Plumbing check, not a strategy

Long ES 09:30 to 16:00 every day in 2023: 248 trades, $33.1k gross, $25.8k net, max drawdown −$25.9k, hit rate 57%, payoff ratio 0.91. This only shows costs are charged; it is not evidence of any edge.

### Range forecast calibration on ES (2010–26, 4,110 sessions)

| Forecast | Actual ÷ forecast (mean) | Median | Within ±20% |
|---|---|---|---|
| 14-day average range | 1.02 | 0.92 | 36% |
| ATR(14) | 1.01 | 0.90 | 34% |
| Parkinson | 0.98 | 0.86 | 32% |

Right on average, noisy on any one day.

## What is missing

- **The code itself in this repo.** It needs importing from `~/repos/fund-platform` (code, tests, lockfile only; no data, no catalog, no `.env`).
- **Roll costs** are not charged.
- **One instrument per backtest**; no portfolio runs.
- **CL and GC** need monthly roll logic in the fetcher (CL alone was quoted at $244).
- **Data quality:** the moon-proto ES back-adjusted series had a fake ~15-point jump each roll night (fixed in the session bars). YM and 6E for 2024–25 are mixed with bars from the wrong contract; some were removed, but a fresh download is the real fix.
- **More history:** NQ, 6J, MES and ZN were quoted at about $66. Marc had not approved the purchase at last report.
- **No spot FX data.** Databento doesn't sell it; CME FX futures stand in for now.
- **Nautilus upgrade** blocked on macOS 15.
- **Range-exhaustion tests** (80% and 100% touch) not yet run.

## Parked

- **Overnight dip on ES** (from moon-proto): buy a down-day close in trending regimes, exit at the 09:30 open. In-sample 2021–26: 198 trades, +$65–73k on one contract, 64–66% hit rate, max drawdown about $6–7k, with costs. The reported Sharpe of 4–5 is overstated (per-trade P&L annualised with √252 on about 36 trades a year; roughly 1.5–2 is more realistic), and limit fills were optimistic. Parked by Marc; not re-tested in fund-platform.
