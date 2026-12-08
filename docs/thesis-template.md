# Thesis template

Every thesis fills in the same twelve fields, in this order, before any capital is risked. Fields 1 to 6 and the kill criteria (field 11) are written **before** looking at any results. The rules referred to are in the [fund rulebook](fund-rulebook.md).

Copy the blank template at the bottom into `docs/theses/<thesis-name>.md` to start a new thesis.

## The fields

| # | Field | What to write | Fund rule it serves |
|---|---|---|---|
| 1 | Name and idea | One sentence a non-trader would understand. | 8 |
| 2 | Hypothesis | A falsifiable claim with a direction and a horizon: "When X, asset Y moves Z over the next N periods (minutes, hours or days) more often than in a random period of the same length." | 7 |
| 3 | Volatility condition | The volatility state the thesis depends on: which measure (forecast σ, % of expected range used, vol ratio, implied minus realized), the threshold, and why it matters to the idea. | 1 |
| 4 | Trade rule | Entry, stop, target and time exit, all in σ or % of expected range. What the thesis does on scheduled event days. | 1, 3 |
| 5 | Data | Instruments, source, period, bar size, and known gaps in the data. | 7 |
| 6 | Baseline | What it must beat: the same trades on random days, buy and hold, or the unconditional average. | 7 |
| 7 | In-sample result | Number of trades or events, hit rate, average win and loss in σ, expectancy per trade, worst drawdown, results by year. | 7 |
| 8 | Out-of-sample validation | A held-out later period tested once, a walk-forward test, and whether nearby parameter values give similar results. | 7 |
| 9 | Costs and slippage | Commission, spread, slippage at the entry and stop levels, financing. The result after costs. | 7 |
| 10 | Risk fit | Size per trade under Rule 2, expected drawdown against the Rule 4 limit, correlation of its P&L with every live thesis under Rule 6. | 2, 4, 6 |
| 11 | Kill criteria | The results that end the thesis, both in testing (for example "no better than baseline out of sample") and live (for example "drawdown hits the Rule 4 limit", "live hit rate more than [2] standard errors below the backtest"). | 4, 7 |
| 12 | Variations log | Every version and parameter set tried, including the ones that failed. | 7, 8 |

## Stages

A thesis moves through five stages, and moves forward only when the fields for that stage are complete:

1. **Idea:** fields 1 to 6 and 11 written.
2. **Tested:** fields 7 to 9 complete and passed.
3. **Paper trading:** traded without capital for [3] months; live log compared with the backtest.
4. **Live:** trades real capital under the fund rules, reviewed monthly.
5. **Retired:** killed by its criteria or replaced. Kept on file with its log, because failed theses are evidence too.

## Blank template

```markdown
# <Thesis name>

- **Stage:** idea | tested | paper trading | live | retired
- **Owner / date opened:**
- **Code:** research/<folder>/ or platform/...

## 1. Name and idea
## 2. Hypothesis
## 3. Volatility condition
## 4. Trade rule
## 5. Data
## 6. Baseline
## 11. Kill criteria   <!-- written before any results -->
## 7. In-sample result
## 8. Out-of-sample validation
## 9. Costs and slippage
## 10. Risk fit
## 12. Variations log
```
