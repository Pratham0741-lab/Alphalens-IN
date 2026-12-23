"""Step 8: the final model as plain numbers, and the one test of it."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from .backtest import run
from .costs import Costs
from .features import NAMES, results_features
from .prices import trade_days, trade_return
from .report import difference_range, mean_range, summary
from .walkforward import Prepared, fit_ridge


def mark(path: Path) -> str:
    """Fingerprint of a text file, the same whatever the line endings."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def table_mark(d: pd.DataFrame, columns) -> str:
    """Fingerprint of the contents of a table."""
    return hashlib.sha256(d[list(columns)].to_csv(index=False, float_format="%.10g").encode()).hexdigest()


def fit_final(events: pd.DataFrame, calendar, start, cfg: dict) -> dict:
    """The Step 3 ridge, fitted once on trades that ended at least `gap_days` trading days before the hidden start."""
    e = events.sort_values(["announced_on", "event_id"]).reset_index(drop=True)
    e = e.merge(results_features(e, not_comparable=cfg["not_comparable"]), left_on="event_id", right_index=True)
    last = pd.Timestamp(calendar[int(np.searchsorted(calendar, np.datetime64(start))) - cfg["training"]["gap_days"]])
    train = e[e["exit_date"] <= last]
    y = train["gross_return"] - train["benchmark_return"]
    y, prep = y.clip(*y.quantile(cfg["clip"])).to_numpy(), Prepared(train[NAMES], cfg["clip"])
    m = fit_ridge(prep(train[NAMES]), y, cfg["experiments"]["ridge"]["strengths"])
    number = lambda s: {k: float(s[k]) for k in NAMES}
    return {"trained_on": len(train), "first_result": str(train["announced_on"].min().date()), "last_sale": str(train["exit_date"].max().date()),
            "strength": m.strength, "low": number(prep.low), "high": number(prep.high), "middle": number(prep.middle), "scale": number(prep.scale),
            "weights": dict(zip(NAMES, map(float, m.coef_))), "constant": float(m.intercept_), "buy_above": float(np.median(m.predict(prep(train[NAMES]))))}


def forecast(model: dict, x: pd.DataFrame) -> pd.Series:
    """The forecast from the locked numbers alone."""
    col = lambda k: pd.Series(model[k])[NAMES]
    z = (x[NAMES].clip(col("low"), col("high"), axis=1).fillna(col("middle")) - col("middle")) / col("scale")
    return z @ col("weights") + model["constant"]


def average_range(v, level=0.95):
    """Average and its range by Student's t, trade by trade: honest for few trades."""
    v = np.asarray(v, float)
    half = stats.t.ppf((1 + level) / 2, len(v) - 1) * v.std(ddof=1) / len(v) ** 0.5 if len(v) > 1 else np.inf
    return float(v.mean()), float(v.mean() - half), float(v.mean() + half)


def passes(values, dates, least_trades: int, least_quarters: int):
    """True or False, or None when there are too few trades to judge. Both ranges must be above zero."""
    if len(values) < least_trades or pd.PeriodIndex(pd.to_datetime(dates), freq="Q").nunique() < least_quarters:
        return None
    return bool(mean_range(values, dates)[1] > 0 and average_range(values)[1] > 0)


def add_trades(e: pd.DataFrame, prices: pd.DataFrame, hold: int) -> pd.DataFrame:
    """Entry and exit days, and returns before costs of the share and of EPI. Nothing that cannot be traded is priced."""
    by, e = {t: g.set_index("date").sort_index() for t, g in prices.groupby("ticker")}, e.copy()
    days = [trade_days(by["EPI"].index, a, hold) for a in e["announced_on"]]
    e["entry_date"], e["exit_date"] = pd.to_datetime([d[0] for d in days]), pd.to_datetime([d[1] for d in days])
    if e["exit_date"].isna().any():
        raise ValueError("prices do not reach the last sale")
    e["benchmark_return"] = [trade_return(by["EPI"], a, x) for a, x in zip(e["entry_date"], e["exit_date"])]
    return e


def evaluate(model: dict, hidden: pd.DataFrame, history: pd.DataFrame, prices: pd.DataFrame, cfg: dict, hold: int, rule: dict):
    """hidden: results to trade. history: the same companies' earlier results, used for the inputs only."""
    whole = pd.concat([history, hidden], ignore_index=True)
    x = results_features(whole, not_comparable=cfg["not_comparable"]).loc[hidden["event_id"]]
    e = add_trades(hidden, prices, hold).sort_values(["announced_on", "event_id"]).reset_index(drop=True)
    e["forecast"] = forecast(model, x).loc[e["event_id"]].to_numpy()
    e["buy"], cal = e["forecast"] > model["buy_above"], np.sort(prices.loc[prices["ticker"] == "EPI", "date"].to_numpy("datetime64[ns]"))
    res = {"results": len(e), "bought": int(e["buy"].sum()), "runs": {}}
    for times in cfg["slippage"]:
        decide = e[["event_id", "ticker", "entry_date"]].assign(known_at=e["announced_at"])
        trades, skipped, _ = run(decide, prices, Costs.load(times), cal, hold)
        net = trades.set_index("event_id")["net_return"].reindex(e["event_id"]).to_numpy()
        over = e[f"over_{times}"] = net - e["benchmark_return"].to_numpy()
        for name, chosen in (("ridge", e["buy"].to_numpy()), ("buy_all", np.ones(len(e), bool))):
            m = chosen & np.isfinite(over)
            r = {"skipped": int((chosen & ~m).sum())}
            if m.sum() >= 2:
                tr, _, acc = run(decide[m], prices, Costs.load(times), cal, hold)
                r |= {**summary(tr, acc), "over_epi_quarters": mean_range(over[m], e.loc[m, "entry_date"]), "over_epi_t": average_range(over[m])}
            r["pass"] = passes(over[m], e.loc[m, "entry_date"], rule["least_trades"], rule["least_quarters"])
            res["runs"][f"{name}@{times}"] = r
        ok = np.isfinite(over)
        a, b = e["buy"].to_numpy() & ok, ~e["buy"].to_numpy() & ok
        if times == 1 and min(a.sum(), b.sum()) >= 2:
            gap = stats.ttest_ind(over[a], over[b], equal_var=False).confidence_interval(0.95)
            res["bought_minus_left"] = [float(over[a].mean() - over[b].mean()), float(gap.low), float(gap.high)]
            res["ridge_minus_buy_all"] = difference_range(over[ok], a[ok], np.ones(ok.sum(), bool), e.loc[ok, "entry_date"])
    marks = [res["runs"][f"ridge@{t}"]["pass"] for t in (1, 2)]
    res["verdict"] = "too few trades to judge" if None in marks else "pass" if all(marks) else "fail"
    return res, e
