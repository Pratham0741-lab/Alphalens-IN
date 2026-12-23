"""Writes config/final_model_lock.yaml, once. Uses visible results only."""
from datetime import datetime, timezone

import pandas as pd
import yaml

from alphalens.config import ROOT, load_settings
from alphalens.final import fit_final, mark, table_mark
from alphalens.holdout import load_events, lock_mark

TEXT = """# The final model and its one test. Written before the hidden results were opened.
# final_test.py refuses to open them if any file listed below has changed, or without this file's fingerprint.
# After the test nothing here may be changed, and there is no second test.
"""
RULES = yaml.safe_load("""
settings:
  hidden_period: results announced 2025-11-15 to 2026-11-14, both included; 16 usable results were stored apart in Step 1b
  trade: buy the US-listed share at the first US open on a later day than the results, sell at the open 20 trading days later, 10000 dollars a trade
  costs: config/costs.yaml, slippage 1x, 2x and 3x
  compared_with: EPI with dividends, over the same days
  no_retraining: the numbers above are used for the whole hidden period
  earlier_results: a company's results announced before the hidden period may be used for its inputs, also the three of October 2025 that were left out of training
  prices: >-
    same source as before (EODHD through Firecrawl), the five shares still listed (HDB, IBN, INFY, RDY, WIT) and EPI, November 2025 to December 2026.
    Splits and dividends are checked against the companies' own documents, and every correction is written in a file before the results are opened
  left_out_parts: text, charts and PatchTST did not win their tests, so there is nothing to add or remove one at a time
  failed_run: only a crash may be fixed and rerun, with the reason logged and this model unchanged

pass_mark:
  least_trades: 5
  least_quarters: 3
  rule: >-
    the average return of the bought trades over EPI, after costs, is above zero over the whole 95% range, at 1x and at 2x slippage,
    in both ways of measuring the range: whole quarters redrawn together (as in Step 3), and Student's t over single trades
  why_two: with 16 results the Step 3 range alone would pass 9% of the time without any edge; both together pass 2% of the time
  if_fewer: with fewer than 5 trades or 3 quarters the verdict is "too few trades to judge"
  what_it_can_see: a true edge of 4 points a trade would pass about 1 time in 3; about 8 points are needed to pass 4 times in 5
  pass_means: the model did well in one fresh year. It is not proof of a profit, because Step 3 showed none on 291 results
  fail_means: no profit was shown. It does not prove that there is no edge
  also_reported: [every trade, buying after every result, bought minus not bought, 3x slippage, Sharpe, worst fall, win rate, turnover]

expected: a fail, because the same model lost 0.53% a trade against EPI on the visible years
""")
CODE = ["src/alphalens/" + f + ".py" for f in ("final", "features", "walkforward", "backtest", "costs", "prices", "report", "holdout", "config")]
FILES = [*CODE, "scripts/step8/final_test.py", "config/step3.yaml", "config/costs.yaml", "config/settings.yaml", "data/interim/results_events.parquet"]


def main():
    s = load_settings()
    if s.paths.final_lock.exists() or s.paths.holdout_receipt.exists():
        raise SystemExit("refused: the lock is already written")
    e, cfg = load_events(s), yaml.safe_load((ROOT / "config/step3.yaml").read_text(encoding="utf-8"))
    p = pd.read_parquet(ROOT / "data/prices/us_daily.parquet")
    cal = p.loc[p["ticker"] == "EPI", "date"].sort_values().to_numpy("datetime64[ns]")
    lock = {"model": {"name": "Step 3 ridge on six results numbers", "how": "each input is held between low and high, a missing one gets the middle, then minus middle, "
                      "divided by scale, times weight; add them up with the constant; buy when the sum is above buy_above",
                      "numbers": fit_final(e, cal, s.holdout.start, cfg)}, **RULES,
            "files": {f: mark(ROOT / f) for f in FILES},
            "visible_results": {"rows": len(e), "columns": list(e.columns), "fingerprint": table_mark(e, e.columns)},
            "locked_on": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with open(s.paths.final_lock, "x", encoding="utf-8", newline="\n") as f:
        f.write(TEXT + yaml.safe_dump(lock, sort_keys=False, width=150, allow_unicode=True))
    print(lock_mark(s))


if __name__ == "__main__":
    main()
