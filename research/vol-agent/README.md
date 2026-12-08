# ES volatility agent

**v1 result (2026-12-08): no edge.** Walk-forward 2023 Q1 to 2026 Q1: 494 trades, 56.7% hit, payoff 0.69, −0.89 points a trade after costs, no better than a random direction (p = 0.60).

Tests whether a small, explainable "agent" can trade ES intraday off ATR: **fade** a move that has already used a large share of the expected daily range, or **follow** a break out of an unusually quiet first half hour. Every quarter it re-scores a fixed menu of 108 setups on the previous 12 months and switches on at most one of each kind. Write-up, pre-registered rules and kill criteria: [docs/theses/vol-agent.md](../../docs/theses/vol-agent.md).

## Files

| File | What it is |
|---|---|
| `agent.py` | The whole pipeline: RTH days and ATR, the setup menu, 1-minute fill simulation with costs, quarterly walk-forward learning, daily caps, report. |
| `agent_v2.py` | Version 2: any hour, NYSE-close daily ATR plus weekly ATR, holds up to 3 days, flat before weekends and holidays. Reuses v1's costs, learning and stats. |
| `synthetic.py` | Random-walk bars with volatility clustering and no edge. The agent must find nothing here; it is the leak and fill-bug check. |
| `tests/` | Fill-logic tests and the no-edge check. `python -m pytest research/vol-agent -q` |
| `output/` | Written by `agent.py` (results.json, per-trade, choices and grid CSVs). Not committed; the 2026-12-08 run is summarised in the thesis. |

## Running it

Needs the ES continuous series from [data/](../../data/README.md):

```bash
python -m data.futures.continuous --root ES --roll volume --adjust backadjust
python research/vol-agent/agent.py --bars data/futures/derived/ES/ES_1m_volume_backadjust.parquet
```

Data: Databento `GLBX.MDP3` `ohlcv-1m`, 2022-01-01 to the holdout start (2026-03-31 21:00 UTC), volume roll, back-adjusted. The holdout is never read: `data.holdout.check_frame` raises if it is.

## Learning, in one paragraph

At the start of each quarter from 2023 Q1 to 2026 Q1, take the last 365 days of simulated trades for each setup. A setup is eligible if it had at least 40 trades, won at least 60% of them, made money after costs, and its neighbours on the grid (one step up or down in level, target or stop) made money on average too. The eligible fade and follow setups with the best neighbour-averaged expectancy trade the next quarter, unchanged. If nothing is eligible, the agent stays flat. Only the next-quarter trades count as results.

## Sanity check on synthetic data (no edge by construction)

On the random walk the agent still finds "eligible" setups with ≥ 60% training win rates most quarters, and then trades them out of sample at a 58% hit rate, 0.68 payoff, negative expectancy, and p = 0.54 against random direction. That is the point of the random-direction baseline: **a 60% win rate on its own is not evidence of an edge.**
