"""US share prices: raw prices, checked splits and dividends, and trade returns."""
import json
from pathlib import Path

import pandas as pd
import yaml

from .config import ROOT

SMALLEST = 0.0004  # price steps below this are rounding, not dividends


def config(root: Path = ROOT) -> dict:
    return yaml.safe_load((root / "config" / "us_prices.yaml").read_text(encoding="utf-8"))


def _bars(node):
    """The first list of daily bars inside a provider reply."""
    if isinstance(node, list) and node and isinstance(node[0], dict) and "close" in node[0]:
        return node
    for x in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
        if (found := _bars(x)) is not None:
            return found
    return None


def read_export(path: Path) -> pd.DataFrame:
    """A Firecrawl job export -> one row per ticker and day, as the provider sent it."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ops = data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list))
    parts = [pd.DataFrame(b).assign(ticker=o["tag"]) for o in ops if (b := _bars(o))]
    d = pd.concat(parts, ignore_index=True)
    d["date"] = pd.to_datetime(d["date"])
    return d


def with_actions(d: pd.DataFrame, splits: dict, fixes: dict) -> pd.DataFrame:
    """One ticker's bars plus `split` and `dividend`, taken from the adjusted price, then corrected."""
    d = d.sort_values("date").reset_index(drop=True)
    if d["date"].duplicated().any():
        raise ValueError("duplicate days")
    known = {pd.Timestamp(k) for k in (*splits, *fixes)}
    if missing := known - set(d["date"]):
        raise ValueError(f"split or dividend fix on a day without a price: {sorted(missing)}")
    split = d["date"].map({pd.Timestamp(k): float(v) for k, v in splits.items()}).fillna(1.0)
    factor, before = d["adjusted_close"] / d["close"], d["close"].shift()
    share = 1 - factor.shift() / factor * split  # part of yesterday's price paid out today
    if (share < -0.003).any():
        raise ValueError(f"unexplained price step on {d['date'][share < -0.003].dt.date.tolist()}")
    d["split"], d["dividend"] = split, (share * before).where(share > SMALLEST, 0.0).fillna(0.0)
    for day, amount in fixes.items():
        d.loc[d["date"] == pd.Timestamp(day), "dividend"] = float(amount)
    return d.drop(columns="adjusted_close")


def trade_days(calendar: pd.DatetimeIndex, announced_on, hold: int):
    """Entry: first US session on a later day. Exit: `hold` sessions after it. NaT if unknown."""
    i = calendar.searchsorted(pd.Timestamp(announced_on).normalize(), side="right")
    return (calendar[i] if i < len(calendar) else pd.NaT,
            calendar[i + hold] if i + hold < len(calendar) else pd.NaT)


def trade_return(d: pd.DataFrame, entry, exit_) -> float:
    """Open-to-open return before costs. `d` is one ticker indexed by day.

    Dividends count when the share was held overnight into the ex-date; they are not reinvested.
    """
    held = d.loc[entry:exit_].iloc[1:]
    shares, cash = 1.0, 0.0
    for s, div in zip(held["split"], held["dividend"]):
        cash += shares * div  # paid on the shares owned before today's split
        shares *= s
    return (shares * d.at[exit_, "open"] + cash) / d.at[entry, "open"] - 1
