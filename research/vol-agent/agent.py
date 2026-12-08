"""ES volatility agent: fade or follow by how much of the expected range is used.

Thesis and pre-registered rules: docs/theses/vol-agent.md. Read that first.

    python -m research.vol-agent ...   (not importable that way: use the path)
    python research/vol-agent/agent.py --bars data/futures/derived/ES/ES_1m_volume_backadjust.parquet

Pipeline:
1. days():     regular-hours (09:30-16:00 New York) 1-minute bars per session,
               ATR(14), ATR(5)/ATR(60) volatility ratio, all through yesterday.
2. trades():   every trade on the fixed menu of setups, 1 contract, after costs,
               plus its mirror trade (same bar, opposite direction) for the
               random-direction baseline.
3. walk_forward(): each quarter, score the menu on the previous 12 months and
               switch on at most one fade and one follow setup for the quarter.
4. portfolio(): apply the daily caps (10 trades, 5 contracts) in time order.
5. report():   expectancy, hit rate, payoff, drawdown, by year, baselines.

Nothing here reads data at or after data.holdout.HOLDOUT_START.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from data.holdout import HOLDOUT_START, check_frame  # noqa: E402

NY = "America/New_York"
TICK = 0.25
POINT_VALUE = 50.0          # ES: $50 per point
COMMISSION_RT = 5.0         # $ per contract round trip, commission + fees
MAX_TRADES_PER_DAY = 10
MAX_CONTRACTS = 5

# The menu. Fixed in the thesis before any data was seen.
FADE_LEVELS = (0.4, 0.6, 0.8)            # distance from the open, in ATR
FOLLOW_LEVELS = (0.25, 0.35, np.inf)     # max opening-range width, in ATR
TARGETS = (0.2, 0.3)                      # in ATR
STOPS = (0.2, 0.3, 0.4)                   # in ATR
REGIMES = ("any", "calm", "stretched")    # ATR5/ATR60 < 1 or >= 1

ENTRY_FROM, ENTRY_TO, EXIT_AT = "10:00", "15:00", "15:55"
OR_END = "10:00"

# Learning
TRAIN_DAYS = 365
MIN_TRAIN_TRADES = 40
MIN_HIT = 0.60

# Known broken sessions, excluded explicitly. 2025-11-28: CME outage, partial data.
EXCLUDE_DAYS = {pd.Timestamp("2025-11-28").date()}

# Pre-registered "no learning" baseline
FIXED = ("fade", 0.6, 0.2, 0.3, "any")


@dataclass(frozen=True)
class Setup:
    family: str     # fade | follow
    level: float
    target: float
    stop: float
    regime: str

    @property
    def key(self) -> str:
        lv = "none" if np.isinf(self.level) else f"{self.level:g}"
        return f"{self.family}|L{lv}|T{self.target:g}|S{self.stop:g}|{self.regime}"


def menu() -> list[Setup]:
    out = []
    for fam, levels in (("fade", FADE_LEVELS), ("follow", FOLLOW_LEVELS)):
        for lv, t, s, r in itertools.product(levels, TARGETS, STOPS, REGIMES):
            out.append(Setup(fam, lv, t, s, r))
    return out


# ---------------------------------------------------------------- 1. days

def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def load_bars(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path, columns=["ts_event", "open", "high", "low", "close", "volume"])
    df["ts_event"] = pd.to_datetime(df["ts_event"], utc=True)
    return check_frame(df, "ts_event")


def days(bars: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Daily RTH table with volatility, and per-day minute arrays.

    Returns (daily, arrays) where arrays[date] = (minute_of_day, o, h, l, c).
    """
    ny = bars["ts_event"].dt.tz_convert(NY)
    mod = ny.dt.hour * 60 + ny.dt.minute
    rth = bars[(mod >= _minutes("09:30")) & (mod < _minutes("16:00"))].copy()
    rth["date"] = ny[rth.index].dt.date
    rth["mod"] = mod[rth.index]

    g = rth.groupby("date")
    daily = pd.DataFrame({
        "open": g["open"].first(), "high": g["high"].max(),
        "low": g["low"].min(), "close": g["close"].last(), "bars": g.size(),
    })
    daily = daily[(daily["bars"] >= 120) & ~daily.index.isin(EXCLUDE_DAYS)]  # drop broken sessions
    prev_c = daily["close"].shift(1)
    tr = pd.concat([daily["high"] - daily["low"], (daily["high"] - prev_c).abs(),
                    (daily["low"] - prev_c).abs()], axis=1).max(axis=1)
    daily["tr"] = tr
    # Through yesterday: shift(1). Known before today's open.
    daily["atr"] = tr.rolling(14).mean().shift(1)
    daily["vol_ratio"] = (tr.rolling(5).mean() / tr.rolling(60).mean()).shift(1)
    daily = daily.dropna(subset=["atr", "vol_ratio"])
    daily["regime"] = np.where(daily["vol_ratio"] < 1.0, "calm", "stretched")

    arrays = {}
    for d, df in rth[rth["date"].isin(daily.index)].groupby("date"):
        df = df.sort_values("mod")
        arrays[d] = (df["mod"].to_numpy(), df["open"].to_numpy(), df["high"].to_numpy(),
                     df["low"].to_numpy(), df["close"].to_numpy())
    return daily, arrays


