"""Step 6: the last 60 days before a trade, as scaled numbers and as a picture of those same numbers."""
import numpy as np
import pandas as pd

from .backtest import Book

DAYS, HIGH, WIDE, PRICE, VOLUME = 60, 224, 240, 172, 48
UP, DOWN = 1, 2  # 0 is background


def scaled(d: pd.DataFrame, rows) -> np.ndarray:
    """One share, sorted by day -> [len(rows), 60, 5]. Each window ends the day before `row`, the day of the trade."""
    rows = np.asarray(rows)
    if len(rows) and rows.min() < DAYS:
        raise ValueError("fewer than 60 days before the trade")
    split, before = d["split"].to_numpy(float), d["close"].shift().to_numpy(float)
    paid = np.where(d["dividend"] > 0, d["dividend"] / before, 0.0)
    whole = np.cumprod(split / (1 - paid))
    prices = d[["open", "high", "low", "close"]].to_numpy(float) * whole[:, None]
    volume = d["volume"].to_numpy(float) / np.cumprod(split)
    at = rows[:, None] + np.arange(-DAYS, 0)
    p, v = prices[at], volume[at]
    low, high = p[..., 2].min(1), p[..., 1].max(1)
    p = (p - low[:, None, None]) / np.maximum(high - low, 1e-12)[:, None, None]
    return np.concatenate([p, (v / np.maximum(v.max(1), 1e-12)[:, None])[..., None]], axis=2).astype(np.float32)


def draw(w: np.ndarray) -> np.ndarray:
    """One scaled window [60, 5] -> picture of 0 (empty), 1 (up day), 2 (down day)."""
    out = np.zeros((HIGH, WIDE), np.uint8)
    y = np.rint((1 - np.clip(w[:, :4], 0, 1)) * (PRICE - 1)).astype(int)
    tall = np.maximum(np.rint(w[:, 4] * VOLUME).astype(int), 1)
    for i, ((o, h, l, c), v) in enumerate(zip(y, tall)):
        ink, x = UP if w[i, 3] >= w[i, 0] else DOWN, 4 * i
        out[h:l + 1, x + 1] = ink
        out[min(o, c):max(o, c) + 1, x:x + 3] = ink
        out[HIGH - v:, x:x + 3] = ink
    return out


def over_epi(share: Book, epi: Book, rows, hold: int) -> np.ndarray:
    """Open-to-open return of the share minus EPI's from each row to `hold` rows later, dividends included."""
    i = np.asarray(rows)
    j = i + hold
    r = [(b.grow[j] * b.open[j] + b.paid[j] - b.paid[i]) / (b.grow[i] * b.open[i]) - 1 for b in (share, epi)]
    return r[0] - r[1]


def samples(prices: pd.DataFrame, calendar, hold: int, every: int = 5):
    """Every `every`-th day of every share but EPI: a table (ticker, entry_date, exit_date, target) and its windows."""
    epi, tables, windows = Book.of(prices[prices["ticker"] == "EPI"]), [], []
    for t, d in prices[prices["ticker"] != "EPI"].groupby("ticker"):
        d = d.sort_values("date").reset_index(drop=True)
        n = len(d)
        if not (d["date"].to_numpy("datetime64[ns]") == calendar[:n]).all():
            raise ValueError(f"{t} has other trading days than EPI")
        rows = np.arange(DAYS, n - hold, every)
        tables.append(pd.DataFrame({"ticker": t, "entry_date": calendar[rows], "exit_date": calendar[rows + hold],
                                    "target": over_epi(Book.of(d), epi, rows, hold)}))
        windows.append(scaled(d, rows))
    s, w = pd.concat(tables, ignore_index=True), np.concatenate(windows)
    order = np.lexsort((s["ticker"], s["entry_date"]))
    return s.iloc[order].reset_index(drop=True), w[order]


def result_windows(events: pd.DataFrame, prices: pd.DataFrame) -> np.ndarray:
    """The window before each result's trade, in the order of `events`."""
    out = np.empty((len(events), DAYS, 5), np.float32)
    day = events["entry_date"].to_numpy("datetime64[ns]")
    for t, d in prices.groupby("ticker"):
        m = (events["ticker"] == t).to_numpy()
        if m.any():
            d = d.sort_values("date").reset_index(drop=True)
            out[m] = scaled(d, np.searchsorted(d["date"].to_numpy("datetime64[ns]"), day[m]))
    return out


def years(s: pd.DataFrame, calendar, year: int, gap: int, last: int = 252):
    """Three masks over `s`: all training days for `year`; those kept for fitting; and the last training year, for the epochs."""
    first = int(np.searchsorted(calendar, np.datetime64(f"{year}-01-01")))
    train = (s["exit_date"] <= pd.Timestamp(calendar[first - gap])).to_numpy()
    newest = int(np.searchsorted(calendar, s.loc[train, "entry_date"].max().to_datetime64()))
    begin = newest - last + 1
    late = train & (s["entry_date"] >= pd.Timestamp(calendar[begin])).to_numpy()
    early = train & (s["exit_date"] <= pd.Timestamp(calendar[begin - gap])).to_numpy()
    return train, early, late
