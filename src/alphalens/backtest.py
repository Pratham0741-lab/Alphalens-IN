"""Buys at one open, sells at a later open, and counts every cost.

run() takes decisions (which event to buy) and returns three tables: trades, skipped, daily account value.
It refuses decisions that rely on information from the entry day or later.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .costs import Costs

NEEDED = ("event_id", "ticker", "known_at", "entry_date")
OUTCOMES = ("exit_date", "gross_return", "benchmark_return")  # known only once a trade has ended


class PeekingError(RuntimeError):
    """A decision used information that was not public before the trade."""


@dataclass
class Book:
    """One ticker's prices as arrays. grow/paid describe one share bought on day 0."""
    days: np.ndarray
    open: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    grow: np.ndarray  # shares held after splits
    paid: np.ndarray  # dividends received so far

    @classmethod
    def of(cls, d: pd.DataFrame) -> "Book":
        d = d.sort_values("date")
        grow = d["split"].to_numpy(float).cumprod()
        before = np.r_[1.0, grow[:-1]]
        return cls(d["date"].to_numpy("datetime64[ns]"), d["open"].to_numpy(float), d["close"].to_numpy(float),
                   d["volume"].to_numpy(float), grow, (d["dividend"].to_numpy(float) * before).cumsum())

    def tradable(self, i: int) -> bool:
        return self.volume[i] > 0 and self.open[i] > 0

    def at(self, day):
        """Row of that day, or None if the share has no price then."""
        i = int(np.searchsorted(self.days, np.datetime64(day, "ns")))
        return i if i < len(self.days) and self.days[i] == np.datetime64(day, "ns") else None


def books(prices: pd.DataFrame) -> dict:
    return {t: Book.of(g) for t, g in prices.groupby("ticker")}


def plan(book: Book, calendar: np.ndarray, entry, hold: int):
    """(entry row, exit row, note). Entry row is None when the trade is skipped."""
    i = book.at(entry)
    if i is None or not book.tradable(i):
        return None, None, "no trading on the entry day"
    k = int(np.searchsorted(calendar, np.datetime64(entry, "ns")))
    if k + hold >= len(calendar):
        return None, None, "exit day is not known yet"
    want = calendar[k + hold]
    j = int(np.searchsorted(book.days, want))
    while j < len(book.days) and not book.tradable(j):
        j += 1
    if j < len(book.days):
        return i, j, "" if book.days[j] == want else "sold late: no trading on the exit day"
    return i, len(book.days) - 1, "sold at the last close: the share stopped trading"