# ---------------------------------------------------------------- 2. trades

def _round_tick(x: float) -> float:
    return round(x / TICK) * TICK


def simulate_exit(d: int, entry: float, i0: int, mod, o, h, l, c,
                  target_pts: float, stop_pts: float, slip: int) -> tuple[float, int, str]:
    """Walk forward from entry bar i0. Returns (exit_price, exit_bar, reason).

    Conservative: stop can hit in the entry bar, target cannot; stop wins ties;
    target needs a one-tick trade-through; stops fill `slip` ticks worse (or at
    the open on a gap); time exit at the EXIT_AT bar close, `slip` ticks worse.
    """
    tgt = _round_tick(entry + d * target_pts)
    stp = _round_tick(entry - d * stop_pts)
    t_exit = _minutes(EXIT_AT)
    n = len(mod)
    for j in range(i0, n):
        if mod[j] > t_exit:
            break
        adverse = l[j] if d > 0 else h[j]
        favour = h[j] if d > 0 else l[j]
        if (d > 0 and adverse <= stp) or (d < 0 and adverse >= stp):
            gap_px = o[j] if j > i0 and ((d > 0 and o[j] < stp) or (d < 0 and o[j] > stp)) else stp
            return gap_px - d * slip * TICK, j, "stop"
        if j > i0 and ((d > 0 and favour >= tgt + TICK) or (d < 0 and favour <= tgt - TICK)):
            return tgt, j, "target"
        if mod[j] == t_exit:
            return c[j] - d * slip * TICK, j, "time"
    j = min(max(i0, np.searchsorted(mod, t_exit, side="right") - 1), n - 1)
    return c[j] - d * slip * TICK, j, "time"


def _triggers(fam: str, level: float, atr: float, mod, o, h, l, c, slip: int):
    """Entries for one day: list of (direction, entry_price, bar_index)."""
    lo_i = np.searchsorted(mod, _minutes(ENTRY_FROM))
    hi_i = np.searchsorted(mod, _minutes(ENTRY_TO), side="right")
    if lo_i >= hi_i:
        return []
    out = []
    if fam == "fade":
        day_open = o[0]
        for d in (-1, 1):  # d=-1: short the rally; d=+1: buy the drop
            lvl = _round_tick(day_open - d * level * atr)
            # Only fades of a *first* touch inside the window: skip if already
            # touched before ENTRY_FROM.
            if d < 0:
                hit = h >= lvl + TICK
            else:
                hit = l <= lvl - TICK
            idx = np.flatnonzero(hit[:hi_i])
            if len(idx) and idx[0] >= lo_i:
                out.append((d, lvl, int(idx[0])))
    else:  # follow
        orh, orl = h[:lo_i].max(), l[:lo_i].min()
        if (orh - orl) > level * atr:
            return []
        for d in (1, -1):
            if d > 0:
                lvl = orh + TICK
                idx = np.flatnonzero(h[lo_i:hi_i] >= lvl)
            else:
                lvl = orl - TICK
                idx = np.flatnonzero(l[lo_i:hi_i] <= lvl)
            if len(idx):
                i = lo_i + int(idx[0])
                gap = o[i] > lvl if d > 0 else o[i] < lvl
                px = (o[i] if gap else lvl) + d * slip * TICK
                out.append((d, px, i))
    return out


