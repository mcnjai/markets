"""The out-of-sample holdout, in one place.

Everything at or after HOLDOUT_START is held back for out-of-sample tests. It is
not downloaded, not loaded and not looked at during research. See data/README.md.

The cutoff is the close of the CME Globex session for Tuesday 2026-03-31
(17:00 New York = 21:00 UTC). Cutting at midnight UTC instead would leak the
first three hours of the 2026-04-01 session, which opens at 18:00 New York on
the 31st.
"""

from __future__ import annotations

import pandas as pd

# In-sample window (UTC). End is exclusive, matching Databento's `end`.
IN_SAMPLE_START = pd.Timestamp("2022-01-01T00:00:00Z")
HOLDOUT_START = pd.Timestamp("2026-03-31T21:00:00Z")


class HoldoutViolation(RuntimeError):
    """Raised when code asks for, or finds, data inside the holdout."""


def check_end(end: pd.Timestamp | str) -> pd.Timestamp:
    """Refuse any request whose (exclusive) end goes past the holdout start."""
    end = pd.Timestamp(end)
    end = end.tz_localize("UTC") if end.tzinfo is None else end.tz_convert("UTC")
    if end > HOLDOUT_START:
        raise HoldoutViolation(
            f"end {end} is after the holdout start {HOLDOUT_START}; "
            "data from then on is reserved for out-of-sample tests"
        )
    return end


def check_frame(df: pd.DataFrame, ts_col: str | None = None) -> pd.DataFrame:
    """Raise if any row is stamped at or after the holdout start.

    Uses the index when ts_col is None (Databento's to_df() indexes by ts_recv
    or ts_event). Raising rather than trimming is deliberate: holdout rows
    showing up means something upstream is wrong.
    """
    ts = df.index if ts_col is None else df[ts_col]
    ts = pd.to_datetime(ts, utc=True)
    if len(ts) and ts.max() >= HOLDOUT_START:
        n = int((ts >= HOLDOUT_START).sum())
        raise HoldoutViolation(f"{n} rows are inside the holdout (from {HOLDOUT_START})")
    return df
