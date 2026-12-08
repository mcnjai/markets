# Fund Rulebook

- **Status:** draft agreed with Marc on 2026-11-27. Migrated from the Claude Doc [Fund Rulebook and Thesis Template](https://claude.ai/artifact/5fft5X7ioA1nD2VAA3Wbgv) on 2026-12-08. A copy also sits in the project Google Drive.
- **Important:** every number in square brackets is an **untested placeholder**, a common starting point and not a result. See [Starting values](#starting-values).
- The thesis template that goes with these rules is in [thesis-template.md](thesis-template.md).

The fund runs on two levels. A handful of fund rules, backed by years of evidence, sit on top and change rarely. Every thesis sits below them and must satisfy all of them before it trades.

**Scope:** a global macro fund trading futures only (rates, FX, equity indices, commodities). We start with futures, the market Marc knows best. Other instruments are added only through the rule-change process.

## How the structure works

```
                      FUND RULES (8)
   volatility-based edge · risk limits · evidence before money
   change rarely: 3 agreeing theses, 12 months live, 1-month cooling-off
            │                      │                      │
            ▼                      ▼                      ▼
  Thesis: range exhaustion   Thesis: vol expansion   Thesis: AI broadening
  fade at 100% of range      follow breakouts after   KO vs NVDA rotation signal
  stage: idea                compression              stage: RETIRED (failed baseline)
            │                stage: idea                      │
            ▼                      │                          ▼
  Trade rules: entry, stop,        ▼                  no trade rules:
  size in σ                 Trade rules: entry,       never passed testing
                            stop, size in σ
```

Authority flows down: a thesis cannot break a fund rule, and a trade cannot break its thesis. Evidence flows up: only results from many theses can change a fund rule. The two volatility theses are examples taken from the [volatility thesis](theses/volatility-range.md); neither has been tested yet.

## The fund rules

Eight rules, in three groups. Rule 1 is the fund's identity; the rest protect capital and keep the research honest.

### Edge rule: what kind of fund we are

| # | Rule | Why we believe it | How a thesis shows it complies |
|---|---|---|---|
| 1 | **Volatility-based.** Every thesis must depend on a stated volatility condition, and express its entries, stops, targets and size in units of forecast volatility (σ) or expected range. | Volatility clustering, persistence and mean reversion are among the most robust facts in finance, seen across asset classes and decades. Direction is far less predictable. | The template's "volatility condition" field is filled, and every level in the trade rule is written in σ or % of expected range, not in points or dollars. |

### Risk rules: how much we can lose

| # | Rule | Why we believe it | How it is checked |
|---|---|---|---|
| 2 | **Size by volatility.** Each trade risks at most [0.5%] of fund capital between entry and stop. Position size = risk budget / (stop distance in σ × σ in price). | Volatility-scaled sizing keeps risk per trade roughly constant as markets calm down or heat up; fixed-size positions take their biggest risk exactly when volatility spikes. | Size is computed from the formula, never chosen by feel. |
| 3 | **Stop before entry.** Every trade has a stop, set in σ or % of range, written before the order goes in. | Most large losses come from positions without a predefined exit. | No stop in the log, no trade. |
| 4 | **Drawdown limit per thesis.** Limits are set in multiples of the thesis's expected annual volatility (σ). From its own peak: review at a [1σ] drawdown, halve size at [1.5σ], stop and go back to review at [2σ]. No new risk on a day that loses more than [0.25σ]. For a thesis run at 10% volatility, that is review at 10%, halve at 15%, stop at 20%. | A good strategy (Sharpe 0.5) still has about a 43% chance of a 2σ drawdown in any 10 years, so fixed-% limits shut down good theses; limits must scale with volatility ([Man Group](https://www.man.com/maninstitute/youre-fired)). Graham Capital used the same ladder in 2011: halve risk at 5%, halve again at 9%, review at 12%, on a 5–7% vol target ([Cliffwater report](https://data.treasury.ri.gov/dataset/96dcb86f-e97e-4b05-8ce2-a40289e477a6/resource/d22acc2e-5a85-4088-8210-1af89615c786/download/graham-cliffwater-investment-due-diligence-reportredacted.pdf)). | Drawdown tracked daily per thesis from its own peak, in σ units. |
| 5 | **Fund drawdown limit.** The same ladder on the whole fund, in multiples of the fund's target volatility: review at [1σ], halve all sizes at [1.5σ], and restore size in steps only as the fund recovers. | Caps the damage when several theses fail together. If the fund must never lose more than a set share of its peak, the best response is to shrink exposure as losses approach that floor ([Grossman and Zhou, 1993](https://ideas.repec.org/a/bla/mathfi/v3y1993i3p241-276.html)). | Tracked daily on the fund equity curve, in σ units. |
| 6 | **Correlation limit between theses.** If two live theses have a rolling [60-day] correlation of daily P&L above [0.6], they share one risk budget. No single risk factor (for example "long equity beta", "long US dollar", "long duration" or "short vol") may carry more than [40%] of fund risk. | Correlations jump toward 1 in a crisis; two theses that look different can be the same bet. | Correlation matrix of thesis P&L reviewed weekly. |

### Process rules: how we decide

| # | Rule | Why we believe it | How it is checked |
|---|---|---|---|
| 7 | **Evidence before money.** A thesis trades real capital only after it passes the template: written rules before testing, out-of-sample validation, costs included, and better than a simple baseline. Whether the evidence is enough is assessed thesis by thesis; there is no fixed minimum for now. | Most backtested ideas fail live because of over-fitting, too few trades and missing costs. | The template is complete and reviewed; the kill criteria are written down. |
| 8 | **Log everything, decide from the log.** Every forecast, trade, stop and outcome is recorded, and reviews use the log, not memory. | Memory remembers the wins and the stories. | Monthly review of each live thesis against its own expectations. |

## How a fund rule is added or changed

Fund rules change slowly and on purpose. A rule is added, changed or removed only when all of these hold:

1. **Several theses point the same way.** At least [3] independent theses, live or fully tested, show the same effect. One good study is a thesis, not a fund rule.
2. **It holds across markets and time.** The effect shows up in more than one asset class or more than one decade of data, and in published research where it exists.
3. **It survived live trading.** At least [12] months of live or paper results agree with the backtests.
4. **It is written as a test.** The rule states what a thesis must show to comply, so compliance can be checked, not argued.
5. **There is a cooling-off period.** A proposed change waits [1] month before it takes effect, and is never made during a drawdown in the thesis that prompted it.

A rule can be tightened faster than it can be loosened: cutting risk takes effect at once; adding risk follows the full process.

## Starting values

The bracketed values above are common starting points, **not tested results**. They depend on fund size, instruments and how much drawdown Marc can live with, and they stay open until real evidence sets them.

| Setting | Starting value | Rule |
|---|---|---|
| Risk per trade, entry to stop | 0.5% of fund capital | 2 |
| Thesis drawdown: halve size | 1.5σ of its expected annual vol (review at 1σ) | 4 |
| Thesis drawdown: stop and review | 2σ of its expected annual vol | 4 |
| Fund drawdown: halve all sizes | 1.5σ of fund target vol (review at 1σ) | 5 |
| P&L correlation that merges two risk budgets | 0.6 over 60 days | 6 |
| Largest share of fund risk on one factor | 40% | 6 |
| Paper-trading period | 3 months | Template stage 3 |
| Live kill: hit rate below backtest by | 2 standard errors | Template field 11 |
| Theses needed to change a fund rule | 3 | Changing rules |
| Live record needed to change a fund rule | 12 months | Changing rules |

## Open questions

The original doc had an "Open questions" section. Marc answered those questions and asked for the section to be removed. The answers are kept in [decisions.md](decisions.md). The items below were added during the migration to the repo, not taken from the original doc. They are still open:

- **Every bracketed value above.** None has been tested. Each should be set from backtest and paper-trading evidence, not left at the default by inertia.
- **Fund and thesis target volatility.** Rules 4 and 5 are written in multiples of σ, but no target volatility has been chosen yet, so the ladders have no dollar values.
- **How "independent" is judged** for the three-theses requirement when changing a rule (for example, whether two theses on correlated futures count as two).
