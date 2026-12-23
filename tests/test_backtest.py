import numpy as np
import pandas as pd
import pytest

from alphalens.backtest import PeekingError, books, peek_check, plan, run, trade
from alphalens.costs import Costs
from alphalens.report import account_stats, mean_range

CAL = pd.bdate_range("2020-01-01", periods=60)


def free():
    c = Costs.load(0)
    c.cfg["commission"].update(per_share=0, minimum=0)
    c.cfg["depositary_fee_per_year"] = 0
    c.sale_fees = lambda *a: 0.0
    return c


def prices(ticker="AAA", days=CAL, open_=None, **over):
    n = len(days)
    o = np.full(n, 100.0) if open_ is None else np.asarray(open_, float)
    d = pd.DataFrame({"ticker": ticker, "date": days, "open": o, "high": o, "low": o, "close": o,
                      "volume": 1000.0, "split": 1.0, "dividend": 0.0})
    for col, at in over.items():
        for k, v in at.items():
            d.loc[k, col] = v
    return d


def pick(k=5, ticker="AAA", known=None, name="e1"):
    return pd.DataFrame([{"event_id": name, "ticker": ticker, "entry_date": CAL[k],
                          "known_at": known if known is not None else CAL[k - 1] + pd.Timedelta(hours=15.5)}])


# --- money

def test_every_cost_by_hand():
    o = np.full(60, 50.0)
    o[25:] = 55.0
    t, skipped, _ = run(pick(), prices(open_=o), Costs.load(1), CAL)
    r = t.iloc[0]
    assert skipped.empty and (r.entry_date, r.exit_date) == (CAL[5], CAL[25])
    n = 199  # 10000 // 50.05
    fee_in, fee_out = 1.0, 1.0 + 20.70e-6 * n * 54.945 + 0.000119 * n
    held = 0.05 * n * (CAL[25] - CAL[5]).days / 365
    assert r.spent == pytest.approx(n * 50.05 + fee_in)
    assert r.back == pytest.approx(n * 54.945 - fee_out - held)
    assert r.gross_return == pytest.approx(0.10)
    assert r.fees == pytest.approx(fee_in + fee_out + held)
    assert r.slippage == pytest.approx(n * (0.05 + 0.055))


def test_more_slippage_always_costs_more():
    net = [run(pick(), prices(), Costs.load(k), CAL)[0].net_return[0] for k in (0, 1, 2, 3)]
    assert net == sorted(net, reverse=True) and net[0] < 0


def test_split_and_dividend_while_held():
    o = np.r_[np.full(10, 100.0), np.full(50, 50.0)]
    t, *_ = run(pick(), prices(open_=o, split={10: 2.0}, dividend={8: 1.0, 12: 1.0}), free(), CAL)
    assert t.gross_return[0] == pytest.approx(0.03)  # $1 on one share, then $1 on two


def test_dividend_on_the_entry_day_is_not_received():
    t, *_ = run(pick(), prices(dividend={5: 4.0}), free(), CAL)
    assert t.gross_return[0] == 0


def test_account_adds_up():
    o = np.linspace(100, 160, 60)
    d = pd.concat([prices("AAA", open_=o), prices("BBB", open_=o[::-1])])
    c = free()
    t, _, a = run(pd.concat([pick(5), pick(9, "BBB", name="e2")]), d, c, CAL)
    small = [trade(books(d)[r.ticker], *plan(books(d)[r.ticker], CAL.to_numpy(), r.entry_date, 20), x, c)
             for r, x in zip(t.itertuples(), (10000, a["value"].loc[:CAL[8]].iloc[-1] / 10))]
    assert a["value"].iloc[0] == 100000
    assert a["value"].iloc[-1] == pytest.approx(100000 + sum(s["back"] - s["spent"] for s in small))


def test_account_never_borrows_or_exceeds_its_slots():
    many = pd.concat([pick(5, f"T{k}", name=f"e{k}") for k in range(14)])
    d = pd.concat([prices(f"T{k}") for k in range(14)])
    t, skipped, a = run(many, d, Costs.load(3), CAL)
    assert len(t) == 14 and len(skipped) == 4  # every trade is measured, the account takes ten
    assert (a["invested"] <= a["value"]).all()


# --- days without trading

def test_no_bar_on_the_entry_day_is_skipped_and_logged():
    t, skipped, _ = run(pick(), prices().drop(5), Costs.load(), CAL)
    assert t.empty and skipped.reason.tolist() == ["no trading on the entry day"]


