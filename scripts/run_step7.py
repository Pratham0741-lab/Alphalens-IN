"""Step 7: does PatchTST forecast the size of daily moves better than HAR? Runs once and logs.
python run_step7.py dry   uses HAR with random noise instead of PatchTST and invented prices; it writes nothing."""
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from alphalens.charts import years
from alphalens.config import ROOT
from alphalens.moves import SPANS, fit_har, har_forecast, qlike, table
from alphalens.report import mean_range
from run_step3 import LOG, load
from step7.train import CFG, OUT, P, marks, test_days


def compare(s, cal, first, last, theirs):
    """One row per share and test day with both forecasts and both errors."""
    parts, info = [], {}
    for year in range(first, last + 1):
        train, _, _ = years(s, cal, year, CFG["gap_days"])
        ask, tr = test_days(s, year), s[train]
        m = fit_har(tr)
        har = har_forecast(m, tr, s[ask])
        v, epochs = theirs(year, har)
        assert len(v) == ask.sum() and np.isfinite(v).all() and (v > 0).all() and tr["exit_date"].max().year < year
        info[year] = {"training_days": int(train.sum()), "har_weights": [round(float(x), 3) for x in m.coef_], "epochs": epochs}
        parts.append(s[ask].assign(year=year, har=har, patchtst=v))
    d = pd.concat(parts, ignore_index=True)
    d["same_again"] = np.exp(d[f"last_{SPANS[-1]}"])
    for k in ("har", "patchtst", "same_again"):
        d[f"error_{k}"] = qlike(d["target"], d[k])
    return d, info


def judge(d):
    gain, day, errors = d["error_har"] - d["error_patchtst"], d["entry_date"], ["error_har", "error_patchtst", "error_same_again"]
    group = lambda k: d.groupby(k)[errors].mean().round(4).assign(days=d.groupby(k).size()).to_dict("index")
    res = {"compared_on": len(d), "quarters": int(pd.PeriodIndex(day, freq="Q").nunique()), "errors": d[errors].mean().to_dict(),
           "gain_95": mean_range(gain, day), "gain_99": mean_range(gain, day, level=0.99), "patchtst_closer": float((gain > 0).mean()),
           "average_actual_over_forecast": {k: float((d["target"] / d[k]).mean()) for k in ("har", "patchtst")}, "by_share": group("ticker"), "by_year": group("year")}
    res["patchtst_wins"] = res["gain_99"][1] > 0
    return res


def trained(year, _):
    r = [np.load(OUT / f"{year}_{k}.npz") for k in P["seeds"]]
    return np.mean([x["test"] for x in r], axis=0), [int(x["epochs"]) for x in r]


def main():
    plan = marks()
    done = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()]
    if json.loads((OUT / "plan.json").read_text(encoding="utf-8")) != plan or any(d["plan"] != plan for d in done if d["step"] == 7):
        raise SystemExit("refused: a plan file changed after the first training")
    cfg, _, p, cal = load()
    s, _ = table(p, cal, CFG["horizon"])
    assert sorted(CFG["shares"]) == sorted(s["ticker"].unique())
    d, info = compare(s, cal, cfg["training"]["first_test_year"], cfg["training"]["last_test_year"], trained)
    res = {**judge(d), "years": info}
    out = ROOT / "reports/step7"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    d.to_parquet(ROOT / "data/interim/step7_forecasts.parquet", index=False)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "step": 7, "plan": plan, "experiment": "V1",
                            "days": len(d), "errors": res["errors"], "har_minus_patchtst_99": res["gain_99"]}) + "\n")
    print(json.dumps(res, default=str))


def dry():
    from step7.dry_run import invented
    p, cal = invented("usual", shares=4)
    s, _ = table(p, cal)
    for size in (0.0, 0.3):
        rng = np.random.default_rng(0)
        d, info = compare(s, cal, 2014, 2019, lambda year, har: (har * np.exp(rng.normal(0, size, len(har))), None))
        r = judge(d)
        print(size, {k: r[k] for k in ("compared_on", "quarters", "errors", "gain_99", "patchtst_closer", "patchtst_wins")}, info[2019])


if __name__ == "__main__":
    dry() if sys.argv[1:] == ["dry"] else main()
