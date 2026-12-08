"""Build continuous futures series from the raw per-contract 1-minute bars.

    python -m data.futures.continuous --root ES --roll volume --adjust none
    python -m data.futures.continuous --root ES --roll calendar --days-before 8 --adjust backadjust

Output goes to data/futures/derived/<ROOT>/ (gitignored): a Parquet file of
1-minute bars with a `contract` column, and a CSV roll table next to it.

Roll rules (both decided without look-ahead):
- volume:   trade the contract that had the most volume in the *previous* CME
            session. Rolls only forward (never back to an earlier expiry).
- calendar: roll a fixed number of calendar days before expiry. ES liquidity
            usually moves about 8 days before expiry (the Thursday of the week
            before).

Adjustments:
- none:       raw prices, with a jump at each roll. Best for anything about
              levels (time at price, volume profile) and for checking fills.
- backadjust: subtract each roll gap from all earlier prices. Point ranges and
              point P&L are preserved; old price levels are not real. Note that
              this rewrites history every time a new roll is added.
- ratio:      scale earlier prices by each roll's ratio. Percentage returns are
              preserved; point ranges are not.

The roll gap is measured at the last minute of the session before the roll in
which both contracts traded, so it uses only prices known at that time.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from data.holdout import check_frame
from data.futures.fetch import FUTURES_DIR, RAW_DIR, load_manifest

NY = "America/New_York"


def _session(ts: pd.Series) -> pd.Series:
    ny = pd.to_datetime(ts, utc=True).dt.tz_convert(NY)
    return (ny + pd.Timedelta(hours=6)).dt.normalize().dt.tz_localize(None)


def load_bars(root: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """All raw 1-minute bars for a root, plus the contract table from the manifest."""
    import databento as db

    manifest = load_manifest(root)
    contracts = pd.DataFrame(manifest["contracts"])
    frames = []
    for c in manifest["contracts"]:
        path = RAW_DIR / root / "ohlcv-1m" / f"{c['contract']}.dbn.zst"
        if not path.exists():
            continue
        df = db.DBNStore.from_file(path).to_df().reset_index()
        df["contract"] = c["contract"]
        frames.append(df[["ts_event", "open", "high", "low", "close", "volume", "contract"]])
    if not frames:
        raise SystemExit(f"No ohlcv-1m files for {root}. Run data.futures.fetch download first.")
    bars = pd.concat(frames, ignore_index=True)
    return check_frame(bars, "ts_event"), contracts


def choose_front(bars: pd.DataFrame, contracts: pd.DataFrame, roll: str, days_before: int = 8) -> pd.Series:
    """Front contract for each session date, as a Series indexed by session date."""
    bars = bars.assign(session=_session(bars["ts_event"]))
    sessions = pd.Index(sorted(bars["session"].unique()), name="session")
    exp = contracts.set_index("contract")["expiration"].map(lambda s: pd.Timestamp(s).tz_convert(NY).tz_localize(None))
    order = list(exp.sort_values().index)

    if roll == "calendar":
        out = {}
        for s in sessions:
            live = [c for c in order if exp[c].normalize() - pd.Timedelta(days=days_before) > s]
            out[s] = live[0] if live else order[-1]
        return pd.Series(out, name="contract").rename_axis("session")

    if roll != "volume":
        raise ValueError(f"unknown roll rule {roll!r}")
    vol = bars.pivot_table(index="session", columns="contract", values="volume", aggfunc="sum").reindex(sessions).fillna(0)
    prev_leader = vol.idxmax(axis=1).shift(1)  # yesterday's leader: no look-ahead
    out, current = {}, None
    for s in sessions:
        live = [c for c in order if exp[c] > s]
        if current is None:
            current = live[0]  # first session has no "yesterday": nearest unexpired
        else:
            cand = prev_leader.get(s)
            if isinstance(cand, str) and order.index(cand) > order.index(current):
                current = cand  # forward only
        if exp[current] <= s and live:  # never hold through expiry
            current = live[0]
        out[s] = current
    return pd.Series(out, name="contract").rename_axis("session")


def build(bars: pd.DataFrame, front: pd.Series, adjust: str = "none") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Stitch bars from the chosen contract each session, then adjust for roll gaps."""
    bars = bars.assign(session=_session(bars["ts_event"]))
    wanted = front.rename("front").reset_index()
    cont = bars.merge(wanted, on="session")
    cont = cont[cont["contract"] == cont["front"]].drop(columns="front").sort_values("ts_event").reset_index(drop=True)

    rolls = []
    sessions = list(front.index)
    for prev_s, s in zip(sessions, sessions[1:]):
        old, new = front[prev_s], front[s]
        if old == new:
            continue
        day = bars[bars["session"] == prev_s]
        a = day[day["contract"] == old].set_index("ts_event")["close"]
        b = day[day["contract"] == new].set_index("ts_event")["close"]
        both = a.index.intersection(b.index)
        if len(both):
            t = both.max()
            pa, pb = a[t], b[t]
        else:  # no common minute: fall back to each contract's last close that session
            t = None
            pa, pb = (a.iloc[-1] if len(a) else float("nan")), (b.iloc[-1] if len(b) else float("nan"))
        rolls.append({"roll_session": s, "from": old, "to": new, "measured_at": t,
                      "old_close": pa, "new_close": pb, "gap": pb - pa, "ratio": pb / pa})
    rolls = pd.DataFrame(rolls, columns=["roll_session", "from", "to", "measured_at", "old_close", "new_close", "gap", "ratio"])

    px = ["open", "high", "low", "close"]
    if adjust == "backadjust":
        for r in rolls.itertuples():
            if pd.notna(r.gap):
                cont.loc[cont["session"] < r.roll_session, px] += r.gap
    elif adjust == "ratio":
        for r in rolls.itertuples():
            if pd.notna(r.ratio):
                cont.loc[cont["session"] < r.roll_session, px] *= r.ratio
    elif adjust != "none":
        raise ValueError(f"unknown adjustment {adjust!r}")
    return cont, rolls


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="ES")
    ap.add_argument("--roll", choices=["volume", "calendar"], default="volume")
    ap.add_argument("--days-before", type=int, default=8)
    ap.add_argument("--adjust", choices=["none", "backadjust", "ratio"], default="none")
    a = ap.parse_args(argv)

    bars, contracts = load_bars(a.root)
    front = choose_front(bars, contracts, a.roll, a.days_before)
    cont, rolls = build(bars, front, a.adjust)
    tag = f"{a.root}_1m_{a.roll}{a.days_before if a.roll == 'calendar' else ''}_{a.adjust}"
    out = FUTURES_DIR / "derived" / a.root
    out.mkdir(parents=True, exist_ok=True)
    cont.to_parquet(out / f"{tag}.parquet", index=False)
    rolls.to_csv(out / f"{tag}_rolls.csv", index=False)
    print(f"{len(cont):,} bars, {len(rolls)} rolls -> {out / tag}.parquet")


if __name__ == "__main__":
    main()
