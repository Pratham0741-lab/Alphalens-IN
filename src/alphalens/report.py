"""Numbers every backtest reports."""
import numpy as np
import pandas as pd


def mean_range(values, dates, times: int = 5000, seed: int = 0, level: float = 0.95):
    """Mean and its range from a block bootstrap: whole calendar quarters are redrawn together,
    because trades from the same results season move together."""
    v = pd.Series(np.asarray(values, float)).groupby(pd.PeriodIndex(pd.to_datetime(dates), freq="Q").astype(str))
    total, count = v.sum().to_numpy(), v.count().to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(total), (times, len(total)))
    means = total[pick].sum(1) / count[pick].sum(1)
    lo, hi = np.quantile(means, [(1 - level) / 2, (1 + level) / 2])
    return float(total.sum() / count.sum()), float(lo), float(hi)


def _draws(dates, times, seed):
    """Row numbers of each bootstrap draw, whole quarters at a time."""
    q = pd.PeriodIndex(pd.to_datetime(dates), freq="Q").astype(str)
    rows = list(pd.Series(np.arange(len(q))).groupby(np.asarray(q)).indices.values())
    rng = np.random.default_rng(seed)
    for _ in range(times):
        yield np.concatenate([rows[i] for i in rng.integers(0, len(rows), len(rows))])


def difference_range(values, a, b, dates, times: int = 5000, seed: int = 0, level: float = 0.95):
    """Mean over rows `a` minus mean over rows `b`, both redrawn together."""
    v, a, b = np.asarray(values, float), np.asarray(a, bool), np.asarray(b, bool)
    d = [v[k][a[k]].mean() - v[k][b[k]].mean() for k in _draws(dates, times, seed) if a[k].any() and b[k].any()]
    return float(v[a].mean() - v[b].mean()), *map(float, np.quantile(d, [(1 - level) / 2, (1 + level) / 2]))


def rank_link(x, y, dates, times: int = 2000, seed: int = 0):
    """Spearman rank correlation and its range."""
    x, y = pd.Series(np.asarray(x, float)), pd.Series(np.asarray(y, float))
    one = lambda k: np.corrcoef(x.iloc[k].rank(), y.iloc[k].rank())[0, 1]
    d = [one(k) for k in _draws(dates, times, seed)]
    return float(one(np.arange(len(x)))), *map(float, np.quantile(d, [0.025, 0.975]))


def account_stats(a: pd.DataFrame) -> dict:
    r, years = a["value"].pct_change().dropna(), len(a) / 252
    top = a["value"].cummax()
    return {"yearly_return": (a["value"].iloc[-1] / a["value"].iloc[0]) ** (1 / years) - 1,
            "sharpe": float(r.mean() / r.std() * 252 ** 0.5) if r.std() > 0 else float("nan"),
            "worst_fall": float((a["value"] / top - 1).min()),
            "yearly_turnover": float(a["bought"].sum() / a["value"].mean() / years),
            "average_invested": float((a["invested"] / a["value"]).mean())}


def summary(trades: pd.DataFrame, account: pd.DataFrame) -> dict:
    mean, lo, hi = mean_range(trades["net_return"], trades["entry_date"])
    return {"trades": len(trades), "net_per_trade": mean, "net_low": lo, "net_high": hi,
            "win_rate": float((trades["net_return"] > 0).mean()), **account_stats(account)}
