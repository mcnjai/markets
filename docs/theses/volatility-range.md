# A Simple Volatility-Based Trading Thesis

- **Status:** idea. Nothing here has been tested yet, apart from the range-forecast calibration noted below.
- **Written:** 2026-11-24, with Marc. Migrated from the Claude Doc [A Simple Volatility-Based Trading Thesis](https://claude.ai/artifact/MUfkZCudp4K7U6pteqRQMf) on 2026-12-08.
- **Related:** [fund rulebook](../fund-rulebook.md) (Rule 1 comes from this thesis), [backtesting platform](../../platform/README.md).

> **First evidence (2026-11-24, fund-platform on Marc's Mac, ES 2010–26, 4,110 CME sessions).** Range forecasts are unbiased on average but noisy day to day. Actual ÷ forecast range: 14-day average range mean 1.02 (median 0.92, within ±20% on 36% of days); ATR(14) 1.01 (0.90, 34%); Parkinson 0.98 (0.86, 32%). Most days come in slightly under forecast, so 80% and 100% range touches will happen less often than a naive reading suggests. The range-exhaustion tests in Pillar 2 have **not** been run yet.

## Summary

**Thesis:** volatility is the most forecastable thing about a market. If we forecast it reasonably well, we can turn it into an expected daily range, and then decide each day whether price is more likely to stay inside that range (fade the edges) or break out of it (follow the move). Cross-asset relationships, time spent at price, and volume profile are secondary filters that help pick the regime and the levels.

Everything here rests on a small set of statistics you can compute in a spreadsheet and explain in a sentence: standard deviation, ATR, z-scores, ratios, correlation, autocorrelation and histograms.

**What this thesis does not claim:** it does not claim the strategy makes money. Predicting volatility is well supported by decades of research. Turning that prediction into a profitable directional trade is a separate hypothesis that has to survive testing, costs and out-of-sample data. Each pillar below is written as a hypothesis to test, not a fact.

## Core premise: why volatility can be forecast

Returns are close to unpredictable, but the *size* of returns is not. Three well-documented facts make volatility forecastable:

- **It clusters.** Big moves follow big moves and quiet days follow quiet days. Statistically, the autocorrelation of absolute or squared returns is positive and decays slowly over many days, even when the autocorrelation of returns themselves is near zero.
- **It persists.** Today's volatility is the best single predictor of tomorrow's. A 20-day rolling volatility explains a large share of next week's volatility.
- **It mean-reverts.** Very high and very low volatility both drift back toward a long-run average. That pull is what lets us forecast further out than one day.

In equity indices there is also a *leverage effect*: volatility tends to rise more after down moves than after up moves of the same size.

**Limits we accept up front:**

| Limit | What it means for us |
|---|---|
| Jumps and regime breaks | Earnings, central bank decisions, geopolitical shocks and liquidity events move price far beyond any forecast. Models adapt only after the fact. |
| Forecasts decay with horizon | Tomorrow's volatility is forecast well; next month's converges to the long-run average and carries less information. |
| Predictable is not profitable | Knowing the size of a move does not tell you its direction. The edge has to come from how the forecast is used. |
| Volatility is never observed | We only see estimates (rolling std, realized vol, implied vol). Each is noisy and they disagree, so every test compares a forecast with a noisy proxy. |

## Pillar 1: Forecast volatility

**Hypothesis:** a simple forecast of tomorrow's volatility beats a naive guess, and a blend of two or three simple forecasts beats any one of them.

**The statistics, simplest first:**

| Estimator | How it is computed | Why use it |
|---|---|---|
| Rolling volatility | Standard deviation of the last N daily log returns (N = 10, 20, 60) | The baseline everyone understands |
| EWMA volatility | Weighted average of squared returns, recent days weighted more (decay around 0.94) | Reacts faster than a flat window |
| ATR | Average of the true range (high to low, including any gap from yesterday's close) over 14 days | Measured in price units, uses intraday highs and lows |
| Range-based vol (Parkinson) | Built from log(high / low) each day | Uses more of each day's information than close-to-close |
| HAR-RV | Regress tomorrow's realized vol on yesterday's, last week's average and last month's average | Captures persistence and mean reversion with three plain coefficients |
| GARCH(1,1) | Tomorrow's variance = long-run level + weight on yesterday's squared return + weight on yesterday's variance | The standard model; the weights read directly as "shock" and "memory" |
| Implied vol | From option prices (for example VIX, or at-the-money implied vol on the asset) | The market's own forward-looking forecast |

HAR-RV is the one to explain to anyone: it says "tomorrow looks like a mix of yesterday, last week and last month."

**How to test it:**

1. Pick the proxy for "true" volatility you will grade against, ideally realized volatility from intraday returns, otherwise a range-based estimate.
2. Benchmarks: yesterday's absolute return and the 20-day rolling volatility.
3. Compare forecast errors out of sample with a loss that suits volatility (QLIKE, or mean squared error on variance).
4. Run a Mincer-Zarnowitz check: regress realized on forecast. A good forecast has an intercept near 0 and a slope near 1.
5. Check stability: re-estimate on rolling windows and see whether the coefficients wander.

**Risks and failure modes:**

- Every forecast lags a regime break. The first day of a shock is always a miss.
- Implied vol usually sits above realized vol (the variance risk premium), so it is biased as a forecast and needs scaling.
- Over-fitting: more lags, more models and more parameters will always look better in sample.
- Data quality: bad ticks in high and low prices corrupt ATR and range estimators.

## Pillar 2: Turn the forecast into an expected daily range

**Hypothesis:** a volatility forecast, converted into price units, gives a range that the asset respects on most days, and the share of that range already used tells us something about the rest of the day.

**The statistics:**

- Daily vol from annual vol: daily σ = annual σ / √252. An annual vol of 16% is about 1% a day.
- Expected move in price: σ_price = price × daily σ. At a price of 5,000 and 1% daily vol, one σ is 50 points, so the ±1σ band is 4,950 to 5,050 around the reference price.
- If returns were normal, the close would land inside ±1σ about 68% of days and inside ±2σ about 95% of days. Real returns have fat tails, so expect more days outside ±2σ than 5%.
- Under a simple random-walk model, the average high-to-low range is about 1.6σ and the average absolute close-to-open move is about 0.8σ. These are starting points; calibrate the real ratios on your own asset.
- **Range used:** (today's high − today's low) / expected range. A reading of 0.3 at midday means the day is quiet relative to forecast; 1.2 means it has already overshot.
- ATR gives a cross-check in price units that needs no model.

**How to test it:**

1. Calibration: over a few years, count how often the close lands inside ±1σ and ±2σ of the forecast band. Compare with 68% and 95%.
2. Range calibration: plot actual high-to-low divided by forecast σ. Its average and spread become your real "range multiplier".
3. Conditional behaviour: bucket days by "range used" at a fixed time (say halfway through the session) and measure what happens over the remaining hours. This is the bridge to Pillar 3.
4. Choose the reference point once and keep it: prior close, today's open, or the overnight midpoint each give different bands.

**Range-exhaustion tests (the core of the trade idea):** knowing how far a move has already gone does not give direction, but it can shift the odds and make risk lopsided. Once price has used most of its expected range, a further push is still possible, yet a stall or pullback becomes more likely, and the opposite trade gets a tight, natural stop just beyond the range edge. These tests check whether that is true for your asset:

1. **Touch test:** on days price touches 80% and 100% of the expected range from the reference (either direction), how often does it close back inside the 80% mark? How often does it go on to 120% or 150%?
2. **Excursion test:** after each touch, measure the largest pullback toward the reference and the largest further extension, both in σ units. The ratio of the typical pullback to the typical extension is the asymmetry you would trade.
3. **Stop test:** simulate a fade at the 100% touch with a stop at, say, 120% of the range. Record how often the stop is hit, the average win against the average loss, and the result after costs.
4. **Regime split:** repeat all three on normal days and on trend or news days separately (scheduled events, an opening gap over 1σ, a vol ratio above about 1.3). Trend and news days are where ranges break, so the edge, if any, should live in the filtered days.

**Risks and failure modes:**

- A good band on average can still be badly wrong on event days. Mark scheduled events (data releases, earnings, central bank days) and test them separately.
- Overnight gaps make the open a poor anchor in some markets.
- Intraday volatility has a pattern (busy open and close, quiet middle), so "range used" at 11:00 means something different from the same reading at 15:00.

## Pillar 3: Choose between mean reversion and expansion

**Hypothesis:** two simple readings decide the trade. When volatility is already stretched and price sits at the edge of its expected range, moves tend to fade (mean reversion). When volatility is compressed and price breaks out of its range, moves tend to extend (expansion). The thesis is that these conditional outcomes differ enough from the unconditional ones to matter after costs.

**The statistics:**

- **Price z-score:** z = (price − reference) / σ_price, where the reference is the prior close, the open or a moving average, and σ_price comes from Pillar 2. A z of +1.8 means price is 1.8 expected moves above the reference.
- **Volatility ratio:** short-term vol / long-term vol, for example 5-day / 60-day. Below about 0.7 means compressed; above about 1.3 means expanded. These cut-offs are placeholders to be set from your own data.
- **Range used** from Pillar 2.
- **Return autocorrelation** at the horizon you trade (lag-1 of daily returns, or of 30-minute returns). Negative autocorrelation supports mean reversion; positive supports momentum. A variance ratio (variance of k-day returns divided by k times the variance of 1-day returns) shows the same thing: below 1 leans to reversion, above 1 to trend.

**Regime grid** (cut-offs are placeholders to be set from data):

| Volatility ratio (5-day / 60-day) | Price inside ±1σ of the reference | Price at or beyond ±1.5σ |
|---|---|---|
| **Expanded** (above 1.3) | Stand aside or size down: wide bands, price mid-range, little edge either way | **Mean reversion:** fade the stretch back to the reference; hard stop at a set σ |
| **Compressed** (below 0.7) | Wait for the break: coiled market, expansion likely, direction not yet known | **Expansion:** follow the breakout; confirm with rising relative volume |

Only two of the four cells are trades; the other two are reasons to wait. The cut-offs shown are placeholders to set from your own data.

**How to test it:**

1. Split history into the four cells of the grid below using only information available at the time.
2. For each cell, measure the forward return over a fixed horizon (rest of the day, next day) in σ units, plus the hit rate and the average win and loss.
3. Compare each cell against the unconditional baseline. An edge is a difference that is stable across years and sub-periods, not one good stretch.
4. Count how many days fall into each cell. A strong effect on 40 days is weak evidence.

**Risks and failure modes:**

- Mean reversion trades lose big when a regime break turns a stretch into a trend: many small wins, then one large loss. Size and stops have to be planned for that tail.
- Breakout trades suffer from false breaks and slippage at the exact levels everyone watches.
- The cut-offs (z of 1.5 or 2, vol ratio of 0.7 or 0.8) are easy to over-fit. Pick round numbers, then check that nearby values give similar results.

## Pillar 4: Use cross-asset correlation, covariance and autocorrelation

**Hypothesis:** related assets carry information about each other's risk, and sometimes about each other's next move. Correlation and covariance are most useful for sizing and hedging; lead-lag effects, if any, are a smaller and less reliable source of signal.

**The statistics:**

- **Rolling correlation** (for example 60-day) between the asset and its neighbours: index vs sector, equity index vs bonds, a currency vs its main cross, oil vs energy stocks.
- **Covariance** and portfolio volatility: for two positions with weights w1 and w2, portfolio variance = w1²σ1² + w2²σ2² + 2·w1·w2·ρ·σ1·σ2. This is how you size so that each trade risks a similar amount and two "different" trades are not secretly the same bet.
- **Volatility spillover:** correlation between one asset's volatility and another's next-day volatility (for example, an implied vol index rising before the underlying realizes it).
- **Cross-autocorrelation (lead-lag):** correlation between asset A's return today and asset B's return tomorrow, or at intraday lags.
- **Correlation z-score:** how far today's rolling correlation is from its own long-run average. A break in a normally stable relationship is a warning sign or a relative-value setup.

**How to test it:**

1. Sizing: compare a portfolio sized by covariance with one sized equally. Measure how stable realized risk is, not just returns.
2. Lead-lag: test cross-correlations out of sample, at the frequency you can actually trade, and correct for testing many pairs and lags at once.
3. Spillover: add the related asset's vol (or implied vol) to the HAR-RV regression in Pillar 1 and check whether forecast errors fall out of sample.

**Risks and failure modes:**

- Correlations are unstable and tend to jump toward 1 in a crisis, exactly when diversification is needed.
- Correlation between price levels is often spurious; always work with returns.
- Testing many pairs and lags guarantees that some look significant by chance.
- Lead-lag effects in liquid markets are usually small, short-lived or already traded away by faster participants.

## Pillar 5: Measure time spent at price (range occupancy)

**Hypothesis:** price levels where the market has spent a lot of time act as areas of acceptance that price tends to revisit and slow down in, while levels it passed through quickly tend to be crossed quickly again.

**The statistics:**

- **Occupancy histogram:** split the recent price range into bins (for example 0.25σ wide, so the bin size scales with volatility). Count how many bars (say 30-minute bars over the last 5 or 20 sessions) touched each bin. This is the idea behind a market profile, built from nothing more than a histogram.
- **Point of most time:** the bin with the highest count.
- **Value area:** the narrowest band of bins that holds about 70% of the time. Its edges are candidate levels for Pillar 3.
- **Occupancy rank** of the current price: is it in a high-time zone or a low-time zone?
- **Time inside today's expected range:** the share of bars so far that sit inside ±1σ. A high share supports a range day; a falling share supports expansion.

**How to test it:**

1. Revisit test: for each day, record whether price returns to yesterday's point of most time within N bars. Compare with how often it returns to a random level the same distance away.
2. Speed test: compare how fast price moves through low-occupancy bins versus high-occupancy bins, measured in σ per hour.
3. Edge test: when price reaches a value-area edge, compare the next move with the Pillar 3 baseline. Does adding occupancy improve the fade or breakout result?

**Risks and failure modes:**

- Results depend on choices: bar size, bin width and look-back window. Fix them before testing, then check nearby values.
- "Price returns to where it spent time" can be partly mechanical: high-occupancy levels are often near the middle of the recent range, so any mean-reverting series revisits them. The random-level baseline is there to catch this.
- It is easy to tell a story after the fact about why a level held. Only count rules written down in advance.

## Pillar 6 (optional): Add volume profile

**Hypothesis:** weighting the Pillar 5 histogram by traded volume instead of time sharpens the levels, because volume shows where business was actually done. Treat it as optional until it shows a clear improvement over the time-based version.

**The statistics:**

- **Volume profile:** the same price bins, filled with total volume traded in each bin.
- **Point of control (POC):** the bin with the most volume.
- **Volume value area:** the band holding about 70% of volume.
- **High-volume and low-volume nodes:** local peaks and gaps in the profile. The hypothesis is that high-volume nodes slow price down and low-volume nodes let it travel.
- **Relative volume:** today's volume so far divided by the average for the same time of day. High relative volume on a break out of the range supports expansion; a break on thin volume is more suspect.

**How to test it:**

1. Run the Pillar 5 tests again with volume weighting.
2. Keep volume profile only if it beats the time-based version out of sample. If it does not, drop it and keep the system simpler.
3. Test relative volume as a filter on Pillar 3 breakouts: compare breakouts with high and low relative volume.

**Risks and failure modes:**

- Data: spot FX and many OTC markets have no consolidated volume; tick counts or futures volume are proxies. Equities split volume across many venues.
- Volume clusters around the open, the close, roll dates and index rebalances, which distorts the profile unless you normalise by time of day.
- Volume profile and time-at-price often point to the same levels, so adding both may add complexity without adding information.

## How the pieces fit: a daily routine

The pillars run in a fixed order each day, and each step uses only what is known at that moment.

1. **Before the open:** update the volatility forecasts (rolling, EWMA, HAR-RV, implied) and blend them into one daily σ. Note any scheduled events.
2. **Set the range:** convert σ into the ±1σ and ±2σ bands and the expected high-to-low range around the chosen reference.
3. **Read the regime:** compute the volatility ratio and recent return autocorrelation. Decide whether today leans to reversion, expansion or neither.
4. **Mark the levels:** the value-area edges and point of most time (Pillar 5), plus the POC and low-volume gaps if you use volume (Pillar 6).
5. **During the session:** track z-score, range used and relative volume. Act only when price, regime and levels line up with a rule written in advance.
6. **Size the trade:** risk a fixed fraction of capital per trade, scaled by σ, and check covariance against open positions (Pillar 4).
7. **After the close:** log the forecast, the actual range, the cell of the grid and the outcome. This log is the data the whole thesis is tested on.

## Testing plan and honest weak spots

The thesis is only as good as the test it survives. The rules below keep the test honest.

**Testing rules:**

- Write every rule and parameter down before looking at results.
- Split the data: build on one period, then test once on a later period you have not touched. Walk forward (re-fit on a rolling window, test on the next block) instead of fitting once on all history.
- Always compare against a baseline: the same trades with random timing, or the unconditional average.
- Include realistic costs: commissions, spread, slippage at obvious levels, and financing for held positions.
- Count trades. Fewer than a few hundred trades per rule is thin evidence.
- Keep a list of every variation you tried. If you tried 50, expect a couple to look good by luck.
- Report risk, not just return: worst drawdown, worst day, and how results change by year and by volatility regime.

**Where the thesis is weakest:**

| Weak spot | Why it matters | What we do about it |
|---|---|---|
| Volatility forecasts don't give direction on their own | Pillars 1 and 2 tell us how far, not which way. The edge we look for is asymmetric risk: once most of the expected range is used, the odds of a further push versus a pullback shift, and the opposite trade gets a tight stop just beyond the range edge. Trend and news days break the range, so this only holds behind a regime filter. | Run the range-exhaustion tests in Pillar 2 first, split by regime. If touches of 80% and 100% of the range show no asymmetry after costs, the thesis fails as a trading strategy. |
| Mean reversion has a fat left tail | Fading stretched moves wins often and loses rarely but heavily, especially on regime breaks. | Hard stops at a fixed σ distance, smaller size on event days, a stand-aside rule when vol is very high. |
| Market profile ideas are popular but loosely tested | Much of the time-at-price and volume-profile literature is practitioner lore, not peer-reviewed. | Treat Pillars 5 and 6 as filters to prove, with a random-level baseline. Drop them if they add nothing. |
| Many knobs | Look-backs, cut-offs, bin sizes and blend weights multiply into thousands of combinations. | Round numbers, few parameters, and a check that nearby values give similar results. |
| Regimes change | A rule that worked in 2015 to 2019 may not work after. | Walk-forward testing and a written rule for when to switch a strategy off. |
| Costs eat small edges | Intraday edges of a few basis points can disappear after spread and slippage. | Model costs conservatively and prefer the most liquid instruments. |

## Glossary of the statistics

| Statistic | Plain-language meaning | Used in |
|---|---|---|
| Log return | ln(today's price / yesterday's price); close to the percentage change | All pillars |
| Standard deviation (σ) | The typical size of a move around the average | 1, 2, 3 |
| Rolling / EWMA volatility | σ over a recent window, flat or weighted to recent days | 1 |
| Realized volatility | σ built from intraday returns, the best available proxy for "true" vol | 1 |
| Implied volatility | The vol that option prices imply for the future | 1, 4 |
| ATR | Average true range: the typical daily high-to-low move, gaps included, in price units | 1, 2 |
| Expected daily range | Forecast σ converted into price, for example ±1σ around the prior close | 2, 3 |
| Z-score | How many σ a value is from its reference: (value − reference) / σ | 3, 4 |
| Volatility ratio | Short-term vol divided by long-term vol; below 1 is compressed, above 1 is expanded | 3 |
| Autocorrelation | Correlation of a series with its own past; for returns, a hint of reversion (negative) or momentum (positive) | Premise, 3 |
| Variance ratio | Variance of k-day returns divided by k times the 1-day variance; below 1 leans to reversion | 3 |
| Correlation (ρ) | How closely two assets' returns move together, from −1 to +1 | 4 |
| Covariance | Correlation times both volatilities; the input for portfolio risk | 4 |
| Cross-correlation | Correlation of one asset's return with another's at a later time (lead-lag) | 4 |
| Occupancy histogram | Count of bars spent at each price level | 5 |
| Value area | The band holding about 70% of time (or volume) | 5, 6 |
| Point of control | The single price bin with the most volume | 6 |
| Relative volume | Volume so far versus the average for the same time of day | 6 |

