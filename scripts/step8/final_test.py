"""The one test of the final model on the hidden results.

python final_test.py check               shows what is ready; opens nothing
python final_test.py open <fingerprint>  opens the hidden results, once, and reports. Only after approval.
"""
import json
import sys

import numpy as np
import pandas as pd
import yaml

from alphalens.config import ROOT, load_settings
from alphalens.final import evaluate, mark, table_mark
from alphalens.holdout import classify, load_events, load_holdout, lock_mark

PRICES, OUT = ROOT / "data/holdout/us_daily.parquet", ROOT / "reports/final"


def earlier_results(s, root=ROOT):
    """Everything usable the companies announced before the hidden period, also the few whose trades reach into it."""
    r = pd.read_parquet(root / "data/interim/results_events.parquet")
    r = r[r["excluded"].isna()]
    return r[pd.to_datetime(r["announced_on"]) < pd.Timestamp(s.holdout.start)].copy()


def ready(s, lock, prices_file=PRICES):
    """Everything that can go wrong is checked before the hidden results are opened. Returns the problems."""
    bad = [f"{f} changed after the lock" for f, m in lock["files"].items() if mark(ROOT / f) != m]
    if table_mark(load_events(s), lock["visible_results"]["columns"]) != lock["visible_results"]["fingerprint"]:
        bad.append("the visible results changed after the lock")
    if not prices_file.exists():
        return bad + ["prices for the hidden period are not there yet"]
    p = pd.read_parquet(prices_file)
    cal = np.sort(p.loc[p["ticker"] == "EPI", "date"].to_numpy("datetime64[ns]"))
    if np.searchsorted(cal, np.datetime64(s.holdout.end), side="right") + s.trade.hold_days >= len(cal):
        bad.append("prices do not reach the last possible sale")
    if cal[0] > np.datetime64(s.holdout.start):
        bad.append("prices start too late")
    for t, g in p.groupby("ticker"):
        if not np.array_equal(np.sort(g["date"].to_numpy("datetime64[ns]")), cal):
            bad.append(f"{t} and EPI have different trading days")
    return bad


def main(what="check", approved=""):
    s = load_settings()
    lock = yaml.safe_load(s.paths.final_lock.read_text(encoding="utf-8"))
    bad = ready(s, lock)
    print(json.dumps({"fingerprint": lock_mark(s), "opened_before": s.paths.holdout_receipt.exists(), "problems": bad}))
    if what != "open":
        return
    if bad:
        raise SystemExit("refused: nothing was opened")
    cfg = yaml.safe_load((ROOT / "config/step3.yaml").read_text(encoding="utf-8"))
    hidden = load_holdout(s, approved)
    assert (classify(hidden, s) == "hidden").all()
    res, e = evaluate(lock["model"]["numbers"], hidden, earlier_results(s), pd.read_parquet(PRICES), cfg, s.trade.hold_days, lock["pass_mark"])
    res["lock"] = approved
    OUT.mkdir(parents=True, exist_ok=True)
    e.to_parquet(ROOT / "data/holdout/final_forecasts.parquet", index=False)
    (OUT / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    with open(ROOT / "reports/experiments.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"step": 8, "experiment": "final hidden test", **{k: res[k] for k in ("lock", "results", "bought", "verdict")},
                            "over_epi": res["runs"]["ridge@1"].get("over_epi_t")}) + "\n")
    print(json.dumps(res))


if __name__ == "__main__":
    main(*sys.argv[1:3])
