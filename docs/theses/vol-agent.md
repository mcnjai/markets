# ES volatility agent: fade or follow by how much of the expected range is used

- **Stage:** idea, still open. Version 1 (intraday only) failed its kill criteria on 2026-12-08. Marc asked to keep exploring rather than retire it, so version 2 (any hour, holds up to 3 days, weekly ATR) is being tested. Fields 1–6 and 11 of each version were written before that version was run.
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

## Version 1 result in plain words

**No edge.** Over 2023 Q1 to 2026 Q1, the quarters the agent had not seen when it chose its setups, it lost $22,020 on 494 trades (1 contract, after costs). It won 56.7% of trades, but the average win was 13.75 points and the average loss 20.05 points (payoff 0.69). At that payoff it needed about 59.3% just to break even. Taking the same entries in a random direction did slightly *better* (p = 0.60). The fixed rule with no learning lost too. The sealed holdout (from 31 Mar 2026) was **not** used, because the thesis failed before reaching that stage.

## 7. In-sample result

Data: 2022-03-28 to 2026-03-31, 1,033 RTH days after the 60-day warm-up, median ATR 60.7 points, 55.9% of days "calm" (ATR5/ATR60 < 1).

The whole menu over the whole period (in-sample, i.e. picked with hindsight, 108 setups tried):

| | 1 tick slippage | 2 ticks |
|---|---|---|
| Setups with positive expectancy | 37 of 108 | 16 of 108 |
| Setups with hit rate ≥ 60% | 14 | 12 |
| Both | 12 | 8 |
| Best setup | fade, 0.8 ATR from open, TP 0.3, SL 0.4, stretched days: 123 trades, 61.8% hit, +2.01 pts/trade, t = 0.95 | same, +1.89 pts, t = 0.89 |

The best setup in hindsight has a t-stat under 1 after 108 tries. That is what chance alone produces. Among the top 10, the follow setups did better than their mirror trades, but none by a margin that survives the number of setups tried.

## 8. Out-of-sample validation

Walk-forward: quarterly refit on the previous 365 days, 13 test quarters (2023 Q1 to 2026 Q1), one contract per trade, daily caps applied (they never bound).

| | 1 tick | 2 ticks |
|---|---|---|
| Trades / days traded | 494 / 353 | 452 / 317 |
| Hit rate | 56.7% | 56.0% |
| Average win / loss | +13.75 / −20.05 pts | +13.57 / −20.26 pts |
| Payoff ratio | 0.69 | 0.67 |
| Expectancy per trade | −0.89 pts (−$44.57), −0.015 ATR | −1.32 pts (−$66.06), −0.023 ATR |
| t-stat | −1.03 | −1.46 |
| Total | −$22,020 | −$29,860 |
| Max drawdown | −$33,965 | −$35,888 |
| Exits: target / stop / time | 253 / 163 / 78 | 227 / 153 / 72 |
| Random direction, same entries | −0.68 pts, 57.5% hit | −0.84 pts, 57.7% hit |
| p (random does at least as well) | 0.60 | 0.71 |

By year (1 tick): 2023 −$4,945 (51.8% hit); 2024 +$8,248 (64.1%, t = 0.93); 2025 −$17,145 (55.3%); 2026 Q1 −$8,178 (56.3%). Only 2024 made money, and not significantly. Quarterly: 5 of 13 quarters positive.

By family (1 tick): fade 231 trades, 57.1% hit, −0.66 pts; follow 263 trades, 56.3% hit, −1.10 pts.

No-learning baseline (fade, 0.6 ATR, TP 0.2, SL 0.3, any regime), 2023 on: 395 trades, 53.4% hit, payoff 0.77, −0.81 pts per trade, p = 0.61 against random direction. **The learning added nothing.**

