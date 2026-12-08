# Market construction (open, idea stage)

- **Stage:** idea, still being discussed. **Waiting on Marc's answers** to the four questions below before any test is designed.
- **Started:** 2026-11-27, from Marc's prompt in the project thread "Develop market construction thesis".
- **Related:** [volatility thesis](volatility-range.md) (supplies the expected range), [AI broadening](ai-broadening.md) (a first, failed look at narrow-vs-broad markets).

Nothing here has been tested.

## Marc's starting idea

- For most trading sessions or weeks we can estimate the length of a bar (its expected range).
- We can look at whether the market is broadening or narrowing.
- Are the leaders or the average stock performing better?
- Breadth versus narrowness.
- Aim: understand market construction, pick a couple of construction features, and combine them with the expected bar size to know what to do and when.

## Proposed framing (from the discussion so far)

**Size of the bar versus shape of the bar.** Forecasting how big a bar will be works reasonably well, because volatility clusters. Forecasting direction mostly doesn't. So use market construction to predict the bar's **shape**, not its direction: will price use its expected range in one direction (expansion, so follow) or rotate back and forth inside it (mean reversion, so fade)?

**Layer 1: expected range (the bar's length).** Candidates, each explainable in one line:

- Recent average true range, or an exponentially weighted average of daily ranges.
- VIX ÷ √252 as the market's own forecast of the daily move (VXN for NQ, RVX for RTY).
- Weekly bar: the same idea scaled by √5.

First check: calibration. Does the forecast match realised ranges, and how often does a day blow through it? (Partly done for ES daily ranges; see the [volatility thesis](volatility-range.md).)

**Layer 2: construction features (pick 2 or 3, not 10).**

- **Leaders versus average:** RSP/SPY trend. A futures-native version is NQ vs ES and RTY vs ES, which can actually be traded.
- **Breadth:** share of stocks above their 50-day average, advance/decline line.
- **Correlation and dispersion:** index variance ≈ average stock variance × average correlation. When correlation is low and dispersion high, single names move a lot but cancel out, so the index range is compressed and tends to rotate (fade). When correlation is high, everything moves together and index bars tend to run (follow).

**Layer 3: decision table.** Expected range (low, normal, high) × construction state (broad or narrow, correlation high or low) → fade, follow or stand aside. Intraday add-on: once a session has used a large share of its expected range, does it extend or reverse, and does construction change that answer? Cut-offs would be quantiles validated out of sample, not fixed numbers.

**Possible first test (not agreed yet).** On ES daily: check range-forecast calibration, then test whether correlation or the RSP/SPY trend shifts the trend-versus-rotate ratio of the day, |close − open| ÷ (high − low). Write it into the [thesis template](../thesis-template.md) with kill criteria before running anything.

## Scepticism up front

- Construction regimes move slowly. Ten years may hold only a handful of independent "narrow" episodes; the AI broadening test showed how thin 43 events is. Day-level outcomes help, but days inside one regime aren't independent.
- A 3×2 table with several features and thresholds is a multiple-testing trap. Fix the features and the outcome measure before looking.
- Breadth built from today's index members carries survivorship bias. Every feature must use only prior-close data.
- Note on the rulebook: Marc decided a correlation regime is not itself a fund rule. Here correlation is used as a feature inside a thesis that still has a volatility condition (the expected range), which fits Rule 1. Worth confirming with Marc.

## Open questions for Marc

1. Which instrument comes first: ES, NQ, or the NQ-vs-ES spread?
2. Which bar: daily, weekly, or intraday sessions? Intraday needs better data than Yahoo (Databento is already in use for futures).
3. Is "what to do" only fade or follow, or does it also cover sizing and sitting out?
4. Is there a gut-feel rule Marc already trades, such as "narrow market + big expected range = don't fade"? Testing his intuition is better than inventing one.
