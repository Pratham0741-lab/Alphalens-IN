"""How often does the pass mark pass? 16 invented results a year, built from visible Step 3 returns with a known edge.
Whole visible quarters are drawn, four a year, four results from each; about 57% are bought at random, as the model did."""
import json

import numpy as np
import pandas as pd

from alphalens.config import ROOT
from alphalens.final import average_range
from alphalens.report import mean_range

d = pd.read_parquet(ROOT / "data/interim/step3_forecasts.parquet")
v, extra = (d["over_1"] - d["over_1"].mean()).to_numpy(), float((d["over_1"] - d["over_2"]).mean())
groups = list(d.groupby(pd.PeriodIndex(d["entry_date"], freq="Q").astype(str)).indices.values())
groups, rng, days = [g for g in groups if len(g) >= 4], np.random.default_rng(8), pd.to_datetime(["2020-01-15", "2020-04-15", "2020-07-15", "2020-10-15"]).repeat(4)
out, times = {}, 1500
for edge in (0.0, 0.01, 0.02, 0.04, 0.06, 0.08):
    old = new = few = bought = 0
    for _ in range(times):
        x = np.concatenate([v[rng.permutation(groups[rng.integers(len(groups))])[:4]] for _ in range(4)]) + edge
        b = rng.random(16) < d["buy_ridge"].mean()
        bought += b.sum()
        if b.sum() < 5 or days[b].nunique() < 3:
            few += 1
            continue
        one = all(mean_range(x[b] - k, days[b], times=400)[1] > 0 for k in (0, extra))
        old, new = old + one, new + (one and average_range(x[b] - extra)[1] > 0)
    out[edge] = {"step3_mark": round(old / times, 3), "final_mark": round(new / times, 3), "too_few": round(few / times, 3), "bought": round(bought / times, 1)}
print(json.dumps(out))
