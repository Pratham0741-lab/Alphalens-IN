"""Collect the public text for every result and hide names, places and dates. No returns are read here."""
import json
import os
from collections import defaultdict

import pandas as pd
from transformers import AutoTokenizer

from alphalens.config import ROOT, load_settings
from alphalens.holdout import assert_before_holdout, load_events
from alphalens.sec import Client, filing_index
from alphalens.text import first_words, hide, lower_use, prose, public_filings

OUT = ROOT / "data/interim/text"


def main():
    s = load_settings()
    e = load_events(s)[["event_id", "cik", "ticker", "announced_on", "entry_date"]]
    ix = filing_index(Client(ROOT / "data/raw/sec"))
    have = {p[:-5] for p in os.listdir(ROOT / "data/interim/rows")}
    ix = ix[ix.accessionNumber.isin(have)].copy()
    ix["et"] = ix.accepted_utc.dt.tz_convert("America/New_York").dt.tz_localize(None)
    raw, used, by_company = {}, {}, defaultdict(list)
    for r in e.itertuples():
        used[r.event_id] = public_filings(ix, r.cik, r.announced_on, r.entry_date)
        lines = [x for a in used[r.event_id] for x in json.loads((ROOT / f"data/interim/rows/{a}.json").read_text(encoding="utf-8"))]
        raw[r.event_id] = first_words(prose(lines))
        by_company[r.ticker] += raw[r.event_id]
    latest = ix[ix.accessionNumber.isin({a for v in used.values() for a in v})].et
    assert_before_holdout(latest, s)
    small = lower_use(by_company)
    english = {w for w in AutoTokenizer.from_pretrained("ProsusAI/finbert", local_files_only=True).get_vocab() if w.isalpha()}
    out = []
    for r in e.itertuples():
        text = [hide(p, small, english) for p in raw[r.event_id]]
        out.append({"event_id": r.event_id, "ticker": r.ticker, "announced_on": str(r.announced_on.date()),
                    "words": sum(len(p.split()) for p in raw[r.event_id]), "filings": used[r.event_id], "text": text})
    OUT.mkdir(exist_ok=True)
    (OUT / "texts.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    d = pd.DataFrame(out)
    d["ok"] = d.words >= 150
    test = d[d.announced_on >= "2014"]
    print("results with at least 150 words:", int(d.ok.sum()), "of", len(d), "| test years:", int(test.ok.sum()), "of", len(test))
    print(test.groupby("ticker").ok.agg(["sum", "size"]).T.to_string())
    print("filing times: latest used", latest.max())


if __name__ == "__main__":
    main()
