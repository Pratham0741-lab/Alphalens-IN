"""Download the start of each 6-K filed in a results season.

Default: filings before the hidden period, to data/raw/sec.
--hidden: filings of the hidden period, straight into data/holdout/sec. Only counts are printed.
Failures are listed so a rerun can retry them.
"""
import sys
import time
from pathlib import Path

import pandas as pd

from alphalens.config import ROOT, load_settings
from alphalens.sec import Client, filing_index, text_url

HEAD = 600_000


def season(day: pd.Timestamp) -> bool:
    """Filed 5 to 75 days after a quarter end. In 2020 COVID rules allowed longer."""
    q = (day - pd.offsets.QuarterEnd(startingMonth=3)).normalize()
    return 5 <= (day.normalize() - q).days <= (91 if day.year == 2020 else 75)


def wanted(client, hidden=False):
    s = load_settings()
    d = filing_index(client)
    ist = d["accepted_utc"].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    d = d.assign(accepted_ist=ist)
    start = pd.Timestamp(s.holdout.start)
    if hidden:      # copies reach SEC up to 12 days after the announcement
        d = d[(ist >= start) & (ist < pd.Timestamp(s.holdout.end) + pd.Timedelta(days=13))]
    else:
        d = d[(ist >= "2010-01-01") & (ist < start)]
    return d[d["accepted_ist"].map(season)].reset_index(drop=True)


# Results tables in these sit beyond the first 600 KB, so the whole text is needed.
FULL = ROOT / "config" / "sec_full_text.txt"


def full_list():
    lines = FULL.read_text(encoding="utf-8").split() if FULL.exists() else []
    return [tuple(x.split(":")) for x in lines]      # cik:accession


if __name__ == "__main__":
    hidden = "--hidden" in sys.argv
    c = Client(ROOT / "data/raw/sec")
    d = wanted(c, hidden)
    if hidden:      # more text at once, because nobody may look and fetch the rest later
        c.cache, HEAD = ROOT / "data/holdout/sec", 4_000_000
    print(len(d), "filings, about", round(d["size"].clip(upper=HEAD).sum() / 1e6), "MB", flush=True)
    bad, t0 = [], time.time()

    def one(r):
        try:
            c.get(text_url(r.cik, r.accessionNumber), f"head/{r.accessionNumber}.txt", HEAD)
        except Exception as e:
            bad.append((r.accessionNumber, repr(e)[:80]))

    c.map(one, list(d.itertuples()))

    def whole(x):
        try:
            c.get(text_url(int(x[0]), x[1]), f"full/{x[1]}.txt", 12_000_000)
        except Exception as e:
            bad.append((x[1], repr(e)[:80]))

    if not hidden:
        c.map(whole, full_list(), workers=4)
    print("done in", round(time.time() - t0), "s, failed", len(bad), bad[:10])
    sys.exit(bool(bad))
