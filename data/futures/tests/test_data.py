"""Tests on synthetic bars; no Databento key or real data needed.

Run from the repo root: python -m pytest data
"""

import pandas as pd
import pytest

from data.holdout import HOLDOUT_START, HoldoutViolation, check_end, check_frame
from data.futures.continuous import build, choose_front
from data.futures.fetch import contract_name, contract_window


def _bars(contract, sessions, price, vols):
    """One bar per session at 10:00 New York, plus one at 15:59 for the roll gap."""
    rows = []
    for s, v in zip(sessions, vols):
        for hhmm in ("10:00", "15:59"):
            ts = pd.Timestamp(f"{s} {hhmm}", tz="America/New_York").tz_convert("UTC")
            rows.append(dict(ts_event=ts, open=price, high=price + 1, low=price - 1, close=price, volume=v, contract=contract))
    return rows


SESSIONS = ["2022-03-07", "2022-03-08", "2022-03-09", "2022-03-10", "2022-03-11"]
CONTRACTS = pd.DataFrame([
    {"contract": "ESH2022", "expiration": "2022-03-18T13:30:00+00:00"},
    {"contract": "ESM2022", "expiration": "2022-06-17T13:30:00+00:00"},
])
# ESM2022 overtakes ESH2022 on volume on 03-09.
BARS = pd.DataFrame(
    _bars("ESH2022", SESSIONS, 4000.0, [900, 800, 300, 200, 100])
    + _bars("ESM2022", SESSIONS, 3990.0, [100, 200, 700, 800, 900])
)


def test_holdout_refuses_requests_past_cutoff():
    check_end("2026-03-31T21:00:00Z")
    with pytest.raises(HoldoutViolation):
        check_end("2026-04-01")


def test_holdout_cutoff_is_end_of_march_31_cme_session():
    assert HOLDOUT_START.tz_convert("America/New_York") == pd.Timestamp("2026-03-31 17:00", tz="America/New_York")


def test_check_frame_raises_on_holdout_rows():
    df = pd.DataFrame({"ts": [HOLDOUT_START - pd.Timedelta(minutes=1), HOLDOUT_START]})
    with pytest.raises(HoldoutViolation):
        check_frame(df, "ts")
    check_frame(df.iloc[:1], "ts")


def test_contract_names_are_unambiguous():
    assert contract_name("ES", pd.Timestamp("2022-03-18")) == "ESH2022"
    assert contract_name("ES", pd.Timestamp("2025-12-19")) == "ESZ2025"


def test_contract_window_is_clipped_to_in_sample():
    start, end = contract_window({"activation": "2021-03-19T13:30:00+00:00", "expiration": "2026-06-18T13:30:00+00:00"})
    assert start == pd.Timestamp("2022-01-01", tz="UTC") and end == HOLDOUT_START


def test_volume_roll_uses_previous_session_only():
    front = choose_front(BARS, CONTRACTS, "volume")
    # ESM leads on 03-09, so the roll happens on 03-10, not 03-09.
    assert list(front.values) == ["ESH2022", "ESH2022", "ESH2022", "ESM2022", "ESM2022"]


def test_calendar_roll():
    front = choose_front(BARS, CONTRACTS, "calendar", days_before=8)
    # Expiry date 2022-03-18 minus 8 days = 03-10, so 03-10 is the first ESM session.
    assert list(front.values) == ["ESH2022", "ESH2022", "ESH2022", "ESM2022", "ESM2022"]


def test_backadjust_removes_the_roll_gap():
    front = choose_front(BARS, CONTRACTS, "volume")
    raw, rolls = build(BARS, front, "none")
    adj, _ = build(BARS, front, "backadjust")
    assert len(rolls) == 1 and rolls.iloc[0]["gap"] == -10.0
    assert raw["close"].diff().abs().max() == 10.0  # raw series jumps at the roll
    assert adj["close"].diff().abs().max() == 0.0   # adjusted series does not
    assert adj["close"].iloc[-1] == raw["close"].iloc[-1]  # latest prices are real


def test_ratio_adjust_preserves_returns():
    front = choose_front(BARS, CONTRACTS, "volume")
    adj, rolls = build(BARS, front, "ratio")
    assert adj["close"].iloc[0] == pytest.approx(4000.0 * 3990.0 / 4000.0)


def test_contract_filter_and_spend():
    from data.futures.fetch import _select, spent

    m = {"contracts": [{"contract": "ESH2022"}, {"contract": "ESM2022"}],
         "files": {"a": {"cost_usd": 1.25}, "b": {"cost_usd": 0.5}}}
    assert [c["contract"] for c in _select(m, ["ESM2022"])] == ["ESM2022"]
    assert len(_select(m, None)) == 2
    with pytest.raises(SystemExit):
        _select(m, ["ESZ2099"])
    assert spent(m) == 1.75
