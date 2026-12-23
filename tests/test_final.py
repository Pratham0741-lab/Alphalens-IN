import numpy as np
import pandas as pd
import pytest

from alphalens.features import NAMES
from alphalens.final import average_range, forecast, mark, passes, table_mark


def model(**kw):
    one = lambda v: dict.fromkeys(NAMES, v)
    return {"low": one(-1.0), "high": one(1.0), "middle": one(0.5), "scale": one(2.0), "weights": one(1.0), "constant": 0.1, "buy_above": 0.0} | kw


def test_forecast_limits_fills_and_scales():
    x = pd.DataFrame([dict.fromkeys(NAMES, 0.5), dict.fromkeys(NAMES, np.nan), dict.fromkeys(NAMES, 99.0)])
    assert forecast(model(), x).tolist() == pytest.approx([0.1, 0.1, 0.1 + len(NAMES) * 0.25])


def test_average_range_is_students_t():
    a, lo, hi = average_range([1.0, 2.0, 3.0])
    assert a == 2 and hi - a == pytest.approx(4.302653 / 3 ** 0.5) and a - lo == pytest.approx(hi - a)


def test_pass_needs_enough_trades_and_both_ranges():
    days = pd.to_datetime(["2020-01-15", "2020-02-01", "2020-05-01", "2020-05-02", "2020-08-01", "2020-08-02"])
    good = [0.05, 0.06, 0.05, 0.04, 0.05, 0.06]
    assert passes(good, days, 5, 3) is True
    assert passes([-g for g in good], days, 5, 3) is False
    assert passes(good[:4], days[:4], 5, 3) is None and passes(good, days[:1].repeat(6), 5, 3) is None
    # Every quarter has the same average, so redrawing quarters sees no doubt at all. The trades themselves do.
    assert passes([0.30, -0.28, 0.30, -0.28, 0.30, -0.28], days, 5, 3) is False


def test_fingerprints(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"x\r\ny\r\n"), b.write_bytes(b"x\ny\n")
    assert mark(a) == mark(b)
    d = pd.DataFrame({"k": [1, 2], "v": [0.1, 0.2]})
    assert table_mark(d, "kv") == table_mark(d.copy(), "kv") != table_mark(d.assign(v=[0.1, 0.3]), "kv")
