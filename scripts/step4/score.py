"""Compare what was read from the scans with the numbers printed in the filing: python score.py practice|test"""
import hashlib
import json
import sys

import pandas as pd

from alphalens.config import ROOT
from alphalens.scans import read

IN = ROOT / "data/interim/scans"
LOG = ROOT / "reports/step4/test_runs.jsonl"
READER = ("src/alphalens/scans.py", "src/alphalens/results.py", "scripts/step4/ocr_pages.py")


def fingerprint():
    return hashlib.sha256(b"".join((ROOT / f).read_bytes() for f in READER)).hexdigest()[:16]


def score(group):
    out = []
    for m in json.loads((IN / "truth.json").read_text(encoding="utf-8"))["pages"]:
        if m["set"] != group:
            continue
        got = read(json.loads((IN / f"ocr/{m['name']}.json").read_text(encoding="utf-8")), pd.Timestamp(m["quarter"]))
        for f, pair in m["truth"].items():
            for col, true in enumerate(pair):
                g = got.get((f, col), {"value": None, "use": False, "why": ["not found"], "confirmed": False})
                v = g["value"]
                same = v is not None and (abs(v) == abs(true) if f == "tax" else v == true)
                out.append({"page": m["name"], "company": m["company"], "number": f, "column": ["this quarter", "last year"][col],
                            "true": true, "read": v, "right": same, "used": g["use"], "sum_confirms": g["confirmed"],
                            "why_not_used": ", ".join(g["why"])})
    return pd.DataFrame(out)


if __name__ == "__main__":
    d = score(sys.argv[1])
    d.to_csv(IN / f"score_{sys.argv[1]}.csv", index=False)
    if sys.argv[1] == "test":            # every look at the test pages is written down
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"reader": fingerprint(), "at": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", "numbers": len(d),
                                "right": int(d.right.sum()), "used": int(d.used.sum()),
                                "wrong_among_used": int((d.used & ~d.right).sum())}) + "\n")
    pd.set_option("display.width", 220, "display.max_rows", 200)
    print(d.groupby("company").agg(numbers=("right", "size"), right=("right", "sum"), used=("used", "sum")).to_string())
    print(f"right {d.right.sum()} of {len(d)} ({d.right.mean():.1%}); used {d.used.sum()}, wrong among used {(d.used & ~d.right).sum()}; "
          f"wrong and held back {(~d.used & ~d.right).sum()}; right but held back {(~d.used & d.right).sum()}")
    print(d[~(d.right & d.used)].drop(columns="company").to_string())
