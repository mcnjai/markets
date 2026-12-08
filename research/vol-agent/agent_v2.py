"""ES volatility agent, version 2: trade any hour, hold up to 3 days, never over a weekend.

Pre-registered rules: docs/theses/vol-agent.md, section "Version 2".

    python research/vol-agent/agent_v2.py --bars data/futures/derived/ES/ES_1m_volume_backadjust.parquet

What changed from v1 (agent.py):
- A "day" runs from one NYSE close (16:00 New York) to the next, and includes
  the overnight Globex session. Daily ATR(14) and the reference price use those
  closes. Trades can trigger at any hour.
- A second scale: the week (Friday 16:00 close to Friday 16:00 close), with a
  weekly ATR (average of the last 10 weekly true ranges) to size the week's move.
- Day-scale trades hold up to 24 hours, week-scale trades up to 72 hours.
  Everything is closed at the 15:55 bar on the last trading day of the week, and
  before any break in trading longer than 12 hours (weekends and holidays).
- Follow = break of the previous day's / week's high or low after a narrow
  previous day / week (there is no opening range in a 23-hour market).

Learning, costs, baselines and reporting are the same as v1.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent as v1  # noqa: E402
from data.holdout import HOLDOUT_START  # noqa: E402  (agent puts the repo on sys.path)

NY = v1.NY
TICK, POINT_VALUE, COMMISSION_RT = v1.TICK, v1.POINT_VALUE, v1.COMMISSION_RT
MAX_TRADES_PER_DAY, MAX_CONTRACTS = v1.MAX_TRADES_PER_DAY, v1.MAX_CONTRACTS

# The v2 menu, fixed before running.
SCALES = {"day": 24 * 60, "week": 72 * 60}      # scale -> max hold in minutes
FADE_LEVELS = (0.4, 0.6, 0.8)                     # distance from reference close, in ATR of the scale
FOLLOW_LEVELS = (0.6, 0.8, np.inf)                # max previous-period range, in ATR of the scale
TARGETS = (0.3, 0.5)
STOPS = (0.3, 0.5)
REGIMES = ("any", "calm", "stretched")
WEEK_ATR_N = 10
GAP_MINUTES = 12 * 60
FRIDAY_EXIT = "15:55"

TRAIN_DAYS = 365
MIN_TRAIN_TRADES = 30
MIN_HIT = 0.60
FIXED = ("week", "fade", 0.6, 0.3, 0.5, "any")   # pre-registered no-learning baseline


@dataclass(frozen=True)
class Setup:
    scale: str
    family: str
    level: float
    target: float
    stop: float
    regime: str

    @property
    def key(self) -> str:
        lv = "none" if np.isinf(self.level) else f"{self.level:g}"
        return f"{self.scale}|{self.family}|L{lv}|T{self.target:g}|S{self.stop:g}|{self.regime}"


def menu() -> list[Setup]:
    out = []
    for sc in SCALES:
        for fam, levels in (("fade", FADE_LEVELS), ("follow", FOLLOW_LEVELS)):
            for lv, t, s, r in itertools.product(levels, TARGETS, STOPS, REGIMES):
                out.append(Setup(sc, fam, lv, t, s, r))
    return out


# ---------------------------------------------------------------- data

@dataclass
class Market:
    ts: np.ndarray        # int64 minutes since epoch (UTC)
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    forced: np.ndarray    # index of the bar at whose close any trade open at i must be out
    day: np.ndarray       # trading-day label per bar (datetime64[D]); NaT if not tradable
    week: np.ndarray      # week label per bar (Monday of the week, datetime64[D])


def build(bars: pd.DataFrame) -> tuple[Market, pd.DataFrame, pd.DataFrame]:
    bars = bars.sort_values("ts_event").reset_index(drop=True)
    ny = bars["ts_event"].dt.tz_convert(NY)
    # NYSE-close day: bars from 16:00 one day to 15:59 the next are labelled with the later date.
    label = (ny + pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
    dow = label.dt.dayofweek
    ts = (bars["ts_event"].astype("int64") // 60_000_000_000).to_numpy()
    o, h, l, c = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    n = len(bars)

    # Daily table (NYSE close to close).
    ok = dow < 5
    g = bars[ok].groupby(label[ok])
    daily = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                          "close": g["close"].last(), "bars": g.size()})
    daily = daily[(daily["bars"] >= 300) & ~daily.index.isin([pd.Timestamp(d) for d in v1.EXCLUDE_DAYS])]
    pc = daily["close"].shift(1)
    daily["tr"] = pd.concat([daily["high"] - daily["low"], (daily["high"] - pc).abs(), (daily["low"] - pc).abs()], axis=1).max(axis=1)
    daily["atr"] = daily["tr"].rolling(14).mean().shift(1)
    daily["vol_ratio"] = (daily["tr"].rolling(5).mean() / daily["tr"].rolling(60).mean()).shift(1)
    daily["ref"] = pc
    daily["prev_high"], daily["prev_low"] = daily["high"].shift(1), daily["low"].shift(1)
    daily["regime"] = np.where(daily["vol_ratio"] < 1.0, "calm", "stretched")
    daily["week"] = daily.index - pd.to_timedelta(daily.index.dayofweek, unit="D")

    # Weekly table (Friday close to Friday close, i.e. the trading days Mon..Fri).
    w = daily.groupby("week").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                  close=("close", "last"), days=("close", "size"))
    wpc = w["close"].shift(1)
    w["tr"] = pd.concat([w["high"] - w["low"], (w["high"] - wpc).abs(), (w["low"] - wpc).abs()], axis=1).max(axis=1)
    w["atr"] = w["tr"].rolling(WEEK_ATR_N).mean().shift(1)
    w["ref"] = wpc
    w["prev_high"], w["prev_low"] = w["high"].shift(1), w["low"].shift(1)
    w["prev_range"] = (w["high"] - w["low"]).shift(1)

    # Forced exit: earlier of (a) the last bar <= 15:55 NY on the last trading day
    # of the week, (b) the last bar before a gap of more than 12 hours.
    mod = (ny.dt.hour * 60 + ny.dt.minute).to_numpy()
    lab = label.to_numpy().astype("datetime64[D]")
    gap_after = np.r_[np.diff(ts) > GAP_MINUTES, True]
    last_day_of_week = daily.groupby("week").apply(lambda x: x.index.max(), include_groups=False)
    fri = set(np.array(last_day_of_week.values, dtype="datetime64[D]"))
    is_fri_exit_day = np.isin(lab, np.array(sorted(fri), dtype="datetime64[D]"))
    fx = _minutes(FRIDAY_EXIT)
    fri_bar = is_fri_exit_day & (mod <= fx) & ((mod >= 18 * 60) | (mod <= fx))
    # last bar <= 15:55 on that day: a bar is the exit bar if the next bar is past 15:55 that day or a new label.
    nxt_lab = np.r_[lab[1:], lab[-1] + 1]
    nxt_mod = np.r_[mod[1:], 0]
    fri_exit = fri_bar & ((nxt_lab != lab) | ((nxt_mod > fx) & (nxt_mod < 18 * 60)))
    stop_here = gap_after | fri_exit
    forced = np.empty(n, dtype=np.int64)
    nxt = n - 1
    for i in range(n - 1, -1, -1):
        if stop_here[i]:
            nxt = i
        forced[i] = nxt
    # No new entries after the weekly exit bar until the market reopens.
    tradable = ~np.zeros(n, bool)
    after_fri = is_fri_exit_day & (mod > fx) & (mod < 18 * 60)
    tradable &= ~after_fri & (dow.to_numpy() < 5)
    tradable &= np.isin(lab, daily.index.values.astype("datetime64[D]"))
    day_arr = np.where(tradable, lab, np.datetime64("NaT"))
    week_arr = lab - (dow.to_numpy().astype("timedelta64[D]"))
    m = Market(ts, o, h, l, c, forced, day_arr, week_arr)
    return m, daily.dropna(subset=["atr", "vol_ratio", "ref"]), w.dropna(subset=["atr", "ref"])


def _minutes(hhmm: str) -> int:
    return v1._minutes(hhmm)


# ---------------------------------------------------------------- simulation

def exit_trade(m: Market, d: int, entry: float, i0: int, hold_min: int, tgt_pts: float, stp_pts: float, slip: int):
    """Same conventions as v1: stop may hit in the entry bar, target may not; stop wins
    ties; target needs a one-tick trade-through; stops and time exits `slip` ticks worse."""
    end = min(m.forced[i0], np.searchsorted(m.ts, m.ts[i0] + hold_min, side="right") - 1)
    end = max(end, i0)
    tgt = v1._round_tick(entry + d * tgt_pts)
    stp = v1._round_tick(entry - d * stp_pts)
    hh, ll, oo = m.h[i0:end + 1], m.l[i0:end + 1], m.o[i0:end + 1]
    if d > 0:
        sh = ll <= stp
        th = hh >= tgt + TICK
    else:
        sh = hh >= stp
        th = ll <= tgt - TICK
    th[0] = False
    js = int(np.argmax(sh)) if sh.any() else None
    jt = int(np.argmax(th)) if th.any() else None
    if js is not None and (jt is None or js <= jt):
        gap = js > 0 and ((d > 0 and oo[js] < stp) or (d < 0 and oo[js] > stp))
        px = (oo[js] if gap else stp) - d * slip * TICK
        return px, i0 + js, "stop"
    if jt is not None:
        return tgt, i0 + jt, "target"
    return m.c[end] - d * slip * TICK, end, "time"


def _period_bounds(labels: np.ndarray) -> dict:
    """label -> (first index, last index) of its tradable bars."""
    idx = np.flatnonzero(~np.isnat(labels))
    ser = pd.Series(idx, index=labels[idx])
    g = ser.groupby(level=0)
    return {np.datetime64(k, "D"): (int(a), int(b)) for k, a, b in zip(g.min().index, g.min().values, g.max().values)}


def triggers(m: Market, daily: pd.DataFrame, weekly: pd.DataFrame, slip: int):
    """Yield (scale, family, level, date_of_entry_day, dir, entry_px, entry_idx, atr_unit)."""
    out = []
    dbounds = _period_bounds(m.day)
    wlab = np.where(np.isnat(m.day), np.datetime64("NaT"), m.week)
    wbounds = _period_bounds(wlab)
    for scale, table, bounds in (("day", daily, dbounds), ("week", weekly, wbounds)):
        for key, row in table.iterrows():
            k = np.datetime64(key, "D")
            if k not in bounds:
                continue
            s, e = bounds[k]
            U = row["atr"]
            hh, ll, oo = m.h[s:e + 1], m.l[s:e + 1], m.o[s:e + 1]
            # Fade: limit at ref -/+ k*U against the move, first touch in the period.
            for lv in FADE_LEVELS:
                for d in (-1, 1):
                    lvl = v1._round_tick(row["ref"] - d * lv * U)
                    hit = hh >= lvl + TICK if d < 0 else ll <= lvl - TICK
                    if hit.any():
                        j = int(np.argmax(hit))
                        if (d < 0 and oo[j] > lvl) or (d > 0 and oo[j] < lvl):
                            continue  # gapped through: the limit would have filled at a better price we can't trust; skip
                        out.append((scale, "fade", lv, s + j, d, lvl, U))
            # Follow: break of the previous period's high/low after a narrow previous period.
            prev_range = row["prev_high"] - row["prev_low"]
            for lv in FOLLOW_LEVELS:
                if prev_range > lv * U:
                    continue
                for d in (1, -1):
                    lvl = row["prev_high"] + TICK if d > 0 else row["prev_low"] - TICK
                    hit = hh >= lvl if d > 0 else ll <= lvl
                    if hit.any():
                        j = int(np.argmax(hit))
                        if j == 0 and ((d > 0 and oo[0] > lvl) or (d < 0 and oo[0] < lvl)):
                            px = oo[0]
                        elif (d > 0 and oo[j] > lvl) or (d < 0 and oo[j] < lvl):
                            px = oo[j]
                        else:
                            px = lvl
                        out.append((scale, "follow", lv, s + j, d, px + d * slip * TICK, U))
    return out


def trades(m: Market, daily: pd.DataFrame, weekly: pd.DataFrame, slip: int = 1) -> pd.DataFrame:
    cost = COMMISSION_RT / POINT_VALUE
    reg = daily["regime"]
    rows = []
    for scale, fam, lv, i, d, px, U in triggers(m, daily, weekly, slip):
        dday = pd.Timestamp(m.day[i])
        if dday not in reg.index:
            continue
        hold = SCALES[scale]
        for t, s in itertools.product(TARGETS, STOPS):
            res = {}
            for side, dd in (("", d), ("mirror_", -d)):
                xp, j, why = exit_trade(m, dd, px, i, hold, t * U, s * U, slip)
                res[side + "pnl_pts"] = dd * (xp - px) - cost
                res[side + "reason"] = why
                res[side + "exit_idx"] = int(j)
            rows.append({"date": dday, "scale": scale, "family": fam, "level": lv, "target": t, "stop": s,
                         "regime": reg[dday], "atr": U, "dir": d, "entry": px, "entry_idx": int(i),
                         "entry_ts": pd.Timestamp(int(m.ts[i]) * 60_000_000_000, tz="UTC"),
                         "hold_min": int(m.ts[res["exit_idx"]] - m.ts[i]), **res})
    tr = pd.DataFrame(rows)
    tr["pnl_atr"] = tr["pnl_pts"] / tr["atr"]
    tr["mirror_pnl_atr"] = tr["mirror_pnl_pts"] / tr["atr"]
    return tr


def select(tr: pd.DataFrame, s: Setup) -> pd.DataFrame:
    msk = ((tr["scale"] == s.scale) & (tr["family"] == s.family) & (tr["level"] == s.level)
           & (tr["target"] == s.target) & (tr["stop"] == s.stop))
    if s.regime != "any":
        msk &= tr["regime"] == s.regime
    return tr[msk]


# ---------------------------------------------------------------- learning

def _neighbours(s: Setup) -> list[Setup]:
    levels = FADE_LEVELS if s.family == "fade" else FOLLOW_LEVELS
    out = [s]
    for f, g in {"level": levels, "target": TARGETS, "stop": STOPS}.items():
        i = list(g).index(getattr(s, f))
        for k in (i - 1, i + 1):
            if 0 <= k < len(g):
                out.append(Setup(**{**asdict(s), f: g[k]}))
    return out


def score_menu(train: pd.DataFrame) -> pd.DataFrame:
    st = {}
    for s in menu():
        x = select(train, s)["pnl_atr"]
        st[s] = (len(x), float((x > 0).mean()) if len(x) else np.nan, float(x.mean()) if len(x) else np.nan)
    rows = []
    for s, (n, hit, e) in st.items():
        nb = [st[q][2] for q in _neighbours(s) if not np.isnan(st[q][2])]
        rows.append({"setup": s, "group": f"{s.scale}|{s.family}", "n": n, "hit": hit, "exp_atr": e,
                     "score": float(np.mean(nb)) if nb else np.nan})
    df = pd.DataFrame(rows)
    df["eligible"] = (df["n"] >= MIN_TRAIN_TRADES) & (df["hit"] >= MIN_HIT) & (df["exp_atr"] > 0) & (df["score"] > 0)
    return df


def walk_forward(tr: pd.DataFrame, first_test: str = "2023-01-01"):
    end = HOLDOUT_START.tz_convert(NY).tz_localize(None).normalize() + pd.Timedelta(days=1)
    starts = pd.date_range(first_test, end, freq="QS")
    choices, taken = [], []
    for q0, q1 in zip(starts, list(starts[1:]) + [end]):
        if q0 >= end:
            break
        # Purge: a training trade must have *exited* before the quarter starts.
        train = tr[(tr["date"] >= q0 - pd.Timedelta(days=TRAIN_DAYS)) & (tr["date"] < q0 - pd.Timedelta(days=4))]
        sc = score_menu(train)
        for grp in sorted(sc["group"].unique()):
            el = sc[(sc["group"] == grp) & sc["eligible"]].sort_values(["score", "exp_atr"], ascending=False)
            if el.empty:
                choices.append({"quarter": q0.date(), "group": grp, "setup": None})
                continue
            b = el.iloc[0]
            s = b["setup"]
            choices.append({"quarter": q0.date(), "group": grp, "setup": s.key, "train_n": int(b["n"]),
                            "train_hit": b["hit"], "train_exp_atr": b["exp_atr"], "train_score": b["score"]})
            t = select(tr, s)
            taken.append(t[(t["date"] >= q0) & (t["date"] < q1)].assign(setup=s.key, quarter=q0.date()))
    taken = pd.concat(taken) if taken else tr.iloc[0:0]
    return pd.DataFrame(choices), taken


def portfolio(taken: pd.DataFrame, m: Market) -> pd.DataFrame:
    """Time-ordered caps: 10 new trades per day, 5 contracts open (1 per trade)."""
    keep, open_ = [], []
    per_day: dict = {}
    for idx, t in taken.sort_values("entry_idx").iterrows():
        open_ = [x for x in open_ if x > t["entry_idx"]]
        nd = per_day.get(t["date"], 0)
        if nd >= MAX_TRADES_PER_DAY or len(open_) + 1 > MAX_CONTRACTS:
            continue
        open_.append(t["exit_idx"])
        per_day[t["date"]] = nd + 1
        keep.append(idx)
    return taken.loc[keep]


def weekend_check(port: pd.DataFrame, m: Market) -> int:
    """Count trades whose life spans a gap of more than 12 hours (must be 0)."""
    bad = 0
    for t in port.itertuples():
        seg = np.diff(m.ts[t.entry_idx:t.exit_idx + 1])
        if len(seg) and seg.max() > GAP_MINUTES:
            bad += 1
    return bad


def run(bars_path: Path, out_dir: Path) -> dict:
    m, daily, weekly = build(v1.load_bars(bars_path))
    res = {"data": {"days": int(len(daily)), "weeks": int(len(weekly)), "first_day": str(daily.index.min().date()),
                    "last_day": str(daily.index.max().date()), "median_day_atr": float(daily["atr"].median()),
                    "median_week_atr": float(weekly["atr"].median()),
                    "week_atr_over_day_atr": float(weekly["atr"].median() / daily["atr"].median())}}
    out_dir.mkdir(parents=True, exist_ok=True)
    for slip in (1, 2):
        tr = trades(m, daily, weekly, slip)
        choices, taken = walk_forward(tr)
        port = portfolio(taken, m)
        r = {"walk_forward": v1.stats(port["pnl_pts"], port["pnl_atr"], port["date"]),
             "random_baseline": v1.random_baseline_p(port) if len(port) else None,
             "weekend_violations": weekend_check(port, m),
             "max_trades_one_day": int(port.groupby("date").size().max()) if len(port) else 0,
             "median_hold_hours": float(port["hold_min"].median() / 60) if len(port) else None,
             "by_year": v1.by_period(port, "Y").to_dict("index") if len(port) else {},
             "by_quarter": v1.by_period(port, "Q").to_dict("index") if len(port) else {},
             "by_group": {f"{k[0]}|{k[1]}": {**v1.stats(g["pnl_pts"], g["pnl_atr"]),
                                             "random": v1.random_baseline_p(g)}
                          for k, g in port.groupby(["scale", "family"])},
             "exit_reasons": port["reason"].value_counts().to_dict() if len(port) else {},
             "choices": choices.to_dict("records")}
        fx = select(tr, Setup(*FIXED))
        fx = fx[fx["date"] >= "2023-01-01"]
        r["fixed_baseline_2023_on"] = {**v1.stats(fx["pnl_pts"], fx["pnl_atr"]), "random": v1.random_baseline_p(fx) if len(fx) else None}
        grid = pd.DataFrame([{"setup": s.key, **v1.stats(select(tr, s)["pnl_pts"], select(tr, s)["pnl_atr"]),
                              "mirror_exp_pts": float(select(tr, s)["mirror_pnl_pts"].mean()) if len(select(tr, s)) else np.nan}
                             for s in menu()])
        r["grid_summary"] = {"setups": int(len(grid)), "positive_exp": int((grid["exp_pts"] > 0).sum()),
                             "hit_ge_60": int((grid["hit"] >= 0.6).sum()),
                             "hit_ge_60_and_positive": int(((grid["hit"] >= 0.6) & (grid["exp_pts"] > 0)).sum()),
                             "beats_mirror": int((grid["exp_pts"] > grid["mirror_exp_pts"]).sum())}
        r["top_grid_in_sample"] = grid.sort_values("exp_pts", ascending=False).head(10).to_dict("records")
        grid.to_csv(out_dir / f"v2_grid_slip{slip}.csv", index=False)
        choices.to_csv(out_dir / f"v2_choices_slip{slip}.csv", index=False)
        port.to_csv(out_dir / f"v2_trades_slip{slip}.csv", index=False)
        tr.to_parquet(out_dir / f"v2_all_trades_slip{slip}.parquet", index=False)
        res[f"slip{slip}"] = r
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bars", type=Path, default=v1.REPO / "data/futures/derived/ES/ES_1m_volume_backadjust.parquet")
    ap.add_argument("--out", type=Path, default=HERE / "output")
    a = ap.parse_args(argv)
    res = run(a.bars, a.out)
    (a.out / "results_v2.json").write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
