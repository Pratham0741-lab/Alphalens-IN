"""Everything the dashboard shows, collected from the saved results. Nothing is trained or decided here."""
import json
from datetime import date

import numpy as np
import pandas as pd
import yaml

from .config import ROOT, load_settings
from .features import NAMES, results_features
from .final import fit_final, forecast
from .holdout import load_events

SAVED = ROOT / "reports/dashboard/data.json"
COMPANY = {"INFY": "Infosys", "WIPRO": "Wipro", "HDFCBANK": "HDFC Bank", "ICICIBANK": "ICICI Bank", "DRREDDY": "Dr Reddy's",
           "TATAMOTORS": "Tata Motors", "STER": "Sterlite", "VEDL": "Vedanta"}
SHARE = {"HDB": "HDFC Bank", "IBN": "ICICI Bank", "INFY": "Infosys", "RDY": "Dr Reddy's", "TTM": "Tata Motors", "WIT": "Wipro", "VEDL": "Vedanta / Sterlite"}
PDF_NAMES = {"total_income": "Total income", "revenue_ops": "Revenue from operations", "pbt": "Profit before tax", "tax": "Tax", "pat": "Net profit"}


def _json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _run(r, over="over_epi"):
    return {"over": r[over], **{k: r[k] for k in ("trades", "net_per_trade", "sharpe", "worst_fall", "win_rate", "yearly_turnover")}}


def strategies() -> list:
    out = []
    for step, ids, results in ((3, {"ridge": "Main model: six results numbers", "trees": "Decision trees on the same numbers", "big_surprise": "Buy only big positive surprises",
                                    "buy_all": "Buy after every result"}, 291),
                               (6, {"C1": "Image model on chart pictures", "C2": "Decision trees on 60 days of prices"}, 291),
                               (5, {"baseline": "Main model, on the results with text", "T1": "Main model + FinBERT", "T2": "Main model + Qwen", "T3": "Main model + both"}, 196)):
        runs = _json(f"reports/step{step}/results.json")["runs"]
        out += [{"id": k, "name": name, "step": step, "results": results, "runs": {x: _run(runs[f"{k}@{x}"]) for x in "123"}} for k, name in ids.items()]
    return out


def experiments() -> list:
    s3, s5, s6, s7 = (_json(f"reports/step{k}/results.json") for k in (3, 5, 6, 7))
    r, t, c = s3["runs"], s5["runs"], s6["runs"]
    one = lambda i, step, name, against, value, level, won: {"id": i, "step": step, "name": name, "against": against, "value": value, "level": level, "won": won}
    return [
        one("S1", 3, "Main model: six results numbers", "EPI", r["ridge@1"]["over_epi"], 95, bool(s3["decision"]["profit"])),
        one("S2", 3, "Decision trees on the same numbers", "EPI", r["trees@1"]["over_epi"], 95, None),
        one("S3", 3, "Buy after every result", "EPI", r["buy_all@1"]["over_epi"], 95, None),
        one("S4", 3, "Buy only big positive surprises", "EPI", r["big_surprise@1"]["over_epi"], 95, None),
        *(one(k, 5, n, "the main model", t[f"{k}@1"]["minus_baseline_99"], 99, s5["wins"][k]) for k, n in
          (("T1", "Text score from FinBERT added"), ("T2", "Text score from Qwen added"), ("T3", "Both text scores added"))),
        one("C1", 6, "Image model on chart pictures", "the same prices as numbers", c["C1@1"]["minus_C2_99"], 99, s6["C1_wins"]),
        one("C2", 6, "Decision trees on 60 days of prices", "buying after every result", c["C2@1"]["minus_buy_all_99"], 99, None),
        {**one("V1", 7, "PatchTST for the size of moves", "HAR, the simple method", s7["gain_99"], 99, s7["patchtst_wins"]), "unit": "error"}]


def _reason(model: dict, x: pd.Series) -> dict:
    """How much each input moved the forecast, in the units of the forecast."""
    push = []
    for n in NAMES:
        v = x[n] if pd.notna(x[n]) else model["middle"][n]
        push.append(model["weights"][n] * (min(max(v, model["low"][n]), model["high"][n]) - model["middle"][n]) / model["scale"][n])
    return {"inputs": [None if pd.isna(x[n]) else float(x[n]) for n in NAMES], "pushes": [float(p) for p in push],
            "start": model["constant"], "line": model["buy_above"]}