**What the learning did.** Every quarter, the chosen setups had won 60–78% of their training trades with positive expectancy. In the next quarter they won 56.7% on average and lost money. The training win rates were largely the stop-versus-target arithmetic (a 0.2 target with a 0.4 stop wins about 67% on a random walk) plus selection from 108 candidates. The agent's choices drifted toward wide stops and "stretched" days, and switched setups most quarters. The synthetic random-walk check showed the same pattern: 58% hit, negative expectancy, p = 0.54.

## 9. Costs and slippage

$5 per contract round trip in fees, plus one tick on stops, stop-entries and time exits (limits fill at their price, but only after a one-tick trade-through). Costs are about 0.35–0.6 points a trade, which is small against 12–18 point targets and stops. **Costs are not why it fails.** Expectancy is negative before the second tick, and the random-direction trades lose about the same amount.

## 10. Risk fit

Not applicable to v1, because it failed. For reference, one contract per trade had a $34k drawdown against $22k of losses over 3¼ years.

## 11. Kill criteria: v1 outcome

| # | Criterion | Result |
|---|---|---|
| 1 | Expectancy after costs ≤ 0 | **Failed:** −0.89 pts (1 tick), −1.32 pts (2 ticks) |
| 2 | Does not beat random direction (p ≥ 0.05) | **Failed:** p = 0.60 / 0.71 |
| 3 | Walk-forward hit rate < 55% | Passed (56.7%), which shows again that hit rate alone means little |
| 4 | Fewer than 100 trades | Passed (494) |
| 5 | Profit from one year or quarter | **Failed:** 2024 was the only profitable year |
| 6 | Two ticks turn it negative | Already negative |
| 7 | Setup changes most quarters and quarters disagree | **Failed:** the setup changed most quarters, and quarterly results flipped sign |

## 12. Variations log

| Date | Version | What changed | Result |
|---|---|---|---|
| 2026-12-08 | v1 | Menu of 108 setups (2 families × 3 levels × 2 targets × 3 stops × 3 regimes), regular hours only, quarterly refit on 12 months, neighbour-averaged scoring. | Walk-forward −0.89 pts/trade, 56.7% hit, payoff 0.69, p = 0.60 vs random. Failed kill criteria 1, 2, 5, 7. |
| 2026-12-08 | v2 | Marc's changes: trade any hour, ATR from NYSE closes, add a weekly scale with weekly ATR, hold up to 3 days, flat before weekends. 144 setups. See "Version 2". | See "Version 2 result" |

## What would be worth testing instead (not done)

