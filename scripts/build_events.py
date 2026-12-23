"""Filings -> one table of results announcements.

Default: data/interim/results_events.parquet, everything before the hidden period.
--hidden: data/holdout/results_events.parquet. Prints counts only, never a date or a number.
Exit dates need a price calendar, so holdout.split_and_store() runs once prices are in.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from alphalens import events
from alphalens.config import ROOT, load_settings
from alphalens.filings import rows
from alphalens.index import members_on
from alphalens.sec import Client, filing_index, symbol_on

HIDDEN = "--hidden" in sys.argv
RAW = ROOT / ("data/holdout/sec" if HIDDEN else "data/raw/sec")
OUT = ROOT / ("data/holdout" if HIDDEN else "data/interim")


def read_rows(acc):
    """Plain lines of a filing, parsed once and cached. The full text wins over the start."""
    full, head = RAW / f"full/{acc}.txt", RAW / f"head/{acc}.txt"
    src = full if full.exists() else head
    cache = OUT / f"rows/{acc}.json"
    if cache.exists() and cache.stat().st_mtime >= src.stat().st_mtime:
        return json.loads(cache.read_text(encoding="utf-8"))
    r = rows(src.read_text(encoding="utf-8", errors="replace"))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r


def one(job):
    cik, quarter, filings = job
    return events.build(symbol_on, cik, quarter, [
        (a, t, events.read_filing(read_rows(a), quarter, t.normalize())) for a, t in filings])


def main():
    h = load_settings().holdout
    start, end = pd.Timestamp(h.start), pd.Timestamp(h.end)
    d = filing_index(Client(ROOT / "data/raw/sec"))
    d["ist"] = d["accepted_utc"].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    d = d[(d["ist"] >= start) if HIDDEN else (d["ist"] < start)]
    d = d[[(RAW / f"head/{a}.txt").exists() for a in d["accessionNumber"]]].sort_values("ist")
    d["q"] = (d["ist"].dt.normalize() - pd.offsets.QuarterEnd(1)).dt.normalize()
    jobs = [(c, q, list(zip(g["accessionNumber"], g["ist"]))) for (c, q), g in d.groupby(["cik", "q"])]
    with ProcessPoolExecutor(min(12, os.cpu_count() or 4), initializer=_worker, initargs=(HIDDEN,)) as ex:
        e = pd.DataFrame(list(ex.map(one, jobs, chunksize=4)))
    dated = e["announced_on"].notna()
    if HIDDEN:
        e = e[~dated | e["announced_on"].between(start, end)].copy()
        dated = e["announced_on"].notna()
    e["member"] = None
    e.loc[dated, "member"] = [members_on(s, t) for s, t in zip(e.loc[dated, "symbol"], e.loc[dated, "announced_on"])]
    e.loc[e["excluded"].isna() & (e["member"] == "no"), "excluded"] = "not in the Nifty 50 that day"
    e.loc[e["excluded"].isna() & (e["member"] == "no data"), "excluded"] = "no membership data for that day"
    e.loc[e["excluded"].isna() & events.odd_size(e), "excluded"] = "size of the numbers is doubtful"
    e["event_id"] = [f"{s}-{q:%Y-%m}" for s, q in zip(e["symbol"].fillna(e["cik"].astype(str)), e["quarter_end"])]
    # Clock times in filings are rare, so every event counts as public after that day's close.
    e["announced_at"] = e["announced_on"] + pd.Timedelta(hours=15, minutes=30)
    e.to_parquet(OUT / "results_events.parquet", index=False)
    print(len(e), "company-quarters,", int(e["excluded"].isna().sum()), "usable")
    print(e["excluded"].value_counts().to_string())


def _worker(hidden):
    """Windows starts workers without our arguments, so pass the folders on."""
    global RAW, OUT
    RAW = ROOT / ("data/holdout/sec" if hidden else "data/raw/sec")
    OUT = ROOT / ("data/holdout" if hidden else "data/interim")


if __name__ == "__main__":
    main()
