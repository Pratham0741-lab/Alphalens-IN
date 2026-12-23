"""Step 3: runs the tests written down in config/step3.yaml, logs all of them, changes nothing afterwards."""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import yaml

from alphalens.backtest import run
from alphalens.config import ROOT, load_settings
from alphalens.costs import Costs
from alphalens.features import results_features
from alphalens.holdout import load_events
from alphalens.report import account_stats, difference_range, mean_range, rank_link, summary
from alphalens.walkforward import big_surprise, fit_ridge, fit_trees, forecasts

PLAN, LOG = ROOT / "config/step3.yaml", ROOT / "reports/experiments.jsonl"


def load():
    cfg = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    e = load_events(load_settings()).sort_values(["announced_on", "event_id"]).reset_index(drop=True)
    e = e.merge(results_features(e, not_comparable=cfg["not_comparable"]), left_on="event_id", right_index=True)
    e["target"] = e["gross_return"] - e["benchmark_return"]
    p = pd.read_parquet(ROOT / "data/prices/us_daily.parquet")
    return cfg, e, p, p.loc[p["ticker"] == "EPI", "date"].sort_values().to_numpy("datetime64[ns]")


def ridge(cfg):
    return lambda x, y: fit_ridge(x, y, cfg["experiments"]["ridge"]["strengths"])


def luck(seeds):
    """The forecast-outcome link when training returns are shuffled."""
    cfg, e, _, cal = load()
    y = e.set_index("event_id")["target"]
    out = []
    for s in seeds:
        f = forecasts(e, cal, cfg, ridge(cfg), shuffle=np.random.default_rng(s))
        out.append(float(np.corrcoef(f["forecast"].rank(), y.loc[f["event_id"]].rank())[0, 1]))
    return out


def test_all():
    cfg, e, p, cal = load()
    t = cfg["training"]
    test = e[e["announced_on"].dt.year.between(t["first_test_year"], t["last_test_year"])].reset_index(drop=True)
    rules, links = {}, {}
    for name, fit in (("ridge", ridge(cfg)), ("trees", lambda x, y: fit_trees(x, y, cfg["experiments"]["trees"]))):
        f = forecasts(e, cal, cfg, fit).set_index("event_id").loc[test["event_id"]].reset_index()
        rules[name] = (f["forecast"] > f["cutoff"]).to_numpy()
        links[name] = rank_link(f["forecast"], test["target"], test["entry_date"])
        test[f"{name}_forecast"] = f["forecast"]
        if name == "ridge":
            strengths = f.groupby("trained_on")["strength"].first().to_dict()
    rules["buy_all"] = np.ones(len(test), bool)
    rules["big_surprise"] = big_surprise(e).loc[e["event_id"].isin(test["event_id"])].to_numpy()
    s = test["surprise"].notna()
    links["surprise itself"] = rank_link(test.loc[s, "surprise"], test.loc[s, "target"], test.loc[s, "entry_date"])
    res = {"test_events": len(test), "links": links, "ridge_strengths": strengths, "runs": {}}
    for x in cfg["slippage"]:
        decide = test[["event_id", "ticker", "entry_date"]].assign(known_at=test["announced_at"])
        everything, _, _ = run(decide, p, Costs.load(x), cal, load_settings().trade.hold_days)
        net = everything.set_index("event_id").loc[test["event_id"], "net_return"].to_numpy()
        over = net - test["benchmark_return"].to_numpy()
        test[f"over_{x}"] = over
        for name, mask in rules.items():
            tr, skipped, acc = run(decide[mask], p, Costs.load(x), cal, load_settings().trade.hold_days)
            r = summary(tr, acc)
            r["over_epi"] = mean_range(over[mask], test.loc[mask, "entry_date"])
            r["skipped"] = len(skipped)
            for other in ("buy_all", "big_surprise"):
                if name != other:
                    r[f"minus_{other}"] = difference_range(over, mask, rules[other], test["entry_date"])
            res["runs"][f"{name}@{x}"] = r
    epi = p[p["ticker"] == "EPI"].sort_values("date").set_index("date")
    grow = epi["split"].cumprod() * epi["close"] * (1 + epi["dividend"] / epi["close"]).cumprod()
    held = grow.loc[test["entry_date"].min():test["exit_date"].max()]
    res["epi_held_throughout"] = account_stats(pd.DataFrame({"value": held, "invested": held, "bought": 0.0}))
    main = test.assign(year=test["announced_on"].dt.year)[rules["ridge"]]
    res["ridge_by_year"] = main.groupby("year")["over_1"].agg(["count", "mean"]).round(4).to_dict("index")
    res["all_by_year"] = test.groupby(test["announced_on"].dt.year)["over_1"].agg(["count", "mean"]).round(4).to_dict("index")
    res["ridge_by_company"] = main.groupby("symbol")["over_1"].agg(["count", "mean"]).round(4).to_dict("index")
    keep = test[["event_id", "announced_on", "entry_date", "ridge_forecast", "trees_forecast", "target", "over_1", "over_2", "over_3"]]
    for name, mask in rules.items():
        keep = keep.assign(**{f"buy_{name}": mask})
    return res, keep


def main():
    mark = hashlib.sha256(PLAN.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    done = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines()] if LOG.exists() else []
    if old := {d["plan"] for d in done if d["step"] == 3} - {mark}:
        raise SystemExit(f"refused: config/step3.yaml changed after the first run ({len(old)} earlier version)")
    with ProcessPoolExecutor(11) as ex:
        shuffled = [ex.submit(luck, range(k, 500, 10)) for k in range(10)]
        res, keep = ex.submit(test_all).result()
        res["luck"] = sorted(x for f in shuffled for x in f.result())
    L, r = np.array(res["luck"]), res["runs"]
    res["luck_middle_95"] = [float(x) for x in np.quantile(L, [0.025, 0.975])]
    res["luck_as_good"] = float((L >= res["links"]["ridge"][0]).mean())
    res["decision"] = {"profit": r["ridge@1"]["over_epi"][1] > 0 and r["ridge@2"]["over_epi"][1] > 0,
                       "adds_value": r["ridge@1"]["minus_buy_all"][1] > 0}
    out = ROOT / "reports/step3"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    keep.to_parquet(ROOT / "data/interim/step3_forecasts.parquet", index=False)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(LOG, "a", encoding="utf-8") as f:
        for name, v in r.items():
            f.write(json.dumps({"at": now, "step": 3, "plan": mark, "experiment": name, "trades": v["trades"],
                                "over_epi": v["over_epi"], "net_per_trade": v["net_per_trade"]}) + "\n")
    res.pop("luck")
    print(json.dumps(res, indent=None, default=str))


if __name__ == "__main__":
    main()