def test_zero_volume_on_the_entry_day_is_skipped():
    assert run(pick(), prices(volume={5: 0}), Costs.load(), CAL)[0].empty


def test_exit_waits_until_a_sale_is_possible():
    d = prices(open_=np.r_[np.full(27, 100.0), np.full(33, 80.0)], volume={25: 0}).drop(26)
    t, *_ = run(pick(), d, free(), CAL)
    assert t.exit_date[0] == CAL[27] and t.gross_return[0] == pytest.approx(-0.2) and "late" in t.note[0]


def test_share_that_stops_trading_is_sold_at_its_last_close():
    d = prices()[:15]
    d.loc[14, "close"] = 10.0
    t, *_ = run(pick(), d, free(), CAL)
    assert t.exit_date[0] == CAL[14] and t.gross_return[0] == pytest.approx(-0.9)


def test_unknown_exit_day_is_skipped():
    _, skipped, _ = run(pick(45), prices(), Costs.load(), CAL)
    assert skipped.reason.tolist() == ["exit day is not known yet"]


# --- planted mistakes that look into the future

@pytest.mark.parametrize("known", [CAL[5], CAL[5] + pd.Timedelta(hours=8), CAL[7], pd.NaT])
def test_decision_made_too_late_is_refused(known):
    with pytest.raises(PeekingError):
        run(pick(5, known=known), prices(), Costs.load(), CAL)


@pytest.fixture
def world():
    rng = np.random.default_rng(1)
    p = prices(open_=100 * np.exp(rng.normal(0, .02, 60).cumsum()))
    p["close"] = p["open"] * np.exp(rng.normal(0, .01, 60))
    e = pd.DataFrame({"event_id": [f"e{k}" for k in range(6)], "ticker": "AAA", "announced_on": CAL[4:34:5],
                      "entry_date": CAL[5:35:5], "exit_date": CAL[25:55:5], "pat": rng.normal(100, 9, 6),
                      "gross_return": rng.normal(0, .1, 6)})
    return e, p


def before(e, p, day, col="close"):
    return p.loc[p["date"] < day, col]


HONEST = lambda e, p: pd.DataFrame({"x": [before(e, p, r.entry_date).iloc[-3:].mean() for r in e.itertuples()],
                                    "past": [e.loc[e.exit_date < r.entry_date, "gross_return"].mean() for r in e.itertuples()],
                                    "g": e["pat"].pct_change().to_numpy()}, index=e["event_id"])


def table(f):
    return lambda e, p: pd.DataFrame({"x": f(e, p)}, index=e["event_id"])


PLANTED = {
    "price from the entry day": table(lambda e, p: [p.loc[p.date <= d, "close"].iloc[-1] for d in e.entry_date]),
    "next quarter's profit": table(lambda e, p: e["pat"].shift(-1).to_numpy()),
    "the trade's own result": table(lambda e, p: e["gross_return"].to_numpy()),
    "average over all years": table(lambda e, p: (e["pat"] - e["pat"].mean()).to_numpy()),
    "smoothing that looks both ways": table(lambda e, p: [
        p.set_index("date")["close"].rolling(5, center=True, min_periods=1).mean()[d - pd.offsets.BDay(1)] for d in e.entry_date]),
    "scaling by the final price": table(lambda e, p: [before(e, p, d).iloc[-1] / p["close"].iloc[-1] for d in e.entry_date]),
}


def test_honest_features_pass(world):
    peek_check(HONEST, *world)


@pytest.mark.parametrize("name", PLANTED)
def test_planted_peeking_is_caught(world, name):
    with pytest.raises(PeekingError):
        peek_check(PLANTED[name], *world)


# --- reported numbers

def test_range_covers_the_truth_about_95_times_in_100():
    rng, hits = np.random.default_rng(3), 0
    days = pd.date_range("2010-01-01", periods=60, freq="QS").repeat(6)
    for k in range(200):
        season = rng.normal(0, .05, 60).repeat(6)  # trades in one season move together
        _, lo, hi = mean_range(0.01 + season + rng.normal(0, .05, 360), days, times=400, seed=k)
        hits += lo <= 0.01 <= hi
    assert 178 <= hits <= 199


def test_worst_fall():
    a = pd.DataFrame({"value": [100, 120, 90, 110.0], "invested": 0.0, "bought": 0.0})
    assert account_stats(a)["worst_fall"] == pytest.approx(-0.25)
