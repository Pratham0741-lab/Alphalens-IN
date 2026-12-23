"""Step 7: how large daily moves are, and how large they will be over the next 20 trading days."""
import numpy as np
import pandas as pd
from sklearn.linear_model import GammaRegressor

BACK, SPANS = 252, (1, 5, 22)


def daily(d: pd.DataFrame) -> pd.DataFrame:
    """One share sorted by day -> move, range and size of every day. The first day has no move."""
    before = (d["close"].shift() - d["dividend"]) / d["split"]
    spread = np.log(d["high"] / d["low"])
    return pd.DataFrame({"move": np.log(d["close"] / before), "range": spread,
                         "size": np.log(d["open"] / before) ** 2 + spread ** 2 / (4 * np.log(2))})


def table(prices: pd.DataFrame, calendar, horizon: int = 20):
    """One row per share and day of trade, with the target and HAR's inputs, and the daily series of every share.

    `row` is the day of the trade: inputs end at row-1, the target is row to row+horizon-1, `exit_date` its last day.
    """
    parts, series = [], {}
    for t, d in prices.groupby("ticker"):
        d = d.sort_values("date").reset_index(drop=True)
        n = len(d)
        if not (d["date"].to_numpy("datetime64[ns]") == calendar[:n]).all():
            raise ValueError(f"{t} has other trading days than EPI")
        x = series[t] = daily(d)
        rows = np.arange(BACK + 1, n - horizon + 1)
        ahead = (x["move"] ** 2).rolling(horizon).mean().to_numpy()[rows + horizon - 1]
        parts.append(pd.DataFrame({"ticker": t, "row": rows, "entry_date": calendar[rows], "exit_date": calendar[rows + horizon - 1], "target": ahead,
                                   **{f"last_{k}": np.log(x["size"].rolling(k).mean().to_numpy()[rows - 1]) for k in SPANS}}))
    return pd.concat(parts).sort_values(["entry_date", "ticker"]).reset_index(drop=True), series


def qlike(actual, forecast):
    r = np.asarray(actual) / np.asarray(forecast)
    return r - np.log(r) - 1


def fit_har(s: pd.DataFrame) -> GammaRegressor:
    """The gamma regression with a log link has exactly QLIKE as its loss."""
    m = GammaRegressor(alpha=0, max_iter=10000, tol=1e-8, solver="newton-cholesky")
    return m.fit(s[[f"last_{k}" for k in SPANS]], s["target"] / s["target"].mean())


def har_forecast(m, train: pd.DataFrame, s: pd.DataFrame) -> np.ndarray:
    return m.predict(s[[f"last_{k}" for k in SPANS]]) * train["target"].mean()
