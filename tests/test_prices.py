import pandas as pd
import pytest

from alphalens import prices


def bars(close, adjusted, start="2020-01-01"):
    day = pd.bdate_range(start, periods=len(close))
    return pd.DataFrame({"date": day, "open": close, "high": close, "low": close, "close": close,
                         "adjusted_close": adjusted, "volume": 1})


def test_dividend_is_read_from_the_adjusted_price():
    d = prices.with_actions(bars([100.0, 98.0, 98.0], [98.0, 98.0, 98.0]), {}, {})
    assert d["dividend"].round(6).tolist() == [0, 2, 0]
    assert d["split"].tolist() == [1, 1, 1]


def test_split_and_dividend_on_the_same_day():
    d = prices.with_actions(bars([100.0, 49.0], [49.0, 49.0]), {"2020-01-02": 2}, {})
    assert d["dividend"].round(6).tolist() == [0, 2]


def test_false_dividend_is_replaced():
    d = prices.with_actions(bars([100.0, 100.0], [94.0, 100.0]), {}, {"2020-01-02": 0})
    assert d["dividend"].tolist() == [0, 0]


def test_unlisted_reverse_step_is_an_error():
    with pytest.raises(ValueError, match="unexplained"):
        prices.with_actions(bars([100.0, 150.0], [150.0, 150.0]), {}, {})


def test_fix_on_a_missing_day_is_an_error():
    with pytest.raises(ValueError, match="without a price"):
        prices.with_actions(bars([1.0, 1.0], [1.0, 1.0]), {}, {"2021-05-05": 0})


def test_return_across_a_split_and_dividend():
    d = prices.with_actions(bars([100.0, 98.0, 49.0, 55.0], [49.0, 49.0, 49.0, 55.0]),
                            {"2020-01-03": 2}, {}).set_index("date")
    # 100 -> $2 cash, then two shares worth 55 each
    assert prices.trade_return(d, d.index[0], d.index[3]) == pytest.approx(0.12)
    # bought on the ex-date itself: no dividend
    assert prices.trade_return(d, d.index[1], d.index[3]) == pytest.approx(110 / 98 - 1)


def test_entry_is_always_a_later_day():
    cal = pd.bdate_range("2020-01-01", periods=40)
    entry, exit_ = prices.trade_days(cal, "2020-01-03 15:30", 20)  # Friday
    assert str(entry.date()) == "2020-01-06" and exit_ == cal[cal.get_loc(entry) + 20]
    assert prices.trade_days(cal, "2020-01-04", 20)[0] == entry  # Saturday
    assert pd.isna(prices.trade_days(cal, cal[30], 20)[1])


def test_config_covers_every_company():
    c = prices.config()
    assert set(c["splits"]) | set(c["dividend_fixes"]) <= set(c["tickers"].values())
