# Decisions log

Decisions Marc has made about the fund and the research, newest first. Each entry says what was decided and where it came from. The project Google Drive has a matching decisions log.

| Date | Decision | Context |
|---|---|---|
| 2026-12-08 | **Out-of-sample holdout:** in-sample data runs 2022-01-01 to the close of the CME session on 2026-03-31 (21:00 UTC). Everything after is held out: not downloaded, loaded or looked at until a thesis is ready for its out-of-sample test. | Data thread. Enforced in [`data/holdout.py`](../data/holdout.py); see [`data/README.md`](../data/README.md). |
| 2026-12-08 | Futures data is stored **raw, per contract**, as Databento delivers it; continuous series are built from it as needed. ES first. | Data thread. |
| 2026-12-08 | This repo (`mcnjai/markets`) is the single home for the project's code and documentation. | Layout: `research/`, `platform/`, `docs/`. |
| 2026-11-27 | Start with **futures only**; global macro (other instruments) stays a later possibility, added through the rule-change process. | Rulebook comments. Marc first leaned to global macro, then chose futures as the market he knows best. |
| 2026-11-27 | **OTC FX options are out of scope** for now. | Rulebook comment. |
| 2026-11-27 | A **correlation or cross-asset regime is not a fund rule**; it is not part of Rule 1 or the template's volatility condition. | Rulebook comment. A thesis may still use correlation as a feature. |
| 2026-11-27 | **No fixed numeric evidence bar** in Rule 7 for now; evidence is judged thesis by thesis against the template. | Rulebook comment. |
| 2026-11-27 | Drawdown limits (Rules 4 and 5) are set in **multiples of volatility (σ)**, not fixed percentages. | Rulebook comment, based on Man Group and Graham Capital practice. |
| 2026-11-27 | The template's hypothesis horizon is in **periods** (minutes, hours or days), because the fund will trade intraday too. | Rulebook comment. |
| 2026-11-27 | Two-level structure: **fund rules** on top, **theses** below; "volatility-based" is Rule 1. | Volatility thesis thread. |
| 2026-11-27 | **AI broadening thesis retired.** The rotation was real, but the KO/NVDA signal never beat a random day. | [AI broadening write-up](theses/ai-broadening.md). |
| 2026-11-24 | **Databento** is the data source for futures. Spot FX would need a second source; CME FX futures (6E, 6J) cover FX for now. | Platform thread. |
| 2026-11-24 | Backtesting platform: **start fresh** (`fund-platform`) rather than build on `moon-proto`; reuse only the Databento fetcher, the downloaded data and setup notes. | Platform thread. |
| 2026-11-24 | The **overnight dip** idea from moon-proto is **parked** for later. | Platform thread. |
| 2026-12-08 | **ES volatility agent v1 failed** its kill criteria (walk-forward 56.7% hit, payoff 0.69, −0.89 pts/trade, p = 0.60 vs random). Marc chose to keep the thesis open and test v2 (any hour, up to 3-day holds, weekly ATR). Holdout left sealed. | [vol-agent thesis](theses/vol-agent.md) |
