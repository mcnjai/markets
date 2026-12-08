"""Download raw per-contract futures data from Databento.

Three steps, each of which states its cost before spending anything:

    python -m data.futures.fetch contracts --root ES --max-cost 5
    python -m data.futures.fetch estimate  --root ES
    python -m data.futures.fetch download  --root ES --max-cost <dollars>

Downloads are on demand: pick schemas with --schemas and contracts with
--contracts (e.g. --contracts ESH2025 ESM2025). Files already downloaded are
skipped, and both steps print what the manifest says has been spent so far.

`contracts` pulls instrument definitions for the parent symbol (ES.FUT) over the
in-sample window and lists the outright contracts (calendar spreads are left
out). `estimate` asks Databento what each contract and schema would cost.
`download` re-checks that cost, refuses if it is over --max-cost, then saves one
file per contract and schema to data/futures/raw/<ROOT>/<schema>/<contract>.dbn.zst
and records each in data/futures/manifest/<ROOT>.json (which is committed).

Contracts are requested by Databento instrument_id, not by symbol, because CME
symbols repeat every ten years (ESH2 was March 2012 and March 2022).

Nothing is requested at or after data.holdout.HOLDOUT_START.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from data.holdout import HOLDOUT_START, IN_SAMPLE_START, check_end, check_frame
from data.futures.apikey import get_api_key

DATASET = "GLBX.MDP3"  # CME Globex MDP 3.0
DEFAULT_SCHEMAS = ["ohlcv-1m", "statistics"]
MONTH_CODES = "FGHJKMNQUVXZ"

FUTURES_DIR = Path(__file__).resolve().parent
RAW_DIR = FUTURES_DIR / "raw"
MANIFEST_DIR = FUTURES_DIR / "manifest"


# ---------------------------------------------------------------- helpers

def _client():
    import databento as db

    return db.Historical(get_api_key())


def _iso(ts: pd.Timestamp) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").isoformat()


def contract_name(root: str, expiration: pd.Timestamp) -> str:
    """ES + month code + four-digit year, e.g. ESH2022. Unambiguous, unlike ESH2."""
    exp = pd.Timestamp(expiration)
    return f"{root}{MONTH_CODES[exp.month - 1]}{exp.year}"


def load_manifest(root: str) -> dict:
    path = MANIFEST_DIR / f"{root}.json"
    if path.exists():
        return json.loads(path.read_text())
    return {
        "root": root,
        "dataset": DATASET,
        "in_sample_start": _iso(IN_SAMPLE_START),
        "holdout_start": _iso(HOLDOUT_START),
        "contracts": [],
        "files": {},
    }


def save_manifest(manifest: dict) -> None:
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    path = MANIFEST_DIR / f"{manifest['root']}.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=False) + "\n")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def contract_window(c: dict) -> tuple[pd.Timestamp, pd.Timestamp]:
    """In-sample slice of a contract's life: [max(listing, start), min(expiry, holdout))."""
    start = max(pd.Timestamp(c["activation"]), IN_SAMPLE_START)
    end = min(pd.Timestamp(c["expiration"]) + pd.Timedelta(minutes=1), HOLDOUT_START)
    return start, check_end(end)


# ---------------------------------------------------------------- steps

def cmd_contracts(root: str, max_cost: float) -> None:
    client = _client()
    parent = f"{root}.FUT"
    end = check_end(HOLDOUT_START)
    kw = dict(dataset=DATASET, start=IN_SAMPLE_START, end=end, symbols=[parent],
              stype_in="parent", schema="definition")
    cost = client.metadata.get_cost(**kw)
    print(f"Definitions for {parent} {IN_SAMPLE_START.date()} to {end}: ${cost:,.2f}")
    if cost > max_cost:
        raise SystemExit(f"Over --max-cost ${max_cost:,.2f}; nothing downloaded.")

    out = RAW_DIR / root / "definition" / f"{parent}.dbn.zst"
    out.parent.mkdir(parents=True, exist_ok=True)
    store = client.timeseries.get_range(**kw, path=out)
    df = check_frame(store.to_df())

    # Outrights only. Calendar spreads (instrument_class S) share the parent.
    fut = df[df["instrument_class"].astype(str) == "F"]
    fut = fut.sort_index().groupby("instrument_id").last().reset_index()
    contracts = []
    for row in fut.sort_values("expiration").itertuples():
        exp = pd.Timestamp(row.expiration).tz_convert("UTC")
        contracts.append({
            "contract": contract_name(root, exp),
            "raw_symbol": row.raw_symbol,
            "instrument_id": int(row.instrument_id),
            "activation": _iso(pd.Timestamp(row.activation)),
            "expiration": _iso(exp),
            "tick_size": float(row.min_price_increment),
            "multiplier": float(row.unit_of_measure_qty),
            "truncated_at_holdout": bool(exp >= HOLDOUT_START),
        })

    manifest = load_manifest(root)
    manifest["contracts"] = contracts
    manifest["files"][str(out.relative_to(FUTURES_DIR))] = _file_entry(out, "definition", cost, None)
    save_manifest(manifest)
    print(f"{len(contracts)} outright contracts:")
    for c in contracts:
        flag = "  (cut at holdout)" if c["truncated_at_holdout"] else ""
        print(f"  {c['contract']:9} {c['raw_symbol']:6} id={c['instrument_id']:<10} expires {c['expiration'][:10]}{flag}")


