"""Synthetic ES-like 1-minute bars with volatility clustering but NO edge.

Used to check the pipeline: on a driftless random walk the agent's walk-forward
expectancy should be about minus costs and no better than the random-direction
baseline. If it finds an "edge" here, there is a leak or a fill bug.

    python research/vol-agent/synthetic.py /tmp/synth.parquet
"""
import sys

import numpy as np
import pandas as pd


def make(start="2022-01-03", end="2026-03-31", seed=1, price=4500.0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    rows = []
    log_vol = np.log(0.011)  # daily sigma ~1.1%
    for d in days:
        log_vol = 0.97 * log_vol + 0.03 * np.log(0.011) + 0.12 * rng.standard_normal()
        sig_min = np.exp(log_vol) / np.sqrt(390)
        # U-shaped intraday volatility
        u = np.linspace(-1, 1, 390)
        shape = 0.7 + 0.6 * u**2
        shape /= np.sqrt((shape**2).mean())
        steps = rng.standard_t(5, 390) / np.sqrt(5 / 3) * sig_min * shape
        path = price * np.exp(np.cumsum(steps))
        opens = np.r_[price, path[:-1]]
        hi = np.maximum(opens, path) * (1 + np.abs(rng.normal(0, sig_min * 0.4, 390)))
        lo = np.minimum(opens, path) * (1 - np.abs(rng.normal(0, sig_min * 0.4, 390)))
        r = lambda x: np.round(x * 4) / 4
        ts = pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30)
        idx = ts + pd.to_timedelta(np.arange(390), unit="min")
        rows.append(pd.DataFrame({"ts_event": idx.tz_convert("UTC"), "open": r(opens), "high": r(hi),
                                  "low": r(lo), "close": r(path), "volume": 1000}))
        price = path[-1] * np.exp(rng.normal(0, np.exp(log_vol) * 0.3))  # overnight gap
    return pd.concat(rows, ignore_index=True)


if __name__ == "__main__":
    make().to_parquet(sys.argv[1], index=False)
