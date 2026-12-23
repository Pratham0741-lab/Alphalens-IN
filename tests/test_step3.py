import numpy as np
import pandas as pd
import pytest

from alphalens import features, prices
from alphalens.backtest import PeekingError, peek_check
from alphalens.config import ROOT, load_settings
from alphalens.features import NAMES, results_features
from alphalens.walkforward import big_surprise, fit_ridge, forecasts, train_rows

CFG = {"training": {"first_test_year": 2014, "last_test_year": 2016, "gap_days": 20}, "clip": [0.05, 0.95]}
CAL = pd.bdate_range("2009-01-01", "2017-06-30").to_numpy("datetime64[ns]")
RIDGE = lambda x, y: fit_ridge(x, y, [1, 10, 100])


def made_up(n_per=4, seed=0, link=0.0):
    rng, rows = np.random.default_rng(seed), []
    for s in "ABCDE":
        for q in pd.date_range("2009-12-31", "2016-09-30", freq="QE"):
            day = q + pd.Timedelta(days=20)
            entry, exit_ = prices.trade_days(pd.DatetimeIndex(CAL), day, 20)
            pat = 100 + rng.normal(0, 10)
            rows.append({"event_id": f"{s}-{q:%Y-%m}", "symbol": s, "ticker": s, "quarter_end": q, "announced_on": day,
                         "entry_date": entry, "exit_date": exit_, "basis": "consolidated", "pat": pat,
                         "pat_ly": 95 + rng.normal(0, 10), "pat_prev": np.nan, "pbt": pat * 1.3, "pbt_ly": 120.0,
                         "revenue_ops": 1000 + rng.normal(0, 50), "revenue_ops_ly": 950.0,
                         "total_income": np.nan, "total_income_ly": np.nan, "noise": rng.normal(0, .05)})
    e = pd.DataFrame(rows).sort_values(["announced_on", "event_id"]).reset_index(drop=True)
    e = e.merge(results_features(e), left_on="event_id", right_index=True)
    e["target"] = link * e["profit_change"] + e["noise"]
    return e


def test_features_by_hand():
    e = made_up()
    a = e[e.symbol == "A"].reset_index(drop=True)
    r, b = a.iloc[9], a.iloc[8]
    assert r.income_growth == pytest.approx(np.log(r.revenue_ops / 950))
    assert r.profit_change == pytest.approx((r.pat - r.pat_ly) / 950)
    assert r.quarter_change == pytest.approx((r.pat - b.pat) / 950)
    assert r.speed_up == pytest.approx(r.profit_change - b.profit_change)
    assert r.surprise == pytest.approx((r.pat - r.pat_ly) / (a.pat - a.pat_ly)[1:9].std())
    assert a.surprise[:4].isna().all()


def test_merger_quarters_are_not_compared():
    e = made_up().drop(columns=NAMES)
    e.loc[30, "revenue_ops"] = 950.0 * 80
    f = results_features(e).loc[e.event_id[30]]
    assert f[["income_growth", "profit_change", "pretax_change", "surprise", "speed_up"]].isna().all()


def test_training_stops_before_the_gap():
    e = made_up()
    for year in (2014, 2015, 2016):
        last = e.loc[train_rows(e, CAL, year, 20), "exit_date"].max()
        first = CAL[np.searchsorted(CAL, np.datetime64(f"{year}-01-01"))]
        assert np.busday_count(last.date(), pd.Timestamp(first).date()) >= 20


def test_later_data_never_changes_a_forecast():
    e = made_up()
    whole = forecasts(e, CAL, CFG, RIDGE).set_index("event_id")["forecast"]
    past = e[e.announced_on < "2015-01-01"].copy()
    past.loc[past.exit_date >= "2015-01-01", "target"] = np.nan
    cut = forecasts(past, CAL, CFG, RIDGE).set_index("event_id")["forecast"]
    assert len(cut) == 20 and np.allclose(cut, whole.loc[cut.index])


def test_a_real_link_is_found_and_noise_is_not():
    def link(k, seed):
        e = made_up(seed=seed, link=k)
        f = forecasts(e, CAL, CFG, RIDGE).merge(e, on="event_id")
        return f["forecast"].corr(f["target"], method="spearman")
    assert np.mean([link(5.0, s) for s in range(5)]) > 0.4
    assert abs(np.mean([link(0.0, s) for s in range(20)])) < 0.08


def test_big_surprise_uses_only_earlier_days():
    e = made_up()
    whole = big_surprise(e)
    n = int((e.announced_on < "2013-01-01").sum())
    assert big_surprise(e[:n]).tolist() == whole[:n].tolist()
    assert 0.2 < whole[60:].mean() < 0.5


@pytest.mark.skipif(not (ROOT / "data/events/events.parquet").exists(), reason="needs the dataset")
def test_real_features_do_not_peek():
    from alphalens.holdout import load_events
    p = pd.read_parquet(ROOT / "data/prices/us_daily.parquet")
    e = load_events(load_settings())
    peek_check(results_features, e, p, sample=60)
    with pytest.raises(PeekingError):
        peek_check(lambda a, b: results_features(a).assign(z=(a.set_index("event_id")["pat"].rank())), e, p, sample=10)


def test_a_useful_extra_input_is_used_and_a_missing_one_is_filled():
    e = made_up(seed=1)
    rng = np.random.default_rng(2)
    e["score"] = e["target"] + rng.normal(0, .05, len(e))
    e.loc[rng.random(len(e)) < 0.3, "score"] = np.nan
    f = forecasts(e, CAL, CFG, RIDGE, names=[*NAMES, "score"]).merge(e, on="event_id")
    seen = f["score"].notna()
    assert f["forecast"].notna().all()
    assert f[seen]["forecast"].corr(f[seen]["target"], method="spearman") > 0.4
