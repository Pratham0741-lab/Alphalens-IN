"""Builds one row per company and quarter from the filings of that results season.

Rules (PLAN.md):
- The date comes from the filing text. SEC's own time only limits how late it can be,
  because companies often send SEC a copy days later.
- Numbers come only from filings released with that announcement, never later ones.
- A doubtful date means the event is left out, with the reason recorded.
"""
from collections import Counter, defaultdict

import pandas as pd

from . import results as R

BANKS = {"HDFCBANK", "ICICIBANK"}          # quarterly bank results are standalone
TO_CRORE = {"crore": 1.0, "lakh": 0.01, "million": 0.1}
UNITS = {"INFY": "crore", "WIPRO": "million", "DRREDDY": "million", "TATAMOTORS": "crore",
         "ICICIBANK": "crore", "HDFCBANK": "lakh", "VEDL": "crore", "STER": "crore"}
MONEY = ("total_income", "revenue_ops", "pbt", "exceptional", "tax", "pat", "pat_owners")
COPY_DAYS = 12                             # an undated filing this soon after counts as a copy


def read_filing(rows, quarter, upper) -> dict:
    """What one filing says about the quarter's results."""
    return {
        "tables": R.tables(rows, quarter),
        "meeting": R.meeting_dates(rows, quarter, upper),
        "announced": R.announced_dates(rows, quarter, upper),
        "dateline": R.datelines(rows, quarter, upper),
        "ended": R.end_time(rows),
    }


def pick_date(filings) -> tuple:
    """(date, evidence, reason it is doubtful). filings: dicts from read_filing."""
    per, weak = [], []
    for f in filings:
        strong = set(f["meeting"]) | set(f["announced"])
        if strong and (f["tables"] or f["announced"]):
            per.append(strong)
        elif f["tables"] and f["dateline"]:
            if len(set(f["dateline"])) == 1:
                weak.append(set(f["dateline"]))   # every dated page of a results filing agrees
    per = per or weak                      # page dates count only when nothing names the results
    if not per:
        return None, 0, "no announcement date in the text"
    first = min(min(s) for s in per)
    same = [s for s in per if first in s]
    if any(len(s) > 1 for s in same):
        return None, len(same), "text gives more than one date"
    return first, len(same), None


def pick_numbers(symbol, tables) -> tuple[dict, str, int, bool]:
    """Numbers in crore, their basis, how many tables agree, and whether any disagree."""
    want = "standalone" if symbol in BANKS else "consolidated"
    groups = defaultdict(list)
    for t in tables:
        # Wipro prints rupees first, then a dollar translation, so its header mentions both.
        rupees = t.currency not in ("USD", "GBP") or (symbol == "WIPRO" and t.columns == (1, None, 0))
        if not rupees or "pat" not in t.numbers:
            continue
        unit = t.unit if t.unit in TO_CRORE else UNITS[symbol]
        if t.unit == "unknown" and symbol in ("STER", "TATAMOTORS") and float(t.numbers["pat"][0]).is_integer():
            unit = "lakh"                  # their crore tables always print paise, lakh ones never
        if symbol in ("TATAMOTORS", "VEDL", "STER") and unit == "million":
            continue                       # Jaguar Land Rover and other subsidiaries
        basis = t.basis if t.basis != "unknown" else ("standalone" if symbol in BANKS else "unknown")
        k = TO_CRORE[unit]
        n = {f: [None if x is None else round(x * k, 4) for x in v] if f in MONEY else v
             for f, v in t.numbers.items()}
        groups[basis].append((n, t))
    for basis in (want, "unknown", "standalone", "consolidated"):
        if groups[basis]:
            g = groups[basis]
            votes = Counter(round(n["pat"][0]) for n, _ in g)
            best = max(g, key=lambda x: (x[1].basis != "unknown", x[1].exact, x[0]["pat"][1] is not None,
                                         votes[round(x[0]["pat"][0])], len(x[0])))
            out_exact = best[1].exact
            for n, _ in g:                 # a line this table lacks may be in its twin
                if n["pat"][0] == best[0]["pat"][0]:
                    for f, v in n.items():
                        best[0].setdefault(f, v)
            out = dict(best[0])
            out["year_inferred"], out["exact"] = best[1].year_inferred, out_exact
            spread = [v for v in votes if abs(v - round(out["pat"][0])) > max(2, 0.002 * abs(v))]
            return out, basis, votes[round(out["pat"][0])], bool(spread)
    return {}, "", 0, False


def build(symbol_on, cik, quarter, filings) -> dict:
    """One event. filings: (accession, SEC time in India, read_filing dict), oldest first."""
    day, support, why = pick_date([f for _, _, f in filings])
    row = {"cik": cik, "quarter_end": quarter, "announced_on": day, "date_support": support,
           "excluded": why}
    if day is None:
        return row
    row["symbol"] = symbol = symbol_on(cik, day)
    own = []
    for acc, seen, f in filings:
        dates = set(f["meeting"]) | set(f["announced"])
        if day in dates or (not dates and 0 <= (seen.normalize() - day).days <= COPY_DAYS):
            own.append((acc, seen, f))
    seen = [s for _, s, _ in own]
    row["sec_time_ist"] = min(seen) if seen else None
    ended = [f["ended"] for _, _, f in own if f["ended"] and f["tables"]]
    row["board_ended"] = ended[0] if ended else None
    n, row["basis"], row["tables_agree"], row["tables_differ"] = pick_numbers(
        symbol, [t for _, _, f in own for t in f["tables"]])
    row["filings"] = ",".join(a for a, _, f in own if f["tables"])
    row["year_inferred"], row["exact"] = n.pop("year_inferred", False), n.pop("exact", False)
    for f, v in n.items():
        row[f], row[f + "_prev"], row[f + "_ly"] = v
    if not n:
        row["excluded"] = "no results table found"
    return row


def odd_size(e: pd.DataFrame) -> pd.Series:
    """True where income is ten times off the company's nearby quarters: a unit mistake."""
    income = e["revenue_ops"].fillna(e["total_income"]) if "revenue_ops" in e else e["total_income"]
    key = [e["cik"], e["basis"]]
    typical = income.groupby(key).transform(lambda x: x.rolling(9, center=True, min_periods=1).median())
    ratio = income / typical
    return (ratio > 10) | (ratio < 0.1) | (income <= 0)
