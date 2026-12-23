"""Step 6: do chart pictures (C1) beat the same prices as numbers (C2) and buying after every result? Runs once and logs.
python run_step6.py dry   uses random forecasts instead, to test this script; it writes nothing."""
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from alphalens.backtest import run
from alphalens.charts import result_windows, samples, years
from alphalens.config import ROOT, load_settings
from alphalens.costs import Costs
from alphalens.report import difference_range, mean_range, rank_link, summary
from alphalens.walkforward import fit_trees
from run_step3 import LOG, load
from step6.train import CFG, OUT, marks, scale


def forecasts(e, s, w, cal, first, last, dry):
    """Forecast and cutoff of both models for every test result, and forecasts for every 5th day of the test years."""
    events, days, epochs, rng = [], [], {}, np.random.default_rng(0)
    we, flat = result_windows(e_ := e.reset_index(drop=True), PRICES), lambda x: x.reshape(len(x), -1)
    for year in range(first, last + 1):
        train, _, _ = years(s, cal, year, CFG["gap_days"])
        ev, dy = (e_["announced_on"].dt.year == year).to_numpy(), (s["entry_date"].dt.year == year).to_numpy()
        if dry:
            got = {m: [rng.normal(size=n.sum()) for n in (train, ev, dy)] for m in ("C1", "C2")}
        else:
            r = [np.load(OUT / f"{year}_{k}.npz") for k in CFG["C1"]["seeds"]]
            epochs[year] = [int(x["epochs"]) for x in r]
            got = {"C1": [np.mean([x[k] for x in r], axis=0) for k in ("train", "results", "days")]}
            to, back = scale(s.loc[train, "target"].to_numpy(), CFG["clip"])
            m = fit_trees(flat(w[train]), to(s.loc[train, "target"].to_numpy()), CFG["C2"])
            got["C2"] = [back(m.predict(flat(x))) for x in (w[train], we[ev], w[dy])]
        assert all([len(a) for a in v] == [train.sum(), ev.sum(), dy.sum()] for v in got.values())
        events.append(e_.loc[ev, ["event_id"]].assign(trained_on=int(train.sum()), **{f"{m}_forecast": v[1] for m, v in got.items()},
                                                      **{f"{m}_cutoff": np.median(v[0]) for m, v in got.items()}))
        days.append(s[dy].assign(**{m: v[2] for m, v in got.items()}))
    return pd.concat(events, ignore_index=True), pd.concat(days, ignore_index=True), epochs


def main(dry=False):
    global PRICES
    plan = marks()
    done = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()]
    if not dry and json.loads((OUT / "plan.json").read_text(encoding="utf-8")) != plan or any(d["plan"] != plan for d in done if d["step"] == 6):
        raise SystemExit("refused: a plan file changed after the first training")
    cfg, e, PRICES, cal = load()
    first, last, hold = cfg["training"]["first_test_year"], cfg["training"]["last_test_year"], load_settings().trade.hold_days
    s, w = samples(PRICES, cal, CFG["hold"])
    f, days, epochs = forecasts(e, s, w, cal, first, last, dry)
    test = e.merge(f, on="event_id", validate="one_to_one").reset_index(drop=True)
    old = pd.read_parquet(ROOT / "data/interim/step3_forecasts.parquet").set_index("event_id")
    assert set(old.index) == set(test["event_id"]) and hold == CFG["hold"]
    rules = {m: (test[f"{m}_forecast"] > test[f"{m}_cutoff"]).to_numpy() for m in ("C1", "C2")}
    rules["buy_all"] = np.ones(len(test), bool)

    day = test["entry_date"]
    res = {"compared_on": len(test), "epochs": epochs, "runs": {}, "links": {
        m: {"results": rank_link(test[f"{m}_forecast"], test["target"], day), "every_5th_day": [len(days), *rank_link(days[m], days["target"], days["entry_date"])]}
        for m in ("C1", "C2")}, "bought_the_same": int((rules["C1"] == rules["C2"]).sum())}
    for x in cfg["slippage"]:
        decide = test[["event_id", "ticker", "entry_date"]].assign(known_at=test["announced_at"])
        everything, _, _ = run(decide, PRICES, Costs.load(x), cal, hold)
        over = everything.set_index("event_id").loc[test["event_id"], "net_return"].to_numpy() - test["benchmark_return"].to_numpy()
        assert np.allclose(over, old.loc[test["event_id"], f"over_{x}"])
        test[f"over_{x}"] = over
        for name, mask in rules.items():
            tr, _, acc = run(decide[mask], PRICES, Costs.load(x), cal, hold)
            r = summary(tr, acc)
            r["over_epi"] = mean_range(over[mask], day[mask])
            for other in {"C1": ("C2", "buy_all"), "C2": ("buy_all",)}.get(name, ()):
                for level in (0.95, 0.99):
                    r[f"minus_{other}_{level * 100:.0f}"] = difference_range(over, mask, rules[other], day, level=level)
            res["runs"][f"{name}@{x}"] = r
    c1 = res["runs"]["C1@1"]
    res["C1_wins"] = c1["minus_C2_99"][1] > 0 and c1["minus_buy_all_99"][1] > 0
    res["by_year"] = {m: test[k].groupby(test["announced_on"].dt.year)["over_1"].agg(["count", "mean"]).round(4).to_dict("index") for m, k in rules.items()}
    if dry:
        return print(json.dumps(res, default=str)[:1500])
    out = ROOT / "reports/step6"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    test[["event_id", "announced_on", "entry_date", "target", "over_1", "C1_forecast", "C1_cutoff", "C2_forecast", "C2_cutoff"]].assign(
        **{f"buy_{n}": m for n, m in rules.items()}).to_parquet(ROOT / "data/interim/step6_forecasts.parquet", index=False)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(LOG, "a", encoding="utf-8") as g:
        for name, v in res["runs"].items():
            if name[:2] in ("C1", "C2"):
                g.write(json.dumps({"at": now, "step": 6, "plan": plan, "experiment": name, "trades": v["trades"], "over_epi": v["over_epi"],
                                    "net_per_trade": v["net_per_trade"], "minus_buy_all_99": v["minus_buy_all_99"],
                                    **({"minus_C2_99": v["minus_C2_99"]} if name[:2] == "C1" else {})}) + "\n")
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main(sys.argv[1:] == ["dry"])
