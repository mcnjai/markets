# ES volatility agent: fade or follow by how much of the expected range is used

- **Stage:** idea (fields 1–6 and 11 written on 2026-12-08, before any ES data was downloaded or looked at)
- **Owner / date opened:** Marc, 2026-12-08
- **Code:** [research/vol-agent/](../../research/vol-agent/)
- **Related:** [volatility-range thesis](volatility-range.md) (Pillars 2 and 3), [fund rulebook](../fund-rulebook.md), [data/README.md](../../data/README.md) (holdout)

## Marc's brief, and how each point is met

| Brief | How the study meets it |
|---|---|
| Learns and improves by itself | Every quarter it re-scores a **fixed, small menu** of 108 setups on the previous 12 months and switches on at most one fade and one follow setup for the next quarter. It never invents new rules, and it can decide to trade nothing. |
| Expected win ratio of at least 60% | A setup is only eligible if it won ≥ 60% of its trades in the training year, **and** has positive expectancy after costs. See the warning below. |
| Target ≥ 20% ATR on every trade | Targets on the menu are 0.20 and 0.30 ATR only. |
| Every trade has a stop | Stops of 0.20, 0.30 or 0.40 ATR, placed with the entry. |
| ≤ 10 trades a day | Each setup fires at most once per direction per day, so at most 4 trades a day; a hard cap of 10 is also enforced. |
| ≤ 5 contracts at any time | Hard cap in the portfolio step. With 1 contract per trade and at most two active setups it never binds. |
| No weekend position | Every trade is closed by 15:55 New York on the day it opens, so nothing is held overnight, let alone over a weekend. |
| Volatility is the cornerstone | Every level (entry, target, stop, filter) is a multiple of ATR, and a volatility-regime switch (ATR 5 ÷ ATR 60) is part of the menu. |
| Explainable in simple terms | See field 1. |

**Warning on the 60% win rate.** A win rate can be bought by moving the stop. On a pure random walk, a trade with a target of T and a stop of S wins about S ÷ (T + S) of the time: a 0.2 ATR target with a 0.3 ATR stop wins 60% of the time **with no edge at all**, and loses money once costs are paid. So the 60% rule is kept as a constraint, but the agent is judged on **expectancy after costs**, compared with the same trades taken in a random direction. Hit rate is always reported next to the payoff ratio.

## 1. Name and idea

Each morning, measure how big a normal ES day is (its ATR). During the day, if price has already travelled an unusually large share of that normal day away from the open, bet on a small pullback (**fade**). If the first half hour was unusually quiet and price breaks out of it, bet on a small continuation (**follow**). Take profit at 20–30% of a normal day's range, with a stop of similar size, and be flat by the close. Every quarter, look back at the last year and switch on only the version of each setup that actually made money after costs.

## 2. Hypothesis

H1 (fade): on ES regular-hours days, after price first reaches k × ATR from the open (k = 0.4, 0.6 or 0.8) between 10:00 and 15:00 New York, a trade back toward the open reaches a 0.2–0.3 ATR target before its stop more often than a trade taken in a random direction from the same point, by enough to be profitable after costs.

H2 (follow): on days whose opening 30-minute range is small relative to ATR, the first break of that opening range between 10:00 and 15:00 extends 0.2–0.3 ATR before its stop more often than a random-direction trade from the same point, by enough to be profitable after costs.

H3 (the agent): a quarterly re-selection of the best eligible setup on the previous 12 months produces positive expectancy after costs **in the following quarter**, the one it has not seen, across 2023 Q1 to 2026 Q1.

## 3. Volatility condition

- **ATR:** simple average of the last 14 regular-hours (09:30–16:00 New York) true ranges, through yesterday's close. Known before today's open. All levels are multiples of it.
- **Fade trigger:** distance from today's open ≥ k × ATR, k ∈ {0.4, 0.6, 0.8}: the day has already used a lot of its expected range in one direction.
- **Follow filter:** opening-range width (09:30–10:00) ÷ ATR ≤ c, c ∈ {0.25, 0.35, no limit}: the day has used little of its expected range.
- **Regime switch:** volatility ratio = ATR(5) ÷ ATR(60), both through yesterday. "Calm" < 1.0, "stretched" ≥ 1.0, or "any". The round cut-off of 1.0 is set in advance, not fitted.

