"""Step 3 inputs: results numbers only, known on the announcement day."""
import numpy as np
import pandas as pd

NAMES = ["income_growth", "profit_change", "pretax_change", "surprise", "quarter_change", "speed_up"]


def _income(e: pd.DataFrame, end: str) -> pd.Series:
    """Revenue where both years print it, otherwise total income."""
    both = e["revenue_ops"].notna() & e["revenue_ops_ly"].notna()
    return e[f"revenue_ops{end}"].where(both, e[f"total_income{end}"])


def results_features(events: pd.DataFrame, prices=None, not_comparable: float = 3.0) -> pd.DataFrame:
    """One row per event, indexed by event_id. `prices` is accepted for the peeking check and not used."""
    e = events.sort_values("announced_on").reset_index(drop=True)
    now, last = _income(e, ""), _income(e, "_ly")
    ratio = now / last
    fair = ratio.between(1 / not_comparable, not_comparable)
    f = pd.DataFrame({"event_id": e["event_id"], "symbol": e["symbol"], "quarter_end": e["quarter_end"]})
    f["income_growth"] = np.log(ratio.where(fair))
    change = (e["pat"] - e["pat_ly"]).where(fair | ratio.isna())
    f["profit_change"] = change / last
    f["pretax_change"] = (e["pbt"] - e["pbt_ly"]).where(fair) / last
    usual = change.groupby(e["symbol"]).transform(lambda s: s.shift().rolling(8, min_periods=4).std())
    f["surprise"] = change / usual
    # What the company itself announced one quarter earlier.
    before = pd.DataFrame({"symbol": e["symbol"], "basis": e["basis"], "pat_before": e["pat"],
                           "change_before": f["profit_change"], "quarter_end": e["quarter_end"] + pd.offsets.QuarterEnd(1)})
    f["basis"] = e["basis"]
    f = f.merge(before, on=["symbol", "basis", "quarter_end"], how="left", validate="one_to_one")
    earlier = e["pat_prev"].fillna(f["pat_before"])
    f["quarter_change"] = (e["pat"] - earlier).where(fair) / last
    f["speed_up"] = f["profit_change"] - f["change_before"]
    return f.set_index("event_id")[NAMES].replace([np.inf, -np.inf], np.nan)
