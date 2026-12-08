"""Trend day or fade day? Can simple signals tell, early enough to act?

Pre-registered in docs/theses/vol-agent.md, "Step 3". No trades are simulated:
this only asks whether any signal predicts continuation vs reversal.

    python research/vol-agent/daytype.py --bars data/futures/derived/ES/ES_1m_volume_backadjust.parquet
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent as v1  # noqa: E402
import agent_v2 as v2  # noqa: E402

NY = v1.NY
SPLIT = pd.Timestamp("2025-01-01")
MIN_MOVE = 0.1
SIGNALS = ["range_used", "location", "efficiency", "with_trend", "vol_ratio", "rel_volume"]
T_DISCOVERY, T_CONFIRM = 2.5, 1.5


def _efficiency(closes: np.ndarray) -> float:
    steps = np.abs(np.diff(closes)).sum()
    return float(abs(closes[-1] - closes[0]) / steps) if steps > 0 else np.nan


def _location(price, hi, lo, d):
    rng = hi - lo
    if rng <= 0:
        return np.nan
    return (price - lo) / rng if d > 0 else (hi - price) / rng


# ---------------------------------------------------------------- intraday

def intraday(bars: pd.DataFrame) -> pd.DataFrame:
    ny = bars["ts_event"].dt.tz_convert(NY)
    mod = ny.dt.hour * 60 + ny.dt.minute
    rth = bars[(mod >= 570) & (mod < 960)].assign(date=ny.dt.date, mod=mod)
    g = rth.groupby("date")
    d = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "n": g.size()})
    d = d[(d["n"] >= 300) & ~d.index.isin(v1.EXCLUDE_DAYS)]
    pc = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.rolling(14).mean().shift(1)
    d["vol_ratio"] = (tr.rolling(5).mean() / tr.rolling(60).mean()).shift(1)
    d["sma20"] = d["close"].rolling(20).mean().shift(1)

    rows = []
    for date, x in rth[rth["date"].isin(d.index)].groupby("date"):
        x = x.sort_values("mod")
        morn = x[x["mod"] < 660]
        aft = x[(x["mod"] >= 660) & (x["mod"] <= 955)]
        if len(morn) < 60 or len(aft) < 60:
            continue
        o, p11, p_end = morn["open"].iloc[0], morn["close"].iloc[-1], aft["close"].iloc[-1]
        five = np.r_[o, morn.set_index("mod")["close"].groupby(lambda m: (m - 570) // 5).last().to_numpy()]
        rows.append({"date": pd.Timestamp(date), "o": o, "p11": p11, "p_end": p_end,
                     "mh": morn["high"].max(), "ml": morn["low"].min(), "mvol": morn["volume"].sum(),
                     "eff": _efficiency(five)})
    r = pd.DataFrame(rows).set_index("date")
    d.index = pd.to_datetime(d.index)
    r = r.join(d[["atr", "vol_ratio", "sma20", "high", "low", "close"]], how="inner")
    r["mvol_avg"] = r["mvol"].rolling(20).mean().shift(1)
    r = r.dropna(subset=["atr", "vol_ratio", "sma20", "mvol_avg"])
    move = r["p11"] - r["o"]
    r["dir"] = np.sign(move)
    r = r[(move.abs() / r["atr"]) >= MIN_MOVE].copy()
    r["range_used"] = (r["mh"] - r["ml"]) / r["atr"]
    r["location"] = [_location(p, h, l, dd) for p, h, l, dd in zip(r["p11"], r["mh"], r["ml"], r["dir"])]
    r["efficiency"] = r["eff"]
    r["with_trend"] = np.where(np.sign(r["p11"] - r["sma20"]) == r["dir"], 1, -1)
    r["rel_volume"] = r["mvol"] / r["mvol_avg"]
    r["outcome"] = r["dir"] * (r["p_end"] - r["p11"]) / r["atr"]
    rng = r["high"] - r["low"]
    cl = (r["close"] - r["low"]) / rng
    r["trend_day"] = (rng >= r["atr"]) & ((cl >= 0.8) | (cl <= 0.2))
    return r


# ---------------------------------------------------------------- up to 3 days

def multiday(bars: pd.DataFrame) -> pd.DataFrame:
    m, daily, _ = v2.build(bars)
    d = daily.copy()
    # Hourly closes per NYSE-close day for efficiency; volume per day.
    ny = bars["ts_event"].dt.tz_convert(NY)
    label = (ny + pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
    b = bars.assign(label=label, hour=(ny.dt.floor("h")).dt.tz_localize(None))
    b = b[b["label"].isin(d.index)]
    vol = b.groupby("label")["volume"].sum()
    eff = b.groupby(["label", "hour"])["close"].last().groupby(level=0).apply(lambda s: _efficiency(s.to_numpy()))
    first_open = b.groupby("label")["open"].first()
    # Recompute "through today" versions (decision is at today's close).
    full = daily.reindex(d.index)
    tr = full["tr"]
    d["atr_t"] = tr.rolling(14).mean()
    d["vol_ratio_t"] = tr.rolling(5).mean() / tr.rolling(60).mean()
    d["sma20"] = d["close"].rolling(20).mean().shift(1)
    d["vol"] = vol.reindex(d.index)
    d["vol_avg"] = d["vol"].rolling(20).mean().shift(1)
    d["eff"] = eff.reindex(d.index)
    d["open0"] = first_open.reindex(d.index)
    idx = list(d.index)
    week = d["week"]
    rows = []
    for k, t in enumerate(idx):
        if k == 0:
            continue
        later = [j for j in range(k + 1, min(k + 4, len(idx))) if week.iloc[j] == week.iloc[k]]
        if not later:
            continue  # Friday (or last day before a holiday weekend): no hold over the weekend
        h = later[-1]
        rows.append({"date": t, "h": h - k, "close": d["close"].iloc[k], "prev": d["close"].iloc[k - 1],
                     "future": d["close"].iloc[h]})
    r = pd.DataFrame(rows).set_index("date").join(
        d[["high", "low", "atr_t", "vol_ratio_t", "sma20", "vol", "vol_avg", "eff"]])
    r = r.dropna(subset=["atr_t", "vol_ratio_t", "sma20", "vol_avg", "eff"])
    move = r["close"] - r["prev"]
    r["dir"] = np.sign(move)
    r = r[(move.abs() / r["atr_t"]) >= MIN_MOVE].copy()
    r["range_used"] = (r["high"] - r["low"]) / r["atr_t"]
    r["location"] = [_location(p, h, l, dd) for p, h, l, dd in zip(r["close"], r["high"], r["low"], r["dir"])]
    r["efficiency"] = r["eff"]
    r["with_trend"] = np.where(np.sign(r["close"] - r["sma20"]) == r["dir"], 1, -1)
    r["vol_ratio"] = r["vol_ratio_t"]
    r["rel_volume"] = r["vol"] / r["vol_avg"]
    r["outcome"] = r["dir"] * (r["future"] - r["close"]) / r["atr_t"]
    return r


# ---------------------------------------------------------------- tests

def _welch_t(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or len(b) < 3:
        return np.nan
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return float((a.mean() - b.mean()) / se) if se > 0 else np.nan


def summarize(x: pd.Series) -> dict:
    return {"n": int(len(x)), "mean_atr": float(x.mean()) if len(x) else np.nan,
            "cont_share": float((x > 0).mean()) if len(x) else np.nan,
            "t": float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else np.nan}


def test_signals(r: pd.DataFrame, extra_label: str | None = None) -> dict:
    disc, conf = r[r.index < SPLIT], r[r.index >= SPLIT]
    out = {"baseline": {}, "signals": {}}
    for name, part in (("discovery", disc), ("confirmation", conf)):
        out["baseline"][name] = {"all": summarize(part["outcome"]),
                                 "up_moves": summarize(part.loc[part["dir"] > 0, "outcome"]),
                                 "down_moves": summarize(part.loc[part["dir"] < 0, "outcome"])}
        if extra_label:
            out["baseline"][name]["trend_day_rate"] = float(part[extra_label].mean())
    for s in SIGNALS:
        if s == "with_trend":
            edges = None
            grp = lambda p: p[s].map({-1: 0, 1: 1})
        else:
            edges = np.quantile(disc[s].dropna(), [0.2, 0.4, 0.6, 0.8])
            grp = lambda p, e=edges: pd.Series(np.searchsorted(e, p[s].to_numpy(), side="right"), index=p.index)
        res = {"cutoffs": None if edges is None else [float(v) for v in edges]}
        for name, part in (("discovery", disc), ("confirmation", conf)):
            gg = grp(part)
            top, bot = gg.max(), 0
            groups = {}
            for k in sorted(gg.unique()):
                sub = part[gg == k]
                groups[int(k)] = {**summarize(sub["outcome"])}
                if extra_label:
                    groups[int(k)]["trend_day_rate"] = float(sub[extra_label].mean())
            hi, lo = part.loc[gg == top, "outcome"], part.loc[gg == bot, "outcome"]
            split = {}
            for lab, msk in (("up", part["dir"] > 0), ("down", part["dir"] < 0)):
                split[lab] = {"diff": float(part.loc[msk & (gg == top), "outcome"].mean() - part.loc[msk & (gg == bot), "outcome"].mean()),
                              "t": _welch_t(part.loc[msk & (gg == top), "outcome"], part.loc[msk & (gg == bot), "outcome"])}
            res[name] = {"groups": groups, "top_minus_bottom": float(hi.mean() - lo.mean()),
                         "t": _welch_t(hi, lo), "by_direction": split}
        d, c = res["discovery"], res["confirmation"]
        res["qualifies"] = bool(abs(d["t"]) >= T_DISCOVERY and np.sign(c["t"]) == np.sign(d["t"]) and abs(c["t"]) >= T_CONFIRM)
        out["signals"][s] = res
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bars", type=Path, default=v1.REPO / "data/futures/derived/ES/ES_1m_volume_backadjust.parquet")
    ap.add_argument("--out", type=Path, default=HERE / "output")
    a = ap.parse_args(argv)
    bars = v1.load_bars(a.bars)
    res = {"intraday": test_signals(intraday(bars), "trend_day"), "up_to_3_days": test_signals(multiday(bars))}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "daytype.json").write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