def trades(daily: pd.DataFrame, arrays: dict, slip: int = 1) -> pd.DataFrame:
    """Every menu trade, 1 contract, with its mirror (opposite direction) result."""
    rows = []
    cost_pts = COMMISSION_RT / POINT_VALUE
    fam_levels = [("fade", lv) for lv in FADE_LEVELS] + [("follow", lv) for lv in FOLLOW_LEVELS]
    for date, row in daily.iterrows():
        mod, o, h, l, c = arrays[date]
        atr = row["atr"]
        for fam, lv in fam_levels:
            for d, px, i in _triggers(fam, lv, atr, mod, o, h, l, c, slip):
                for t, s in itertools.product(TARGETS, STOPS):
                    res = {}
                    for side, dd in (("", d), ("mirror_", -d)):
                        # Mirror: same bar, same price, opposite direction (a
                        # coin-flip trader standing where the setup stands).
                        epx = px
                        xp, j, why = simulate_exit(dd, epx, i, mod, o, h, l, c, t * atr, s * atr, slip)
                        pnl = dd * (xp - epx) - cost_pts
                        res[side + "pnl_pts"] = pnl
                        res[side + "reason"] = why
                        res[side + "exit_mod"] = int(mod[j])
                    rows.append({
                        "date": pd.Timestamp(date), "family": fam, "level": lv, "target": t, "stop": s,
                        "regime": row["regime"], "atr": atr, "dir": d, "entry": px,
                        "entry_mod": int(mod[i]), **res,
                    })
    tr = pd.DataFrame(rows)
    tr["pnl_atr"] = tr["pnl_pts"] / tr["atr"]
    tr["mirror_pnl_atr"] = tr["mirror_pnl_pts"] / tr["atr"]
    return tr


def select(tr: pd.DataFrame, s: Setup) -> pd.DataFrame:
    m = (tr["family"] == s.family) & (tr["level"] == s.level) & (tr["target"] == s.target) & (tr["stop"] == s.stop)
    if s.regime != "any":
        m &= tr["regime"] == s.regime
    return tr[m]


# ---------------------------------------------------------------- 3. learning

def _neighbours(s: Setup) -> list[Setup]:
    levels = FADE_LEVELS if s.family == "fade" else FOLLOW_LEVELS
    grids = {"level": levels, "target": TARGETS, "stop": STOPS}
    out = [s]
    for f, g in grids.items():
        i = list(g).index(getattr(s, f))
        for k in (i - 1, i + 1):
            if 0 <= k < len(g):
                out.append(Setup(**{**asdict(s), f: g[k]}))
    return out


def score_menu(train: pd.DataFrame) -> pd.DataFrame:
    """Per-setup training stats and the neighbour-averaged score."""
    stats = {}
    for s in menu():
        x = select(train, s)["pnl_atr"]
        stats[s] = (len(x), float((x > 0).mean()) if len(x) else np.nan, float(x.mean()) if len(x) else np.nan)
    rows = []
    for s, (n, hit, e) in stats.items():
        nb = [stats[q][2] for q in _neighbours(s) if not np.isnan(stats[q][2])]
        rows.append({"setup": s, "key": s.key, "family": s.family, "n": n, "hit": hit, "exp_atr": e,
                     "score": float(np.mean(nb)) if nb else np.nan})
    df = pd.DataFrame(rows)
    df["eligible"] = (df["n"] >= MIN_TRAIN_TRADES) & (df["hit"] >= MIN_HIT) & (df["exp_atr"] > 0) & (df["score"] > 0)
    return df


