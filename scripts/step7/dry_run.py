"""The Step 7 code on invented prices with a known truth: python dry_run.py calm|usual|hidden [seed]. Real prices are never read.
calm: the size of moves never changes, so nobody can beat a constant. usual: sizes drift slowly, which is what HAR is made for.
hidden: a big move 60 days ago doubles the size now, which HAR's 22 days cannot see and 252 days can."""
import json
import sys
import time

import numpy as np
import pandas as pd
import torch

from alphalens.charts import years
from alphalens.moves import fit_har, har_forecast, qlike, table
try:
    from train import Windows, one, test_days
except ModuleNotFoundError:          # when run_step7.py borrows the invented prices
    from step7.train import Windows, one, test_days


def invented(kind, seed=0, shares=8, days=2900):
    rng, cal, parts = np.random.default_rng(seed), pd.bdate_range("2009-01-02", periods=days), []
    for i in range(shares):
        log, z, size = 0.0, rng.normal(size=days), np.full(days, 0.015)
        for t in range(days):
            if kind == "usual":
                log = 0.97 * log + rng.normal(0, 0.12)
                size[t] *= np.exp(log)
            elif kind == "hidden":
                jumps = (np.abs(z[max(t - 80, 0):max(t - 50, 0)]) > 2.6).any()
                size[t] *= 2.0 if jumps else 1.0
        close = 50 * np.exp(np.cumsum(z * size))
        before = np.r_[50, close[:-1]]
        wick = np.exp(np.abs(rng.normal(0, 0.4, (2, days))) * size)
        parts.append(pd.DataFrame({"date": cal, "open": before, "close": close, "high": np.maximum(before, close) * wick[0], "low": np.minimum(before, close) / wick[1],
                                   "volume": 1000, "ticker": f"S{i}", "split": 1.0, "dividend": 0.0}))
    return pd.concat(parts, ignore_index=True), cal.to_numpy("datetime64[ns]")


if __name__ == "__main__":
    kind, seed, start = sys.argv[1], int((sys.argv[2:] or [0])[0]), time.time()
    p, cal = invented(kind, seed)
    s, series = table(p, cal)
    year = 2019
    train, _, _ = years(s, cal, year, 20)
    ask = (s["entry_date"].dt.year == year).to_numpy()
    r, tr = one(Windows(s, series), s, cal, year, 0, ask), s[train]
    y, har = s.loc[ask, "target"], har_forecast(fit_har(tr), tr, s[ask])
    print(json.dumps({"kind": kind, "train": int(train.sum()), "epochs": r["epochs"], "check": np.round(r["errors"], 3).tolist(),
                      "patchtst": round(qlike(y, r["test"]).mean(), 4), "har": round(qlike(y, har).mean(), 4),
                      "constant": round(qlike(y, tr["target"].mean()).mean(), 4), "seconds": round(time.time() - start),
                      "gpu_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2)}))