def _select(manifest: dict, only: list[str] | None) -> list[dict]:
    if not manifest["contracts"]:
        raise SystemExit("No contract list yet. Run the `contracts` step first.")
    if not only:
        return manifest["contracts"]
    known = {c["contract"] for c in manifest["contracts"]}
    unknown = sorted(set(only) - known)
    if unknown:
        raise SystemExit(f"Unknown contracts {unknown}; known: {sorted(known)}")
    return [c for c in manifest["contracts"] if c["contract"] in only]


def spent(manifest: dict) -> float:
    """Total estimated cost of every file recorded in the manifest."""
    return sum(f.get("cost_usd") or 0.0 for f in manifest["files"].values())


def _estimate(client, root: str, schemas: list[str], only: list[str] | None = None) -> list[dict]:
    manifest = load_manifest(root)
    rows = []
    for c in _select(manifest, only):
        start, end = contract_window(c)
        if start >= end:
            continue
        for schema in schemas:
            cost = client.metadata.get_cost(
                dataset=DATASET, start=start, end=end, symbols=[c["instrument_id"]],
                stype_in="instrument_id", schema=schema,
            )
            rows.append({**c, "schema": schema, "start": start, "end": end, "cost": cost})
    return rows


def _print_estimate(rows: list[dict]) -> float:
    by_schema: dict[str, float] = {}
    for r in rows:
        print(f"  {r['contract']:9} {r['schema']:11} {r['start'].date()} to {r['end'].date()}  ${r['cost']:8.2f}")
        by_schema[r["schema"]] = by_schema.get(r["schema"], 0.0) + r["cost"]
    for s, v in by_schema.items():
        print(f"Total {s}: ${v:,.2f}")
    total = sum(by_schema.values())
    print(f"Total: ${total:,.2f}")
    return total


def cmd_estimate(root: str, schemas: list[str], only: list[str] | None) -> None:
    manifest = load_manifest(root)
    rows = [r for r in _estimate(_client(), root, schemas, only) if not _have(manifest, r)]
    print(f"Spent so far on {root} (per manifest): ${spent(manifest):,.2f}. Not yet downloaded:")
    _print_estimate(rows)


def _file_entry(path: Path, schema: str, cost: float, contract: dict | None) -> dict:
    import databento as db

    return {
        "schema": schema,
        "contract": contract["contract"] if contract else None,
        "instrument_id": contract["instrument_id"] if contract else None,
        "bytes": path.stat().st_size,
        "sha256": _sha256(path),
        "cost_usd": round(cost, 4),
        "databento_client": db.__version__,
        "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def cmd_download(root: str, schemas: list[str], max_cost: float, only: list[str] | None) -> None:
    client = _client()
    manifest = load_manifest(root)
    print(f"Spent so far on {root} (per manifest): ${spent(manifest):,.2f}")
    rows = _estimate(client, root, schemas, only)
    todo = [r for r in rows if not _have(manifest, r)]
    print(f"{len(rows) - len(todo)} files already downloaded; {len(todo)} to fetch:")
    total = _print_estimate(todo)
    if total > max_cost:
        raise SystemExit(f"Estimate ${total:,.2f} is over --max-cost ${max_cost:,.2f}; nothing downloaded.")

    for r in todo:
        out = _path(root, r)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".part")
        store = client.timeseries.get_range(
            dataset=DATASET, start=r["start"], end=r["end"], symbols=[r["instrument_id"]],
            stype_in="instrument_id", schema=r["schema"], path=tmp,
        )
        check_frame(store.to_df())  # belt and braces: nothing inside the holdout
        tmp.rename(out)
        entry = _file_entry(out, r["schema"], r["cost"], r)
        entry.update(start=_iso(r["start"]), end=_iso(r["end"]))
        manifest["files"][str(out.relative_to(FUTURES_DIR))] = entry
        save_manifest(manifest)  # after every file, so a crash loses nothing
        print(f"  saved {out.relative_to(FUTURES_DIR)} ({entry['bytes']:,} bytes)")


def _path(root: str, r: dict) -> Path:
    return RAW_DIR / root / r["schema"] / f"{r['contract']}.dbn.zst"


def _have(manifest: dict, r: dict) -> bool:
    out = _path(manifest["root"], r)
    entry = manifest["files"].get(str(out.relative_to(FUTURES_DIR)))
    return bool(entry) and out.exists() and out.stat().st_size == entry["bytes"]


def cmd_verify(root: str) -> None:
    """Check every file in the manifest is present and unchanged."""
    manifest = load_manifest(root)
    bad = 0
    for rel, entry in manifest["files"].items():
        p = FUTURES_DIR / rel
        status = "missing" if not p.exists() else ("ok" if _sha256(p) == entry["sha256"] else "CHANGED")
        bad += status != "ok"
        print(f"  {status:8} {rel}")
    print("All files ok." if not bad else f"{bad} problem file(s).")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("contracts", "estimate", "download", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--root", default="ES")
        if name in ("estimate", "download"):
            p.add_argument("--schemas", nargs="+", default=DEFAULT_SCHEMAS)
            p.add_argument("--contracts", nargs="+", metavar="ESH2022",
                           help="only these contracts (default: all in the manifest)")
        if name in ("contracts", "download"):
            p.add_argument("--max-cost", type=float, required=name == "download", default=5.0,
                           help="refuse to spend more than this many US dollars")
    a = ap.parse_args(argv)
    if a.cmd == "contracts":
        cmd_contracts(a.root, a.max_cost)
    elif a.cmd == "estimate":
        cmd_estimate(a.root, a.schemas, a.contracts)
    elif a.cmd == "download":
        cmd_download(a.root, a.schemas, a.max_cost, a.contracts)
    else:
        cmd_verify(a.root)


if __name__ == "__main__":
    main()