def walk_forward(tr: pd.DataFrame, first_test: str = "2023-01-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quarterly refit. Returns (choices per quarter, out-of-sample trades taken)."""
    end = HOLDOUT_START.tz_convert(NY).tz_localize(None).normalize() + pd.Timedelta(days=1)
    starts = pd.date_range(first_test, end, freq="QS")
    choices, taken = [], []
    for q0, q1 in zip(starts, list(starts[1:]) + [end]):
        if q0 >= end:
            break
        train = tr[(tr["date"] >= q0 - pd.Timedelta(days=TRAIN_DAYS)) & (tr["date"] < q0)]
        sc = score_menu(train)
        for fam in ("fade", "follow"):
            el = sc[(sc["family"] == fam) & sc["eligible"]].sort_values(["score", "exp_atr"], ascending=False)
            if el.empty:
                choices.append({"quarter": q0.date(), "family": fam, "setup": None})
                continue
            best = el.iloc[0]
            s = best["setup"]
            choices.append({"quarter": q0.date(), "family": fam, "setup": s.key, "train_n": int(best["n"]),
                            "train_hit": best["hit"], "train_exp_atr": best["exp_atr"], "train_score": best["score"]})
            test = select(tr, s)
            test = test[(test["date"] >= q0) & (test["date"] < q1)]
            taken.append(test.assign(setup=s.key, quarter=q0.date()))
    taken = pd.concat(taken) if taken else tr.iloc[0:0].assign(setup=[], quarter=[])
    return pd.DataFrame(choices), taken


# ---------------------------------------------------------------- 4. portfolio

def portfolio(taken: pd.DataFrame, contracts_per_trade: int = 1) -> pd.DataFrame:
    """Apply the daily trade cap and the open-contract cap in time order."""
    keep = []
    for _, day in taken.sort_values(["date", "entry_mod"]).groupby("date"):
        open_until: list[tuple[int, int]] = []  # (exit_mod, contracts)
        n = 0
        for idx, t in day.iterrows():
            open_until = [(x, k) for x, k in open_until if x > t["entry_mod"]]
            if n >= MAX_TRADES_PER_DAY or sum(k for _, k in open_until) + contracts_per_trade > MAX_CONTRACTS:
                continue
            open_until.append((t["exit_mod"], contracts_per_trade))
            keep.append(idx)
            n += 1
    return taken.loc[keep] if keep else taken.iloc[0:0]


# ---------------------------------------------------------------- 5. report

def stats(pnl_pts: pd.Series, pnl_atr: pd.Series | None = None, dates: pd.Series | None = None) -> dict:
    x = np.asarray(pnl_pts, float)
    if len(x) == 0:
        return {"n": 0}
    wins, losses = x[x > 0], x[x <= 0]
    usd = x * POINT_VALUE
    eq = np.cumsum(usd)
    dd = float((eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min())
    out = {
        "n": int(len(x)),
        "hit": float(len(wins) / len(x)),
        "avg_win_pts": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss_pts": float(losses.mean()) if len(losses) else 0.0,
        "payoff": float(wins.mean() / -losses.mean()) if len(wins) and len(losses) and losses.mean() < 0 else np.nan,
        "exp_pts": float(x.mean()),
        "exp_usd": float(usd.mean()),
        "t_stat": float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 1 and x.std() > 0 else np.nan,
        "total_usd": float(usd.sum()),
        "max_dd_usd": dd,
    }
    if pnl_atr is not None:
        out["exp_atr"] = float(np.mean(pnl_atr))
    if dates is not None:
        daily = pd.Series(usd, index=pd.to_datetime(np.asarray(dates))).groupby(level=0).sum()
        out["days_traded"] = int(len(daily))
    return out


def random_baseline_p(taken: pd.DataFrame, n_perm: int = 5000, seed: int = 0) -> dict:
    """Coin-flip each trade between itself and its mirror. P(random >= actual)."""
    a = taken["pnl_pts"].to_numpy()
    b = taken["mirror_pnl_pts"].to_numpy()
    rng = np.random.default_rng(seed)
    flips = rng.integers(0, 2, size=(n_perm, len(a))).astype(bool)
    sims = np.where(flips, a, b).mean(axis=1)
    rand_hit = np.where(flips, a > 0, b > 0).mean()
    return {"actual_exp_pts": float(a.mean()), "random_exp_pts": float(((a + b) / 2).mean()),
            "random_hit": float(rand_hit), "p_value": float((sims >= a.mean()).mean())}


def by_period(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    key = df["date"].dt.to_period(freq).astype(str)
    return df.groupby(key).apply(lambda g: pd.Series(stats(g["pnl_pts"])), include_groups=False)


def run(bars_path: Path, out_dir: Path) -> dict:
    bars = load_bars(bars_path)
    daily, arrays = days(bars)
    res = {"data": {"first_day": str(daily.index.min()), "last_day": str(daily.index.max()),
                    "days": int(len(daily)), "median_atr_pts": float(daily["atr"].median()),
                    "share_calm": float((daily["regime"] == "calm").mean())}}
    out_dir.mkdir(parents=True, exist_ok=True)

    for slip in (1, 2):
        tr = trades(daily, arrays, slip=slip)
        choices, taken = walk_forward(tr)
        port = portfolio(taken)
        tag = f"slip{slip}"
        r = {"walk_forward": stats(port["pnl_pts"], port["pnl_atr"], port["date"]),
             "random_baseline": random_baseline_p(port) if len(port) else None,
             "by_year": by_period(port, "Y").to_dict("index") if len(port) else {},
             "by_quarter": by_period(port, "Q").to_dict("index") if len(port) else {},
             "by_family": {f: stats(g["pnl_pts"], g["pnl_atr"]) for f, g in port.groupby("family")},
             "exit_reasons": port["reason"].value_counts().to_dict() if len(port) else {}}
        fx = select(tr, Setup(*FIXED))
        fx_oos = fx[fx["date"] >= "2023-01-01"]
        r["fixed_baseline_2023_on"] = stats(fx_oos["pnl_pts"], fx_oos["pnl_atr"])
        r["fixed_baseline_random"] = random_baseline_p(fx_oos) if len(fx_oos) else None
        # Whole-period grid, for the variations log (in-sample, multiple testing!).
        grid = []
        for s in menu():
            x = select(tr, s)
            grid.append({"setup": s.key, **stats(x["pnl_pts"], x["pnl_atr"]),
                         "mirror_exp_pts": float(x["mirror_pnl_pts"].mean()) if len(x) else np.nan})
        grid = pd.DataFrame(grid)
        grid.to_csv(out_dir / f"grid_{tag}.csv", index=False)
        choices.to_csv(out_dir / f"choices_{tag}.csv", index=False)
        port.drop(columns=[]).to_csv(out_dir / f"trades_{tag}.csv", index=False)
        r["choices"] = choices.to_dict("records")
        r["top_grid_in_sample"] = grid.sort_values("exp_pts", ascending=False).head(10).to_dict("records")
        r["grid_summary"] = {"setups": int(len(grid)), "positive_exp": int((grid["exp_pts"] > 0).sum()),
                             "hit_ge_60": int((grid["hit"] >= 0.6).sum()),
                             "hit_ge_60_and_positive": int(((grid["hit"] >= 0.6) & (grid["exp_pts"] > 0)).sum())}
        res[tag] = r
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bars", type=Path, default=REPO / "data/futures/derived/ES/ES_1m_volume_backadjust.parquet")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "output")
    a = ap.parse_args(argv)
    res = run(a.bars, a.out)
    (a.out / "results.json").write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
