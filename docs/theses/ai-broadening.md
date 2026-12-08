# AI broadening (retired)

- **Stage:** retired, 2026-11-27. Failed its baseline.
- **Tested:** 2026-11-26 and 2026-11-27, on Yahoo Finance daily data, 2015 to 25 Nov 2026.
- **Code and output:** [research/ai-broadening/](../../research/ai-broadening/)
- **Migrated from:** the Claude Doc [AI broadening theory: what the data says](https://claude.ai/artifact/9JTtqbfY6egYGWfL4Q1N4o).
- **Why keep it:** it is the project's first worked example of a thesis killed by its own test. The observation was right; the signal was not.

**One-line verdict:** the rotation out of tech was real when tested, but the bellwether signal (KO up while NVDA breaks down) did not predict further broadening. Over 20 and 60 days it was no better than a random day.

This study was run before the fund rulebook existed, so the fields below were filled in afterwards. In particular, the kill criteria were not written down before the test, and the study does not meet Rule 1 (it has no volatility condition or trade rule in σ). Both are reasons it could never have gone past the idea stage as written.

## 1. Name and idea

An influencer's claim: the AI trade is broadening out of mega-cap tech. Tech (QQQ) keeps getting hit whatever the headline, and a tell is Coca-Cola rising on days NVDA breaks down.

## 2. Hypothesis

Three claims, tested separately:

1. The market is broadening now: equal-weight, defensive and small-cap indices are outperforming QQQ by an unusual amount.
2. QQQ is getting hit and not recovering: large down days are made back less often than before.
3. **The tradeable claim:** when NVDA falls 2σ or more and KO closes up on the same day, staples and equal-weight go on to outperform QQQ over the next 5, 20 and 60 trading days, more often than after a random day.

A refined version (3b) was added after Marc's comment that the point is a *regime* of KO and NVDA moving opposite, not single days: when the rolling NVDA–KO correlation turns negative, broadening follows.

## 3. Volatility condition

σ is the 20-day standard deviation of daily log returns, known as of the prior day. An NVDA "break" is a daily return of −2σ or worse. There is no volatility condition on the trade itself, which does not meet Rule 1.

## 4. Trade rule

None was defined. The study measured forward changes in ratios (RSP/QQQ, XLP/QQQ) and in QQQ, entering at the event close and, more realistically, one day later.

## 5. Data

- Yahoo Finance adjusted daily closes for SPY, RSP, QQQ, DIA, IWM, XLP, XLU, NVDA, KO, 2015 to 25 Nov 2026.
- No intraday data, no costs.
- Yahoo blocked its earnings calendar, so FOMC and NVDA earnings dates were entered by hand (2026 NVDA dates inferred from volume spikes). CPI days are not included.
- Breadth (share of S&P stocks above their 50-day average) was skipped: it needs survivorship-free constituent data.
- **Gap:** the download script was not saved. `study.py` and `regime.py` read a pickled DataFrame of closes passed on the command line, which is not in the repo. See the study README.

## 6. Baseline

The same forward measure on all days (unconditional mean), a bootstrap of random dates with the same number of events, and a control group: NVDA broke 2σ and KO did **not** rise (40 events).

## 11. Kill criteria

Not written in advance (see above). Applied after the fact: no better than random days at 20 and 60 days, out of sample or in any sub-period, ends the thesis.

## 7. Results

**Claim 1, broadening now: true at the time.** 20-day and 60-day changes in each ratio, with the percentile of that change since 2015:

| Ratio | 20-day change | Percentile | 60-day change | Percentile |
|---|---|---|---|---|
| RSP/SPY (equal vs cap weight) | +6.7% | 99.7 | +5.4% | 98.4 |
| DIA/QQQ | +9.1% | 98.8 | +6.1% | 89.8 |
| IWM/QQQ (small caps) | +9.0% | 98.6 | +3.4% | 82.5 |
| XLP/QQQ (staples) | +19.6% | 99.8 | +19.5% | 99.2 |
| XLU/QQQ (utilities) | +16.1% | 99.6 | +14.1% | 94.1 |

The 60-day QQQ–XLP correlation was −0.22 against a median of +0.41 since 2015 (6th percentile). Caveat: most of the ratio move came from QQQ falling (16.6% off its 2026 high), not from the rest of the market rallying. It looked like a defensive rotation in a falling market, not healthy broadening.

**Claim 2, Qs not recovering: a weak yes, on 6 data points.**

| | Last 63 days | Prior 2 years |
|---|---|---|
| QQQ down days of 2σ or more | 6 | 17 |
| Loss made back within 5 days | 2 of 6 (33%) | 5 of 17 (29%) |
| Loss made back within 10 days | 2 of 6 (33%) | 9 of 17 (53%) |
| Share of down days | 52% | 44% |
| Annualised volatility | 30.5% | 21.8% |
| Mean daily return | −0.20% | +0.09% |

2 of 6 is consistent with true rates from roughly 4% to 78%. Six events cannot separate a regime change from bad luck.

**Claim 3, KO up while NVDA breaks: fails.** 52 raw event days merge into 43 separate events once days within 10 sessions are treated as one. Entry one day after the event (42 events with forward data; 41 at 60 days):

| Measure | Horizon | Event mean | 95% CI | Hit rate | All days | Control (KO not up) | p vs random |
|---|---|---|---|---|---|---|---|
| XLP/QQQ | 5d | −1.14% | −1.96 to −0.32 | 31% | −0.16% | −0.41% | 0.02 |
| XLP/QQQ | 20d | −1.25% | −2.77 to +0.30 | 36% | −0.70% | −1.70% | 0.47 |
| XLP/QQQ | 60d | −2.66% | −5.51 to +0.21 | 32% | −2.29% | −3.98% | 0.77 |
| RSP/QQQ | 5d | −0.55% | −1.11 to +0.02 | 31% | −0.12% | −0.52% | 0.14 |
| RSP/QQQ | 20d | −0.18% | −1.09 to +0.75 | 38% | −0.50% | −0.92% | 0.57 |
| RSP/QQQ | 60d | −2.00% | −3.81 to −0.18 | 34% | −1.66% | −1.75% | 0.72 |
| QQQ | 5d | +1.28% | +0.51 to +2.01 | 71% | +0.32% | +0.70% | 0.03 |

- At 5 days, staples *lagged* QQQ: the opposite of the theory. The signal marked a short-term tech oversold point and QQQ bounced.
- At 20 and 60 days, no edge: confidence intervals straddle the baseline.
- KO adds nothing: when NVDA broke and KO fell instead, the results were similar or more rotation-friendly.
- The 5-day QQQ bounce held in each sub-period (2015–19: 16 events, 2020–22: 6, 2023–26: 20). No sub-period showed sustained broadening.
- 12 combinations of measure, horizon and entry timing were run, so a single p of 0.02 should be discounted. The 5-day reversal is a hypothesis to test, not a finding.

**Claim 3b, the regime version: real decoupling, no predictive value.**

- The 60-day NVDA–KO correlation was −0.32, in the bottom 10% since 2015 (median +0.05: normally unrelated rather than moving together). It had been negative every month since June 2026.
- Entries where the 20-day correlation first dropped below −0.2 after at least 20 days above: 29 since 2015. Over the next 20 days XLP/QQQ moved −2.0% on average (hit rate 28%) against −0.7% on all days (p = 0.15). Over 60 days, −2.2% against −2.3%. A −0.3 cut-off gave the same picture (26 entries). The 60-day correlation version had only 4 entries, too few to test.
- 2026 shows the problem: the correlation crossed below −0.3 on 15 June, and staples then *fell* against QQQ for four months before the October rotation began. It told you nothing about timing.

**This year already had a false start:** staples beat QQQ by 17% from January to mid-February 2026, then gave it all back by May.

## 8. Out-of-sample validation

Not done separately. The sub-period split (2015–19, 2020–22, 2023–26) was the only robustness check, and none of the periods supported the thesis.

## 9. Costs and slippage

Not modelled. Irrelevant here, since the gross result already failed.

## 10. Risk fit

Not applicable; no trade rule.

## 12. Variations log

- Event entry at the event close and one day later (lag 0 and lag 1).
- Forward horizons of 5, 20 and 60 days on RSP/QQQ, XLP/QQQ and QQQ, each at both entry timings: 18 combinations in `study.py` (12 on the two ratios alone, which is the count the original write-up used).
- Control group: NVDA break with KO not up.
- Regime version: 20-day and 60-day NVDA–KO correlation, cut-offs −0.2 and −0.3, forward 20 and 60 days on XLP/QQQ and RSP/QQQ.

## What would have changed the verdict

- RSP making new all-time highs while QQQ stabilises: real broadening, not a defensive rotation.
- The rotation lasting past roughly 3 months (the Feb 2026 episode lasted about 6 weeks).
- A survivorship-free breadth measure confirming it.

## Failure modes and limits

- Yahoo adjusted closes only; no intraday data, no costs.
- NVDA was extremely volatile in November 2026 (−14% on 20 Nov, +31% on 23 Nov). Dropping November's event does not change the 5-day result (−1.14%).
- Overlapping 60-day windows make the long-horizon results less independent than the event count suggests.
- The news-day dates were typed in by hand and are not verified.

## Lessons for the fund

- An observation being true today ("the rotation is real") says nothing about whether it predicts anything. Test the signal against random days.
- Use a control group: here it showed KO carried no information beyond "NVDA had a bad day".
- Count the variations tried and discount the best p-value accordingly.
- Write the kill criteria before running the test. This study didn't, and the template now requires it.
