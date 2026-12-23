"""Step 5: do FinBERT's or Qwen's scores of the text improve the Step 3 model? Runs T1, T2 and T3 once and logs them."""
import hashlib
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import yaml

from alphalens.backtest import run
from alphalens.config import ROOT, load_settings
from alphalens.costs import Costs
from alphalens.features import NAMES
from alphalens.report import difference_range, mean_range, rank_link, summary
from alphalens.text import quoted
from alphalens.walkforward import forecasts
from run_step3 import LOG, load, ridge

TEXT = ROOT / "data/interim/text"
PLANS = [ROOT / "config/steps4to7.yaml", ROOT / "config/step5.yaml"]
EXTRA = {"T1": ["finbert"], "T2": ["qwen"], "T3": ["finbert", "qwen"]}
PUBLIC = {"finbert": "2020-01-01", "qwen": "2025-04-29"}


def scores() -> tuple[pd.DataFrame, dict]:
    """One row per result: words, both scores. An answer of Qwen's counts only with a word-for-word quote."""
    texts = {t["event_id"]: t for t in json.loads((TEXT / "texts.json").read_text(encoding="utf-8"))}
    d = pd.DataFrame({"words": {k: t["words"] for k, t in texts.items()}})
    fin = json.loads((TEXT / "finbert.json").read_text(encoding="utf-8"))
    d["finbert"] = pd.Series({k: v["finbert"] for k, v in fin.items()})
    kept, count = {}, {"answers": 0, "empty": 0, "quote_not_found": 0, "kept": 0, "unreadable": 0}
    for line in (TEXT / "qwen_answers.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        full, good = "\n".join(texts[r["event_id"]]["text"]), []
        try:
            answers = json.loads(r["answer"])
        except json.JSONDecodeError:
            count["unreadable"] += 1
            continue
        for a in answers.values():
            count["answers"] += 1
            if not a["quote"].strip():
                count["empty"] += 1
            elif not quoted(a["quote"], full):
                count["quote_not_found"] += 1
            else:
                count["kept"] += 1
                good.append(a["score"])
        if good:
            kept[r["event_id"]] = float(np.mean(good))
    d["qwen"] = pd.Series(kept, dtype=float)
    return d, count


def main():
    marks = {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in PLANS}
    done = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()]
    if any(d["plan"] != marks for d in done if d["step"] == 5):
        raise SystemExit("refused: a plan file changed after the first run")
    smallest = int(yaml.safe_load(PLANS[1].read_text(encoding="utf-8"))["text"]["smallest"].split()[0])
    cfg, e, p, cal = load()
    s, count = scores()
    e = e.merge(s, left_on="event_id", right_index=True, how="left", validate="one_to_one")
    e.loc[e["words"] < smallest, ["finbert", "qwen"]] = np.nan
    assert e.loc[e["words"] >= smallest, "finbert"].notna().all()

    first, last = cfg["training"]["first_test_year"], cfg["training"]["last_test_year"]
    test = e[e["announced_on"].dt.year.between(first, last) & (e["words"] >= smallest)].reset_index(drop=True)
    old = pd.read_parquet(ROOT / "data/interim/step3_forecasts.parquet").set_index("event_id")
    rules, trained = {}, {}
    for name, extra in {"baseline": [], **EXTRA}.items():
        f = forecasts(e, cal, cfg, ridge(cfg), names=NAMES + extra).set_index("event_id")
        if name == "baseline":           # must be exactly the Step 3 model
            assert np.allclose(f.loc[old.index, "forecast"], old["ridge_forecast"], atol=1e-12)
            assert ((f["forecast"] > f["cutoff"]).loc[old.index] == old["buy_ridge"]).all()
        f = f.loc[test["event_id"]]
        rules[name] = (f["forecast"] > f["cutoff"]).to_numpy()
        test[f"{name}_forecast"] = f["forecast"].to_numpy()
        trained[name] = {int(k): float(v) for k, v in f.groupby("trained_on")["strength"].first().items()}
    rules["buy_all"] = np.ones(len(test), bool)

    day, res = test["entry_date"], {"compared_on": len(test), "qwen_answers": count, "ridge_strengths": trained, "runs": {}, "links": {}}
    res["qwen_missing_in_test"] = int(test["qwen"].isna().sum())
    for x in cfg["slippage"]:
        decide = test[["event_id", "ticker", "entry_date"]].assign(known_at=test["announced_at"])
        everything, _, _ = run(decide, p, Costs.load(x), cal, load_settings().trade.hold_days)
        over = everything.set_index("event_id").loc[test["event_id"], "net_return"].to_numpy() - test["benchmark_return"].to_numpy()
        assert np.allclose(over, old.loc[test["event_id"], f"over_{x}"])
        test[f"over_{x}"] = over
        for name, mask in rules.items():
            tr, _, acc = run(decide[mask], p, Costs.load(x), cal, load_settings().trade.hold_days)
            r = summary(tr, acc)
            r["over_epi"] = mean_range(over[mask], day[mask])
            if name in EXTRA:
                r["changed_decisions"] = int((mask != rules["baseline"]).sum())
                r["minus_baseline_95"] = difference_range(over, mask, rules["baseline"], day)
                r["minus_baseline_99"] = difference_range(over, mask, rules["baseline"], day, level=0.99)
                r["minus_buy_all_95"] = difference_range(over, mask, rules["buy_all"], day)
            res["runs"][f"{name}@{x}"] = r
    for k, since in PUBLIC.items():
        has = test[k].notna()
        for part, m in (("all", has), ("before", has & (test["announced_on"] < since)), ("after", has & (test["announced_on"] >= since))):
            v = {"results": int(m.sum()), "link": rank_link(test.loc[m, k], test.loc[m, "target"], day[m]) if m.sum() >= 20 else None}
            name = "T1" if k == "finbert" else "T2"
            for who in ("baseline", name):
                b = m & rules[who]
                v[who] = [int(b.sum()), *(mean_range(test.loc[b, "over_1"], day[b]) if b.sum() >= 20 else [float(test.loc[b, "over_1"].mean())])]
            res["links"][f"{k} {part}"] = v
    res["wins"] = {t: res["runs"][f"{t}@1"]["minus_baseline_99"][1] > 0 for t in EXTRA}
    out = ROOT / "reports/step5"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    test[["event_id", "announced_on", "words", "finbert", "qwen", "target", "over_1", *(f"{n}_forecast" for n in ("baseline", *EXTRA))]].assign(
        **{f"buy_{n}": m for n, m in rules.items()}).to_parquet(ROOT / "data/interim/step5_forecasts.parquet", index=False)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(LOG, "a", encoding="utf-8") as f:
        for name, v in res["runs"].items():
            if name[:2] in EXTRA:
                f.write(json.dumps({"at": now, "step": 5, "plan": marks, "experiment": name, "trades": v["trades"], "over_epi": v["over_epi"],
                                    "net_per_trade": v["net_per_trade"], "minus_baseline_99": v["minus_baseline_99"]}) + "\n")
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main()
