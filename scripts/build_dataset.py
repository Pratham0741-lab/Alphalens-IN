"""Prices + results -> the event dataset, with the hidden period stored apart.

Writes data/prices/us_daily.parquet, data/events/events.parquet (visible) and
data/holdout/events.parquet (hidden: only the count is printed).
"""
import pandas as pd

from alphalens import prices
from alphalens.config import ROOT, load_settings
from alphalens.holdout import assert_before_holdout, split_and_store


def main():
    s, cfg = load_settings(), prices.config()
    raw = pd.concat([prices.read_export(ROOT / f) for f in cfg["files"]], ignore_index=True)
    wanted = {*cfg["tickers"].values(), cfg["benchmark"]}
    raw = raw[raw["ticker"].isin(wanted)]
    if gone := wanted - set(raw["ticker"]):
        raise SystemExit(f"no prices for {sorted(gone)}")
    assert_before_holdout(raw["date"], s)
    fixes = cfg["dividend_fixes"]
    p = pd.concat([prices.with_actions(g, cfg["splits"].get(t, {}), fixes.get(t, {}))
                   for t, g in raw.groupby("ticker")], ignore_index=True)
    out = ROOT / "data/prices/us_daily.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    p.to_parquet(out, index=False)
    by = {t: g.set_index("date") for t, g in p.groupby("ticker")}
    bench = by[cfg["benchmark"]]

    e = pd.read_parquet(ROOT / "data/interim/results_events.parquet")
    e = e[e["excluded"].isna()].copy()
    e["ticker"] = e["symbol"].map(cfg["tickers"])
    days = [prices.trade_days(bench.index, a, s.trade.hold_days) for a in e["announced_on"]]
    e["entry_date"], e["exit_date"] = [d[0] for d in days], [d[1] for d in days]
    listed = [pd.isna(x) or (a in by[t].index and x in by[t].index)
              for t, a, x in zip(e["ticker"], e["entry_date"], e["exit_date"])]
    lost = e.loc[[not x for x in listed], "event_id"].tolist()
    e = e[listed].copy()
    known = e["exit_date"].notna()
    for name, book in (("gross_return", None), ("benchmark_return", bench)):
        e[name] = float("nan")
        e.loc[known, name] = [prices.trade_return(by[t] if book is None else book, a, x) for t, a, x in
                              zip(e.loc[known, "ticker"], e.loc[known, "entry_date"], e.loc[known, "exit_date"])]
    # Hidden events are only passed through to their own folder. Their trades are priced in Step 8.
    h = pd.read_parquet(ROOT / "data/holdout/results_events.parquet")
    h = h[h["excluded"].isna()].copy()
    h["ticker"] = h["symbol"].map(cfg["tickers"])
    both = pd.concat([e, h], ignore_index=True)
    for c in ("entry_date", "exit_date"):
        both[c] = pd.to_datetime(both[c])
    print("no US price left:", lost)
    print(split_and_store(both, s))


if __name__ == "__main__":
    main()