Why it matters: the volatility-range thesis predicts stretched days fade and quiet days extend. The menu lets the data say whether either is true, within a small, pre-declared space.

## 4. Trade rule

| | Fade | Follow |
|---|---|---|
| Entry | Resting limit at open ± k × ATR, against the move. Filled only if price trades one tick through the limit. | Stop order one tick beyond the opening-range high (buy) or low (sell), filled with one tick of slippage, or at the bar's open if it gaps through. |
| Target | 0.20 or 0.30 ATR from the fill (limit; filled only if traded through by one tick) | same |
| Stop | 0.20, 0.30 or 0.40 ATR from the fill (filled one tick worse, or at the bar's open on a gap) | same |
| Time exit | Close of the 15:55 bar, one tick worse | same |
| Entry window | Trigger bar between 10:00 and 15:00 New York | same |
| Per day | Once per direction per setup | same |

Fills are simulated on 1-minute bars. When a bar touches both the stop and the target, the stop is assumed to come first. A target is never filled in the entry bar; a stop can be. Costs: $5 per contract round trip for commission and fees (0.1 point), plus the slippage above. A second run uses two ticks of slippage on every market fill.

**Event days:** no special handling in the first test, which is a weakness (see field 11 and failure modes). FOMC and CPI days are reported separately once the main result is in.

**Size:** 1 contract per trade for the research numbers. Rule 2 sizing (0.5% of capital ÷ stop in dollars, capped at 5 contracts across all open trades) is applied in the portfolio view.

## 5. Data

- ES futures, Databento `GLBX.MDP3`, `ohlcv-1m`, 2022-01-01 to the holdout start (2026-03-31 21:00 UTC). See [data/README.md](../../data/README.md).
- Continuous series: volume roll (yesterday's leader), back-adjusted so ATR has no roll jumps. Intraday point moves are unaffected by the adjustment.
- Regular-hours bars only for trading and ATR. Early-close days (e.g. the day after Thanksgiving) simply end earlier.
- **Not used:** the older ES data in fund-platform (it runs into the holdout and has a flawed roll adjustment).
- **Holdout:** everything from 2026-03-31 21:00 UTC is sealed. The agent's learning never sees it. It is tested once, only if this thesis passes field 11 in-sample, and only after the out-of-sample test is written down.

## 6. Baseline

1. **Random direction:** every trade the agent takes is also simulated in the opposite direction from the same bar, with the same target and stop. A coin flip between the two is the random baseline. The agent must beat it (permutation p-value < 0.05) on its walk-forward trades. This catches "60% win rate bought with a wide stop".
2. **No learning:** one setup fixed now, before any data: fade, k = 0.6, target 0.2, stop 0.3, any regime. If the agent can't beat a fixed rule, the "learning" adds nothing but risk of over-fitting.
3. **Zero:** expectancy after costs must be above zero.

## 11. Kill criteria (written before any results)

The thesis does **not** move to paper trading if any of these hold on the walk-forward trades (2023 Q1 to 2026 Q1, never seen by the learning step that chose them):

1. Expectancy after costs is ≤ 0.
2. It does not beat the random-direction baseline (p ≥ 0.05).
3. Walk-forward hit rate is below 55% (the brief asks for 60%; a drop of more than about two standard errors is a sign of over-fitting).
4. Fewer than 100 walk-forward trades.
5. More than half the profit comes from a single calendar year or a single quarter.
6. Two ticks of slippage on every market fill turns expectancy negative.
7. The chosen setup changes almost every quarter **and** the quarters disagree on sign (the "learning" is chasing noise).

Live (if it ever gets there): the fund rulebook's Rule 4 drawdown ladder, and a live hit rate more than two standard errors below the walk-forward hit rate.

## 7. In-sample result

Not run yet. Waiting for data.

## 8. Out-of-sample validation

Walk-forward is the main test (see H3). The sealed holdout is not touched.

## 9. Costs and slippage

As in field 4. Not run yet.

## 10. Risk fit

Not run yet.

## 12. Variations log

| Date | Version | What changed | Result |
|---|---|---|---|
| 2026-12-08 | v1 | Menu of 108 setups (2 families × 3 levels × 2 targets × 3 stops × 3 regimes), quarterly refit on 12 months, neighbour-averaged scoring. | Not run yet |
