"""Random trades must lose about their costs, and the backtester must agree with the dataset.

A random share on a random day should, before costs, match the average of all our shares over the same
days. So its return after costs, minus that average, should equal minus the costs. No event signal is used.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from alphalens.backtest import books, plan, run
from alphalens.config import ROOT, load_settings
from alphalens.costs import Costs
from alphalens.holdout import load_events
from alphalens.report import mean_range

TRADES, SEED = 20000, 20261222


def load():
    p = pd.read_parquet(ROOT / "data/prices/us_daily.parquet")
    return p, p.loc[p["ticker"] == "EPI", "date"].sort_values().to_numpy("datetime64[ns]")


def one(times):
    p, cal = load()
    shares = [t for t in p["ticker"].unique() if t != "EPI"]
    rng = np.random.default_rng(SEED + times)
    first = int(np.searchsorted(cal, np.datetime64("2010-02-01")))
    k = rng.integers(first, len(cal) - 21, TRADES)
    by = books(p)

    def gross(t):  # open-to-open return from every day, NaN when the share is not there
        b = by[t]
        r = np.full(len(cal), np.nan)
        for i in range(first, len(cal) - 20):
            a, z, note = plan(b, cal, cal[i], 20)
            if a is not None and not note:
                r[i] = ((b.grow[z] * b.open[z] + b.paid[z] - b.paid[a]) / b.grow[a]) / b.open[a] - 1
        return r

    g = pd.DataFrame({t: gross(t) for t in (*shares, "EPI")})
    names = np.array(shares)
    there = g[shares].notna().to_numpy()
    who = [rng.choice(names[there[i]]) for i in k]
    d = pd.DataFrame({"event_id": np.arange(TRADES), "ticker": who, "entry_date": pd.DatetimeIndex(cal[k]),
                      "known_at": pd.DatetimeIndex(cal[k - 1])})
    c = Costs.load(times)
    trades, _, _ = run(d, p, c, cal)
    trades = trades.set_index("event_id")
    at = pd.Series(k).loc[trades.index].to_numpy()
    peers, fund = g[shares].mean(axis=1).to_numpy()[at], g["EPI"].to_numpy()[at]
    cost = trades["gross_return"] - trades["net_return"]
    out = {"slippage": times, "trades": len(trades), "average_cost": float(cost.mean()),
           "net_minus_peers": mean_range(trades["net_return"] - peers, trades["entry_date"]),
           "gross_minus_peers": mean_range(trades["gross_return"] - peers, trades["entry_date"]),
           "net_minus_fund": mean_range(trades["net_return"] - fund, trades["entry_date"]),
           "cost_by_share": cost.groupby(trades["ticker"]).mean().round(5).to_dict()}
    lo, hi = out["net_minus_peers"][1:]
    out["passed"] = bool(lo <= -out["average_cost"] <= hi)
    return out


def same_as_dataset():
    """Every stored event through the backtester. Prints only the size of the disagreement."""
    p, cal = load()
    e = load_events(load_settings())
    d = e[["event_id", "ticker", "entry_date"]].assign(known_at=e["announced_at"])
    t, skipped, _ = run(d, p, Costs.load(1), cal)
    m = t.merge(e, on="event_id", suffixes=("", "_stored"))
    return {"events": len(e), "traded": len(t), "skipped": len(skipped), "notes": int((t["note"] != "").sum()),
            "exit_days_differ": int((m["exit_date"] != m["exit_date_stored"]).sum()),
            "largest_gross_difference": float((m["gross_return"] - m["gross_return_stored"]).abs().max()),
            "costs_always_positive": bool((t["net_return"] < t["gross_return"]).all())}


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        same = ex.submit(same_as_dataset)
        res = {"random_trades": list(ex.map(one, (1, 2, 3))), "dataset": same.result()}
    out = ROOT / "reports/step2/checks.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["dataset"]))
    for r in res["random_trades"]:
        print(json.dumps({k: [round(x, 5) for x in v] if isinstance(v, tuple) else v for k, v in r.items()}))
