"""Prices for the final test -> data/holdout/us_daily.parquet. The hidden results are not read."""
import hashlib

import numpy as np
import pandas as pd
import yaml

from alphalens.config import ROOT, load_settings
from alphalens.prices import read_export, with_actions


def main():
    if load_settings().paths.holdout_receipt.exists():
        raise SystemExit("refused: the hidden results are already open, so prices are frozen")
    cfg = yaml.safe_load((ROOT / "config/us_prices_final.yaml").read_text(encoding="utf-8"))
    raw = read_export(ROOT / cfg["file"])
    assert set(raw["ticker"]) == set(cfg["tickers"]) and raw["date"].min() == pd.Timestamp(cfg["first_day"])
    p = pd.concat([with_actions(g, cfg["splits"].get(t, {}), cfg["dividend_fixes"].get(t, {})) for t, g in raw.groupby("ticker")], ignore_index=True)
    old = pd.read_parquet(ROOT / "data/prices/us_daily.parquet")
    both = p.merge(old, on=["ticker", "date"], suffixes=("", "_old"))
    assert len(both) == 60 and all(np.allclose(both[c], both[c + "_old"]) for c in ("open", "high", "low", "close", "volume", "split", "dividend"))
    out = ROOT / "data/holdout/us_daily.parquet"
    p.to_parquet(out, index=False)
    paid = p[p["dividend"] > 0]
    print(len(p), "rows,", p["date"].min().date(), "to", p["date"].max().date(), "| splits:", int((p["split"] != 1).sum()))
    print(paid[["ticker", "date", "dividend"]].to_string(index=False, float_format="%.4f"))
    print("fingerprint", hashlib.sha256(p.to_csv(index=False, float_format="%.10g").encode()).hexdigest())


if __name__ == "__main__":
    main()
