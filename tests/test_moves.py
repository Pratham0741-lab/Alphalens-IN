import numpy as np
import pandas as pd
import pytest

from alphalens.moves import BACK, daily, fit_har, har_forecast, qlike, table

CAL = pd.bdate_range("2009-01-01", periods=700)


def share(ticker="A", seed=0, n=700):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    return pd.DataFrame({"date": CAL[:n], "open": open_, "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": 1000, "ticker": ticker, "split": 1.0, "dividend": 0.0})


def test_splits_and_dividends_are_not_moves():
    d = share()
    cut = d.copy()
    cut.loc[80:, ["open", "high", "low", "close"]] /= 2
    cut.loc[80, "split"] = 2.0
    pd.testing.assert_frame_equal(daily(cut), daily(d))
    paid = d.copy()
    paid.loc[80:, ["open", "high", "low", "close"]] *= 0.9
    paid.loc[80, "dividend"] = 0.1 * d.loc[79, "close"]
    pd.testing.assert_frame_equal(daily(paid), daily(d))


def test_target_starts_on_the_day_of_the_trade_and_inputs_stop_before_it():
    d = share()
    s, series = table(d, CAL.to_numpy("datetime64[ns]"))
    r, move = s[s["row"] == 400].iloc[0], np.log(d["close"]).diff()
    assert r["target"] == pytest.approx((move[400:420] ** 2).mean()) and r["exit_date"] == CAL[419] and r["entry_date"] == CAL[400]
    assert r["last_5"] == pytest.approx(np.log(series["A"]["size"][395:400].mean()))
    later = d.copy()
    later.loc[400:, ["open", "high", "low", "close"]] *= np.linspace(1, 3, 300)[:, None]
    s2, x2 = table(later, CAL.to_numpy("datetime64[ns]"))
    same = ["last_1", "last_5", "last_22"]
    assert (s2.loc[s2["row"] <= 400, same].to_numpy() == s.loc[s["row"] <= 400, same].to_numpy()).all()
    assert s["row"].min() == BACK + 1 and s["row"].max() == 680


def test_qlike_is_zero_only_when_right_and_har_minimises_it():
    assert qlike(2.0, 2.0) == 0 and qlike(2.0, 1.0) > 0 and qlike(2.0, 4.0) > 0
    s, _ = table(pd.concat([share("A", 1), share("B", 2)]), CAL.to_numpy("datetime64[ns]"))
    m = fit_har(s)
    best = qlike(s["target"], har_forecast(m, s, s)).mean()
    for k in range(3):
        for step in (-0.01, 0.01):
            m.coef_[k] += step
            assert qlike(s["target"], har_forecast(m, s, s)).mean() > best
            m.coef_[k] -= step
    m.intercept_ += 0.01
    assert qlike(s["target"], har_forecast(m, s, s)).mean() > best


def test_windows_end_the_day_before_the_trade():
    torch = pytest.importorskip("torch")
    if not torch.cuda.is_available():
        pytest.skip("no GPU")
    import sys
    from alphalens.config import ROOT
    sys.path.insert(0, str(ROOT / "scripts"))
    from step7.train import Windows
    s, series = table(pd.concat([share("A", 1), share("B", 2)]), CAL.to_numpy("datetime64[ns]"))
    i = s.index[(s["ticker"] == "B") & (s["row"] == 300)][0]
    w = Windows(s, series)(torch.tensor([i], device="cuda"))[0].cpu().numpy()
    assert w.shape == (BACK, 2)
    assert w[:, 0] == pytest.approx(series["B"]["move"][300 - BACK:300].to_numpy(), abs=1e-6)
    assert w[-1, 1] == pytest.approx(np.log(series["B"]["range"][299]), abs=1e-5)