- **Why the follow setups beat their mirror in-sample.** The opening-range break on stretched days was the one consistent pattern (in the top 10, every follow setup's mirror lost money). It is weak and was found after the fact, so it would need its own pre-registered thesis and fresh data, not a re-run on this period.
- **Rest-of-day and overnight horizons** instead of 0.2–0.3 ATR scalps. A target that small sits inside the noise of a single hour.
- **Event days** (FOMC, CPI) separated out, as field 4 promised. Not done, because the main test failed first.

Raw outputs (results.json, per-trade and grid CSVs) are on Marc's Mac in `research/vol-agent/output/` and are not committed.

## Version 2 (pre-registered 2026-12-08, before it was run)

Marc's changes after v1: (1) trade at any hour, never holding over a weekend, with ATR measured from NYSE closes; (2) allow holds of up to 3 days, and use ATR to size the **week's** move as well as the day's.

| | v2 rule |
|---|---|
| Day | 16:00 New York close to the next 16:00 close, including the overnight Globex session. Daily ATR(14) uses these closes. Days with fewer than 300 one-minute bars are skipped. |
| Week | Friday 16:00 close to Friday 16:00 close (Mon–Fri trading days). Weekly ATR = average of the last 10 weekly true ranges. |
| Scales | **Day:** levels in daily ATR from yesterday's NYSE close, hold up to 24 hours. **Week:** levels in weekly ATR from last Friday's close, hold up to 72 hours. |
| Fade | Limit order against the move at reference ± k × ATR, k ∈ {0.4, 0.6, 0.8}; first touch in the day or week, once per direction. |
| Follow | Stop order one tick beyond the previous day's (week's) high or low, only if that previous day's (week's) range was ≤ c × ATR, c ∈ {0.6, 0.8, no limit}; once per direction per day (week). |
| Target / stop | Target 0.3 or 0.5 ATR, stop 0.3 or 0.5 ATR, in the ATR of the scale. Both above the 20% ATR floor. |
| Regime | ATR(5)/ATR(60) daily, < 1 calm, ≥ 1 stretched, or any. |
| Weekend | Every trade is closed at the 15:55 bar on the last trading day of the week, and before any break in trading of more than 12 hours (so holidays too). No entries between that exit and the Sunday reopen. |
| Entries | Any hour the market is open, including overnight. |
| Menu | 2 scales × 2 families × 3 levels × 2 targets × 2 stops × 3 regimes = **144 setups**. |
| Learning | As v1: quarterly refit on the previous 365 days (training trades must start at least 4 days before the quarter, so none is still open), ≥ 30 training trades, ≥ 60% hit, positive expectancy and positive neighbour average. Best eligible setup per scale and family, so up to 4 active. |
| Caps | 1 contract per trade, ≤ 5 open, ≤ 10 new trades a day. |
| Costs | As v1: $5 round trip; one tick on stop entries, stops and time exits; second run with two ticks. Overnight liquidity is thinner, so the two-tick run matters more here. |
| No-learning baseline | Week scale, fade, k = 0.6, target 0.3, stop 0.5, any regime. |
| Kill criteria | Same seven as v1, on the v2 walk-forward trades. |

The holdout stays sealed. Trying v2 after seeing v1 fail is a second look at the same 2022–2026 data, so any v2 "pass" is weaker evidence than a first-try pass, and the holdout is what would settle it.

## Version 2 result

**Still no edge, and worse than v1.** Walk-forward 2023 Q1 to 2026 Q1, 1 contract per trade, after costs:

| | 1 tick | 2 ticks |
|---|---|---|
| Trades / days traded | 409 / 337 | 344 / 299 |
| Hit rate | 54.3% | 54.1% |
| Average win / loss | +26.1 / −36.5 pts | +26.6 / −37.2 pts |
| Payoff ratio | 0.72 | 0.71 |
| Expectancy per trade | −2.51 pts (−$126), −0.031 ATR | −2.72 pts (−$136) |
| t-stat | −1.34 | −1.28 |
| Total / max drawdown | −$51,395 / −$56,710 | −$46,858 / −$57,548 |
| Random direction, same entries | −0.70 pts, 56.5% hit | −1.33 pts |
| p (random does at least as well) | 0.85 | 0.76 |
| Median hold | 7.3 hours | 7.5 hours |
| Exits: target / stop / time | 192 / 148 / 69 | 158 / 119 / 67 |
| Trades held over a gap > 12 h (weekend/holiday) | 0 | 0 |

Data: 1,035 NYSE-close days and 212 weeks; median daily ATR 67 points, median weekly ATR 156 points (2.3 × daily, close to the √5 ≈ 2.24 a random walk gives).

By scale and family (1 tick; p is against random direction):

| | Trades | Hit | Payoff | Exp. pts | t | p |
|---|---|---|---|---|---|---|
| Day fade | 158 | 51.9% | 0.61 | −5.25 | −2.40 | 0.96 |
| Day follow | 154 | 55.8% | 0.64 | −2.15 | −1.19 | 0.86 |
| Week follow | 97 | 55.7% | 0.84 | +1.38 | +0.22 | 0.44 |
| Week fade | 0 | | | | | never eligible |

Week follow went to −0.89 pts with two ticks. By year (1 tick): 2023 −$14,800; 2024 +$7,620; 2025 −$44,340; 2026 Q1 +$125. 4 of 13 quarters were positive.