def trades() -> list:
    """Every tested result with the decision, the reason and the outcome. The model of each year is rebuilt and must repeat the saved forecast."""
    s, cfg = load_settings(), yaml.safe_load((ROOT / "config/step3.yaml").read_text(encoding="utf-8"))
    e, old = load_events(s), pd.read_parquet(ROOT / "data/interim/step3_forecasts.parquet").set_index("event_id")
    p = pd.read_parquet(ROOT / "data/prices/us_daily.parquet", columns=["ticker", "date"])
    cal = np.sort(p.loc[p["ticker"] == "EPI", "date"].to_numpy("datetime64[ns]"))
    x, e = results_features(e, not_comparable=cfg["not_comparable"]), e.set_index("event_id")
    models = {y: fit_final(e.reset_index(), cal, date(y, 1, 1), cfg) for y in range(2014, 2026)}
    out = []

    def add(i, r, inputs, model, said, bought, over, hidden):
        why = _reason(model, inputs)
        if abs(why["start"] + sum(why["pushes"]) - said) > 1e-9 or (said > why["line"]) != bought:
            raise ValueError(f"the reason for {i} does not add up to the saved forecast")
        out.append({"id": i, "company": COMPANY[r["symbol"]], "quarter": str(pd.Timestamp(r["quarter_end"]).date()), "announced": str(pd.Timestamp(r["announced_on"]).date()),
                    "entry": str(pd.Timestamp(r["entry_date"]).date()), "exit": str(pd.Timestamp(r["exit_date"]).date()), "hidden": hidden, "bought": bool(bought),
                    "forecast": float(said), "over": float(over), "epi": float(r["benchmark_return"]), "own": float(over + r["benchmark_return"]), **why})

    for i, f in old.iterrows():
        add(i, e.loc[i], x.loc[i], models[f["announced_on"].year], f["ridge_forecast"], f["buy_ridge"], f["over_1"], False)
    h = pd.read_parquet(ROOT / "data/holdout/final_forecasts.parquet")
    before = pd.read_parquet(ROOT / "data/interim/results_events.parquet")
    before = before[before["excluded"].isna() & (pd.to_datetime(before["announced_on"]) < pd.Timestamp(s.holdout.start))]
    xh = results_features(pd.concat([before, h[before.columns]], ignore_index=True), not_comparable=cfg["not_comparable"])
    lock = yaml.safe_load(s.paths.final_lock.read_text(encoding="utf-8"))["model"]["numbers"]
    assert np.allclose(forecast(lock, xh.loc[h["event_id"]]), h["forecast"], atol=1e-12)
    for _, r in h.iterrows():
        add(r["event_id"], r, xh.loc[r["event_id"]], lock, r["forecast"], r["buy"], r["over_1"], True)
    return sorted(out, key=lambda t: (t["announced"], t["id"]), reverse=True)


def pdf_pages() -> list:
    d = pd.read_csv(ROOT / "data/interim/scans/score_test.csv")
    info = {m["name"]: m for m in _json("data/interim/scans/truth.json")["pages"]}
    none = lambda v: None if pd.isna(v) else v
    return [{"name": n, "company": SHARE.get(info[n]["company"], info[n]["company"]), "quarter": info[n]["quarter"], "pages": info[n]["pages"],
             "rows": [{"number": PDF_NAMES[r.number], "column": r.column, "read": none(r.read), "true": r.true, "right": bool(r.right), "used": bool(r.used),
                       "sum": bool(r.sum_confirms), "why": none(r.why_not_used) or ""} for r in g.itertuples()]} for n, g in d.groupby("page")]


def log() -> list:
    out = []
    for line in (ROOT / "reports/experiments.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        out.append({"at": r.get("at") or _json("reports/final/holdout_opened.json")["opened_at"][:19] + "+00:00", "step": r["step"], "experiment": r["experiment"],
                    "trades": r.get("trades", r.get("bought")), "over": r.get("over_epi"), "error": r.get("errors"), "verdict": r.get("verdict")})
    return out


def collect() -> dict:
    s3, s4, s6, s7, final = (*(_json(f"reports/step{k}/results.json") if k != 4 else json.loads((ROOT / "reports/step4/test_runs.jsonl").read_text(encoding="utf-8").splitlines()[-1])
                               for k in (3, 4, 6, 7)), _json("reports/final/results.json"))
    return {"strategies": strategies(), "experiments": experiments(), "trades": trades(), "log": log(), "pdf": {**s4, "pages": pdf_pages()},
            "by_year": {y: {"model": s3["ridge_by_year"].get(y), "all": v} for y, v in s3["all_by_year"].items()},
            "volatility": {"errors": s7["errors"], "by_year": s7["by_year"], "days": s7["compared_on"]},
            "final": {"verdict": final["verdict"], "results": final["results"], "bought": final["bought"], "opened": _json("reports/final/holdout_opened.json")["opened_at"][:10],
                      "runs": {k: _run(v, "over_epi_t") for k, v in final["runs"].items()}}}


def load() -> dict:
    """Fresh from the data when it is there, otherwise the copy saved with the reports."""
    if (ROOT / "data/holdout/final_forecasts.parquet").exists():
        d = collect()
        SAVED.parent.mkdir(parents=True, exist_ok=True)
        SAVED.write_text(json.dumps(d, allow_nan=False, separators=(",", ":")), encoding="utf-8")
        return d
    if SAVED.exists():
        return json.loads(SAVED.read_text(encoding="utf-8"))
    raise SystemExit("no data to show: neither data/ nor reports/dashboard/data.json is here")