def trade(book: Book, i: int, j: int, note: str, dollars: float, costs: Costs) -> dict | None:
    """Money in and out of one trade, whole shares only. None if the money buys no share."""
    day_in, day_out = pd.Timestamp(book.days[i]), pd.Timestamp(book.days[j])
    raw_in = book.open[i]
    raw_out = book.close[j] if note.startswith("sold at the last close") else book.open[j]
    pay = raw_in + costs.slippage(raw_in)
    n = float(dollars // pay)
    if n < 1:
        return None
    out = n * book.grow[j] / book.grow[i]
    cash = n * (book.paid[j] - book.paid[i]) / book.grow[i]
    get = max(raw_out - costs.slippage(raw_out), 0.0)
    fee_in = costs.commission(n, pay)
    fee_out = costs.commission(out, get) + costs.sale_fees(out, get, day_out)
    held = costs.holding(out, (day_out - day_in).days)
    spent, back = n * pay + fee_in, out * get + cash - fee_out - held
    gross = (out * raw_out + cash) / (n * raw_in) - 1
    return {"entry_date": day_in, "exit_date": day_out, "shares": n, "spent": spent, "back": back,
            "dividends": cash, "gross_return": gross, "net_return": back / spent - 1, "note": note,
            "fees": fee_in + fee_out + held,
            "slippage": n * (pay - raw_in) + out * (raw_out - get)}


def check_decisions(d: pd.DataFrame) -> None:
    if missing := [c for c in NEEDED if c not in d]:
        raise ValueError(f"decisions are missing {missing}")
    if d["event_id"].duplicated().any():
        raise ValueError("duplicate event_id")
    known, entry = pd.to_datetime(d["known_at"]), pd.to_datetime(d["entry_date"])
    late = ~(known.dt.normalize() < entry)  # an unknown time counts as late
    if late.any():
        raise PeekingError(f"used before it was public: {d.loc[late, 'event_id'].tolist()[:5]}")


def run(decisions: pd.DataFrame, prices: pd.DataFrame, costs: Costs, calendar, hold: int = 20):
    """Trade every decision. known_at must be the latest time of ANY input behind that decision."""
    check_decisions(decisions)
    calendar = np.asarray(calendar, dtype="datetime64[ns]")
    by, cfg = books(prices), costs.cfg
    trades, skipped = [], []
    for r in decisions.sort_values(["entry_date", "event_id"]).itertuples():
        b = by.get(r.ticker)
        i, j, note = plan(b, calendar, r.entry_date, hold) if b else (None, None, "no prices")
        t = trade(b, i, j, note, cfg["trade_size"], costs) if i is not None else None
        if t is None:
            skipped.append({"event_id": r.event_id, "ticker": r.ticker, "entry_date": r.entry_date,
                            "reason": note or "trade size buys no share"})
        else:
            trades.append({"event_id": r.event_id, "ticker": r.ticker, "i": i, "j": j, **t})
    trades = pd.DataFrame(trades)
    account, full = _account(trades, by, costs, calendar)
    skipped += full
    return trades.drop(columns=["i", "j"], errors="ignore"), pd.DataFrame(
        skipped, columns=["event_id", "ticker", "entry_date", "reason"]), account


def _account(trades: pd.DataFrame, by: dict, costs: Costs, calendar: np.ndarray):
    """One account, 1/slots of it in each trade, valued at every close. Idle cash earns nothing."""
    cash, slots, open_, full, rows = costs.cfg["start_cash"], costs.cfg["slots"], [], [], []
    if trades.empty:
        return pd.DataFrame(columns=["value", "invested", "bought"]), full
    todo = {d: g for d, g in trades.groupby("entry_date")}
    span = calendar[(calendar >= np.datetime64(trades["entry_date"].min(), "ns"))]
    value = cash
    rows.append((pd.Timestamp(span[0]) - pd.Timedelta(days=1), cash, 0.0, 0.0))  # before the first trade
    for day in span:
        for p in [p for p in open_ if p["out"] <= day]:
            cash += p["back"]
            open_.remove(p)
        bought = 0.0
        for r in todo.get(pd.Timestamp(day), pd.DataFrame()).itertuples():
            if len(open_) >= slots:
                full.append({"event_id": r.event_id, "ticker": r.ticker, "entry_date": r.entry_date,
                             "reason": "account only: every slot was in use"})
                continue
            b = by[r.ticker]
            t = trade(b, r.i, r.j, r.note, min(value / slots, cash / (1 + 0.01)), costs)
            if t is None:
                continue
            cash -= t["spent"]
            bought += t["spent"]
            open_.append({**t, "book": b, "i": r.i, "out": np.datetime64(t["exit_date"], "ns")})
        held = 0.0
        for p in open_:
            b, i = p["book"], p["i"]
            k = int(np.searchsorted(b.days, day, side="right")) - 1
            held += p["shares"] * (b.grow[k] * b.close[k] + b.paid[k] - b.paid[i]) / b.grow[i]
        value = cash + held
        rows.append((pd.Timestamp(day), value, held, bought))
        if not open_ and day >= np.datetime64(trades["exit_date"].max(), "ns"):
            break
    return pd.DataFrame(rows, columns=["date", "value", "invested", "bought"]).set_index("date"), full


def peek_check(make_features, events: pd.DataFrame, prices: pd.DataFrame, sample: int = 40, seed: int = 0) -> None:
    """Rebuild features with everything from the entry day onward deleted. Any change means peeking.

    make_features(events, prices) -> table indexed by event_id.
    """
    whole = make_features(events.copy(), prices.copy())
    for r in events.sample(min(sample, len(events)), random_state=seed).itertuples():
        past = events[pd.to_datetime(events["announced_on"]) < r.entry_date].copy()
        running = ~(past["exit_date"] < r.entry_date)
        for c in OUTCOMES:
            if c in past:
                past.loc[running, c] = pd.NaT if c == "exit_date" else np.nan
        cut = make_features(past, prices[prices["date"] < r.entry_date].copy())
        a, b = whole.loc[r.event_id], cut.loc[r.event_id]
        same = [(pd.isna(x) and pd.isna(y)) or (not pd.isna(x) and not pd.isna(y) and
                (x == y or (isinstance(x, (int, float, np.number)) and np.isclose(x, y, rtol=1e-9))))
                for x, y in zip(a, b)]
        if not all(same):
            raise PeekingError(f"{r.event_id}: {[c for c, s in zip(whole.columns, same) if not s]} change "
                               "when later data is removed")