No-learning baseline (week fade, k = 0.6, target 0.3, stop 0.5): 126 trades, 54.0% hit, payoff 0.92, +1.52 pts per trade, t = 0.35, p = 0.29 against random. Slightly positive but indistinguishable from luck, with a −$41,700 drawdown on one contract.

Grid (in-sample, 144 setups): 49 had positive expectancy, 14 had hit ≥ 60% (all 14 also positive), and 67 of 144 beat their mirror trade, which is about half, as chance would give.

**What v2 taught us**

1. **Longer holds didn't help.** Trades held for hours instead of minutes had bigger wins and bigger losses in the same ratio. The win rate still came mostly from where the stop sat relative to the target.
2. **Overnight entries were worse** (−3.06 pts per trade outside 09:00–16:00, against −1.96 inside).
3. **Direction bias, not edge.** Longs made +0.32 pts a trade and shorts lost −5.72. ES rose a lot over 2023–2025, so anything long did better. That is market drift, which buy-and-hold captures more cheaply, not a timing skill.
4. **The fades lost most.** Fading a stretched day lost 5.25 points a trade (t = −2.4): when ES had moved 0.4–0.8 daily ATR from yesterday's close, it tended to keep going, not come back. This is the one result with a t-stat above 2, and it points **against** mean reversion at these levels. It is a candidate for its own pre-registered test (following, not fading, a stretched day), with the multiple-testing caveat that it was found after 252 tries across v1 and v2.
5. **The learner kept switching.** Each quarter's choice had won 60–67% in training. Week fade was never eligible, and some quarters had nothing eligible at all.

## 11. Kill criteria: v2 outcome

| # | Criterion | Result |
|---|---|---|
| 1 | Expectancy ≤ 0 | **Failed** (−2.51 / −2.72 pts) |
| 2 | Not better than random direction | **Failed** (p = 0.85 / 0.76) |
| 3 | Hit rate < 55% | **Failed** (54.3%) |
| 4 | < 100 trades | Passed (409) |
| 5 | Profit from one year | Not applicable: no overall profit |
| 6 | Two ticks turn it negative | Already negative |
| 7 | Setup changes most quarters | **Failed** |

## Step 3: trend day or fade day? (pre-registered 2026-12-08, before it was run)

Marc's question after v1 and v2: can we tell, early enough to act, whether a move will **continue** (follow it) or **reverse** (fade it)? Tested at two horizons, intraday and up to 3 days. **No trades are simulated in this step.** It only asks whether any signal predicts direction better than chance. If none does, there is nothing to trade.

**Decision points and outcomes**

| | Intraday | Up to 3 days |
|---|---|---|
| Decision time | 11:00 New York, regular hours | 16:00 NYSE close (day = close to close, as in v2) |
| "The move so far" | 11:00 price − 09:30 open | today's close − yesterday's close |
| Outcome | 11:00 price → 15:55 price, signed by the move-so-far direction, in RTH ATR(14) | close → close h days later, h = min(3, trading days left in the week), signed by today's direction, in daily ATR(14). Friday closes are skipped (no weekend holds). |
| Positive outcome means | continuation (follow wins) | continuation |

Days where the move so far is under 0.1 ATR are skipped (no direction to follow or fade).

**Six signals, all known at the decision time**

| # | Signal | Intraday (by 11:00) | Up to 3 days (at the close) |
|---|---|---|---|
| 1 | Range used | (high − low since 09:30) ÷ ATR | today's (high − low) ÷ ATR |
| 2 | Location | where 11:00 price sits in the morning's range, 0 = at the extreme against the move, 1 = at the extreme with it | where the close sits in today's range, same orientation |
| 3 | Efficiency (time at price) | net move ÷ sum of absolute 5-minute moves, 09:30–11:00 (1 = straight line, near 0 = choppy) | the same on hourly bars over the day |
| 4 | With the bigger trend | +1 if the move's direction matches price vs its 20-day average close, else −1 | same |
| 5 | Volatility regime | ATR(5) ÷ ATR(60) through yesterday | same, through today |
| 6 | Relative volume | volume 09:30–11:00 ÷ its 20-day average for the same window | today's volume ÷ its 20-day average |

