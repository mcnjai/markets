# AI broadening study (retired)

Event study testing whether "KO up while NVDA breaks down" predicts a broadening away from mega-cap tech. **Result: it doesn't.** The rotation was real at the time, but the signal was no better than a random day at 20 and 60 days. Full write-up: [docs/theses/ai-broadening.md](../../docs/theses/ai-broadening.md).

Kept as a worked example of a thesis killed by its own test.

## Files

| File | What it is |
|---|---|
| `study.py` | Tests 1–3: broadening ratios now, QQQ recovery after 2σ down days, and the NVDA-break / KO-up event study with bootstrap and control group. Prints JSON. |
| `regime.py` | Test 3b: rolling NVDA–KO correlation regimes (20 and 60 days, cut-offs −0.2 and −0.3) and forward XLP/QQQ and RSP/QQQ moves. Prints text. |
| `out.json` | The saved output of `study.py` from the 2026-11-26 run (data to 25 Nov 2026). |

## Running it

Both scripts take one argument: a pickled pandas DataFrame of adjusted daily closes, indexed by date, with columns `SPY, RSP, QQQ, DIA, IWM, XLP, XLU, NVDA, KO`, from 2015 (or earlier) onward.

```bash
python study.py closes.pkl > out.json
python regime.py closes.pkl
```

## What's missing

- **The data download step was not saved**, and the pickle itself is not in the repo. The data was Yahoo Finance adjusted closes pulled on 2026-11-26. Re-running needs a small loader that rebuilds `closes.pkl`; a re-run will not match `out.json` exactly, because Yahoo revises adjusted prices.
- The FOMC and NVDA earnings dates in `study.py` were typed in by hand (2026 NVDA dates inferred from volume spikes). CPI days are not included.
- `out.json` holds only `study.py` output; the `regime.py` numbers are recorded in the write-up only.
- No dependency pinning: the scripts need `pandas` and `numpy`.
