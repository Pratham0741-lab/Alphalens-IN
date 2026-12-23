import numpy as np
import pandas as pd
import pytest

from alphalens.backtest import Book
from alphalens.charts import DOWN, HIGH, PRICE, UP, draw, over_epi, samples, scaled, years

CAL = pd.bdate_range("2009-01-01", periods=1500)


def share(ticker="A", n=1500, seed=0):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    return pd.DataFrame({"date": CAL[:n], "open": open_, "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": rng.integers(1000, 9000, n), "ticker": ticker, "split": 1.0, "dividend": 0.0})


def test_window_ends_the_day_before_the_trade():
    d = share()
    w = scaled(d, [100])
    later = d.copy()
    later.loc[100:, ["open", "high", "low", "close", "volume"]] *= 7
    assert (scaled(later, [100]) == w).all()
    earlier = d.copy()
    earlier.loc[99, "close"] = earlier.loc[99, "low"]
    assert not (scaled(earlier, [100]) == w).all()
    with pytest.raises(ValueError):
        scaled(d, [59])


def test_scaled_between_zero_and_one():
    w = scaled(share(), np.arange(60, 1400, 7))
    assert w[..., 2].min(1) == pytest.approx(0) and w[..., 1].max(1) == pytest.approx(1) and w[..., 4].max(1) == pytest.approx(1)


def test_a_split_and_a_dividend_leave_no_step():
    d = share()
    cut = d.copy()
    cut.loc[80:, ["open", "high", "low", "close"]] /= 2
    cut.loc[80:, "volume"] *= 2
    cut.loc[80, "split"] = 2.0
    assert scaled(cut, [100]) == pytest.approx(scaled(d, [100]), abs=1e-5)
    paid = d.copy()                                  # 10% of yesterday's price paid out: all later prices are 10% lower
    paid.loc[80:, ["open", "high", "low", "close"]] *= 0.9
    paid.loc[80, "dividend"] = 0.1 * d.loc[79, "close"]
    assert scaled(paid, [100]) == pytest.approx(scaled(d, [100]), abs=1e-5)


def test_picture_shows_the_day_where_it_belongs():
    w = np.tile(np.array([0.5, 0.5, 0.5, 0.5, 0.5], np.float32), (60, 1))
    w[10] = [0.2, 1.0, 0.0, 0.8, 1.0]                # up day over the whole height
    w[11] = [0.8, 0.9, 0.1, 0.2, 0.25]
    p = draw(w)
    assert (p[:PRICE, 41] == UP).all() and (p[PRICE + 4:, 40:43] == UP).all()
    top, low = round(0.2 * (PRICE - 1)), round(0.8 * (PRICE - 1))
    assert (p[top:low + 1, 40:43] == UP).all() and not p[:top - 1, 40].any() and not p[low + 2:PRICE, 40].any()
    assert p[top:low, 44].tolist() == [DOWN] * (low - top) and (p[HIGH - 12:, 44] == DOWN).all() and not p[HIGH - 13, 44]
    assert not p[:, 3::4].any()


def test_samples_every_fifth_day_with_the_right_target():
    a, b, epi = share("A", 900, 1), share("B", 1500, 2), share("EPI", 1500, 3)
    s, w = samples(pd.concat([a, b, epi]), CAL.to_numpy("datetime64[ns]"), 20)
    assert len(s) == len(w) == len(range(60, 880, 5)) + len(range(60, 1480, 5)) and s["entry_date"].is_monotonic_increasing
    r = s[(s["ticker"] == "B")].iloc[4]
    assert r["entry_date"] == CAL[80] and r["exit_date"] == CAL[100]
    assert r["target"] == pytest.approx(b.loc[100, "open"] / b.loc[80, "open"] - epi.loc[100, "open"] / epi.loc[80, "open"])
    assert (w[s.index[(s["ticker"] == "B") & (s["entry_date"] == CAL[80])][0]] == scaled(b, [80])[0]).all()


def test_target_counts_dividends_and_splits():
    a, epi = share("A"), share("EPI", seed=3)
    a.loc[90, "split"], a.loc[95, "dividend"] = 2.0, 1.5
    want = (2 * a.loc[100, "open"] + 2 * 1.5) / a.loc[80, "open"] - epi.loc[100, "open"] / epi.loc[80, "open"]
    assert over_epi(Book.of(a), Book.of(epi), [80], 20)[0] == pytest.approx(want)


def test_training_ends_before_the_test_year_and_before_the_epoch_check():
    cal = CAL.to_numpy("datetime64[ns]")
    s, _ = samples(pd.concat([share("A"), share("EPI")]), cal, 20)
    train, early, late = years(s, cal, 2013, 20)
    first = np.searchsorted(cal, np.datetime64("2013-01-01"))
    assert s.loc[train, "exit_date"].max() <= pd.Timestamp(cal[first - 20])
    assert not (early & late).any() and ((early | late) <= train).all()
    gap = np.searchsorted(cal, s.loc[late, "entry_date"].min().to_datetime64()) - np.searchsorted(cal, s.loc[early, "exit_date"].max().to_datetime64())
    assert gap >= 20