**Test**

- Discovery: 2022-03 to 2024-12. Confirmation: 2025-01 to 2026-03-31, looked at once. The holdout stays sealed.
- For each signal, split the days into five equal groups (quintiles; two groups for signal 4) using cut-offs set on the discovery period only. Report the average outcome and the share of continuation days per group.
- A signal **qualifies** only if, in discovery, the top-minus-bottom group difference has |t| ≥ 2.5 (stricter than 2 because 12 tests are run), **and** in confirmation the difference has the same sign and |t| ≥ 1.5.
- Also reported: everything split by up and down moves, because ES rose strongly in 2023–25 and "continuation" of up moves may just be that drift.
- Secondary (intraday only): a **trend day** is one with RTH range ≥ 1 ATR that closes in the top or bottom 20% of its range. Report its base rate and how often it occurs in each signal group.

**What happens next**

- If no signal qualifies: we can't tell trend days from fade days with these simple statistics, and the follow/fade agent stays parked.
- If one or two qualify: pre-register a v3 agent that follows when the signal says "trend" and fades when it says "range", tested walk-forward with costs as before.

## Step 3 result

**No signal qualifies, at either horizon.** None of the six reached |t| ≥ 2.5 in discovery; the largest was 1.39. With these simple statistics we cannot tell, at 11:00 or at the close, whether a move will continue or reverse better than chance.

Outcome = move after the decision point, in the direction of the move so far, in ATR. Positive = continuation.

**Baseline (no signal)**

| | Discovery 2022-03 to 2024-12 | Confirmation 2025 to Mar 2026 |
|---|---|---|
| Intraday, 11:00 → 15:55 | +0.008 ATR, 53.3% continue, n = 518, t = 0.3 | +0.051 ATR, 56.3% continue, n = 229, t = 1.6 |
| Up to 3 days, close → close | −0.060 ATR, 48.0% continue, n = 446, t = −1.1 | −0.104 ATR, 44.9% continue, n = 216, t = −1.3 |

Intraday leans slightly toward continuation, and over 1–3 days slightly toward reversal. Neither is significant, but both match what v1 and v2 lost money on.

**Top-minus-bottom group difference (t-stat)**

| Signal | Intraday disc. | Intraday conf. | 3-day disc. | 3-day conf. |
|---|---|---|---|---|
| Range used | −0.93 | +0.93 | +0.61 | −0.95 |
| Location in range | +0.09 | −0.23 | +0.13 | −0.67 |
| Efficiency | +0.44 | −0.62 | +0.88 | +1.04 |
| With the 20-day trend | −0.03 | +0.65 | +1.39 | +0.38 |
| Volatility regime | −1.16 | +1.01 | +1.34 | −1.61 |
| Relative volume | −0.19 | +0.13 | −0.06 | +0.08 |

Most signals flip sign between the two periods, which is what noise looks like.

**What did show up (but doesn't answer the question)**

- Signals predict **how big** the day gets, not **which way**. Intraday trend days (range ≥ 1 ATR, close in the top or bottom 20%) happened on 23% of discovery days. They rose to 39% when the morning had already used more than 0.72 ATR, and to 33% when morning volume was in the top fifth. The confirmation period showed the same (36% and 37%). That is volatility clustering again: big mornings lead to big days. But the direction of the afternoon was no more predictable on those days.
- Over 3 days, moves in the direction of the 20-day trend reversed less than moves against it (−0.00 vs −0.16 ATR in discovery, −0.08 vs −0.15 in confirmation). The sign held in both periods, but the t-stats (1.39, 0.38) are far below the bar.

**Decision rule outcome:** per the pre-registration, the follow/fade agent stays parked. These six signals cannot tell the two kinds of day apart.
