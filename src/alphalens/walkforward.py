"""Train on earlier years, test on the next one, with a gap in between."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from .features import NAMES


class Prepared:
    """Limits, fill values and scale, learned from training rows only."""

    def __init__(self, x: pd.DataFrame, clip):
        self.low, self.high = x.quantile(clip[0]), x.quantile(clip[1])
        c = x.clip(self.low, self.high, axis=1)
        self.middle, self.scale = c.median(), c.std().replace(0, 1.0)

    def __call__(self, x):
        return ((x.clip(self.low, self.high, axis=1).fillna(self.middle) - self.middle) / self.scale).to_numpy()


def fit_ridge(x, y, strengths):
    """The strength is chosen on the last quarter of the training rows (in time), then all rows are used."""
    cut = int(len(y) * 0.75)
    err = [np.mean((Ridge(alpha=a).fit(x[:cut], y[:cut]).predict(x[cut:]) - y[cut:]) ** 2) for a in strengths]
    best = strengths[int(np.argmin(err))]
    m = Ridge(alpha=best).fit(x, y)
    m.strength = best
    return m


def fit_trees(x, y, cfg):
    from lightgbm import LGBMRegressor
    return LGBMRegressor(n_estimators=cfg["trees"], num_leaves=cfg["leaves"], learning_rate=cfg["rate"],
                         min_child_samples=cfg["smallest_leaf"], random_state=0, n_jobs=1, verbose=-1,
                         deterministic=True, force_row_wise=True).fit(x, y)


def train_rows(e: pd.DataFrame, calendar: np.ndarray, year: int, gap: int) -> pd.Series:
    """Trades that ended at least `gap` trading days before the first trading day of `year`."""
    first = int(np.searchsorted(calendar, np.datetime64(f"{year}-01-01")))
    return e["exit_date"] <= pd.Timestamp(calendar[first - gap])


def forecasts(e: pd.DataFrame, calendar, cfg: dict, fit, shuffle=None, names=NAMES) -> pd.DataFrame:
    """e: events sorted by announcement with the input columns `names` and `target`. Returns forecast and cutoff per test event."""
    t, parts = cfg["training"], []
    for year in range(t["first_test_year"], t["last_test_year"] + 1):
        test = e[e["announced_on"].dt.year == year]
        train = e[train_rows(e, calendar, year, t["gap_days"])]
        if test.empty:
            continue
        prep = Prepared(train[names], cfg["clip"])
        y = train["target"].clip(*train["target"].quantile(cfg["clip"])).to_numpy()
        if shuffle is not None:
            y = shuffle.permutation(y)
        m = fit(prep(train[names]), y)
        parts.append(pd.DataFrame({"event_id": test["event_id"], "forecast": m.predict(prep(test[names])),
                                   "cutoff": np.median(m.predict(prep(train[names]))), "trained_on": len(train),
                                   "strength": getattr(m, "strength", np.nan)}))
    return pd.concat(parts, ignore_index=True)


def big_surprise(e: pd.DataFrame) -> pd.Series:
    """True when the surprise is in the top third of all surprises announced on earlier days."""
    out = []
    for r in e.itertuples():
        past = e.loc[e["announced_on"] < r.announced_on, "surprise"].dropna()
        out.append(bool(len(past) >= 20 and r.surprise > past.quantile(2 / 3)))
    return pd.Series(out, index=e.index)
