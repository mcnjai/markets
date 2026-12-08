# Markets

Research for building, and eventually running, a systematic trading fund. **Phase 1 is finding a real, testable edge before any capital is at risk.**

Research and paper trading only. No broker or exchange is connected, no live trades are placed, and nothing here is financial advice.

## Principles

- Simple statistics that can be explained in a sentence: volatility forecasts, expected daily range, mean reversion versus expansion, correlation, autocorrelation, time at price, volume profile.
- Every idea is a hypothesis with a stated test, out-of-sample validation, realistic costs, and kill criteria written down first.
- Robustness over optimisation. Watch for overfitting, look-ahead bias and survivorship bias.
- Report risk with return: drawdown, hit rate and payoff ratio.

## Layout

| Folder | What goes there |
|---|---|
| [`docs/`](docs/) | The fund rulebook, the thesis template, the decisions log, and one write-up per thesis in `docs/theses/`. |
| [`research/`](research/) | Studies, one folder each, with their code and saved output. |
| [`platform/`](platform/) | The backtesting platform (futures first). |
| [`data/`](data/) | Data download and build code, manifests and docs. The data itself stays local. The out-of-sample holdout is defined here. |

## Index

**Fund**

- [Fund rulebook](docs/fund-rulebook.md): eight rules every thesis must satisfy. Its numbers are untested placeholders.
- [Thesis template](docs/thesis-template.md): twelve fields and five stages, plus a blank copy.
- [Decisions log](docs/decisions.md)

**Theses**

| Thesis | Stage | Summary |
|---|---|---|
| [Volatility-based range trading](docs/theses/volatility-range.md) | Idea | Forecast volatility, turn it into an expected range, then fade or follow. Range forecasts are calibrated on ES; the trade tests haven't been run. |
| [Market construction](docs/theses/market-construction.md) | Idea (open) | Use breadth, leadership and correlation to predict the *shape* of a bar. Waiting on Marc's answers. |
| [ES volatility agent](docs/theses/vol-agent.md) | Idea (v2 testing) | Quarterly-relearning ATR fade/follow. v1 (intraday) won 57% of trades but lost money out of sample. v2 adds overnight trading, 3-day holds and a weekly ATR. |
| [AI broadening](docs/theses/ai-broadening.md) | Retired | The rotation was real, but the KO/NVDA signal didn't beat random days. Kept as a worked example. |

**Research**

- [research/vol-agent/](research/vol-agent/): code for the ES volatility agent study.
- [research/ai-broadening/](research/ai-broadening/): code and output for the AI broadening study.

**Data**

- [data/](data/README.md): ES futures from Databento, raw per contract, with continuous series built on demand. In-sample 2022-01-01 to 2026-03-31; everything after is held out.

**Platform**

- [platform/](platform/README.md): status of the futures backtesting platform. The code is still in a local repo on Marc's Mac and needs importing.

## Conventions

- New thesis: copy the blank template from [docs/thesis-template.md](docs/thesis-template.md) into `docs/theses/<name>.md`, fill fields 1–6 and 11 before running anything, and add it to the table above.
- New study: `research/<name>/` with a README saying what it tests, how to run it, and what data it needs.
- No secrets in git (`.env` is ignored). No market data in git either; record where data came from and how to rebuild it.
