"""Rules for dating an event, choosing its numbers, and index membership."""
import pandas as pd

from alphalens import events as E
from alphalens.results import Table

Q, D = pd.Timestamp("2010-12-31"), pd.Timestamp


def table(basis, pat, currency="INR", unit="crore"):
    return Table(Q, basis, unit, currency, 1, (0, None, 1), False, True, {"pbt": [pat + 1, None, 1], "pat": [pat, None, 1]})


def filing(tables=(), meeting=(), announced=(), dateline=()):
    return {"tables": list(tables), "meeting": [D(x) for x in meeting], "announced": [D(x) for x in announced],
            "dateline": [D(x) for x in dateline], "ended": None}


def build(*filings, symbol="TATAMOTORS"):
    return E.build(lambda c, d: symbol, 1, Q, filings)


def test_later_numbers_are_never_used_on_the_first_date():
    """Tata Motors gave standalone results in January and group results in February."""
    r = build(("a", D("2011-01-29 19:00"), filing([table("standalone", 5)], ["2011-01-29"])),
              ("b", D("2011-02-26 19:00"), filing([table("consolidated", 50)], ["2011-02-26"])))
    assert (r["announced_on"], r["pat"], r["basis"]) == (D("2011-01-29"), 5, "standalone")


def test_two_dates_in_one_filing_is_doubtful():
    r = build(("a", D("2011-02-05"), filing([table("consolidated", 5)], ["2011-01-29", "2011-02-01"])))
    assert r["excluded"] == "text gives more than one date"


def test_sec_time_is_never_used_as_the_date():
    r = build(("a", D("2011-02-05"), filing([table("consolidated", 5)])))
    assert r["announced_on"] is None and r["excluded"] == "no announcement date in the text"


def test_banks_use_standalone_and_others_consolidated():
    both = [table("standalone", 5), table("consolidated", 50)]
    f = ("a", D("2011-01-29"), filing(both, ["2011-01-29"]))
    assert build(f, symbol="HDFCBANK")["pat"] == 5
    assert build(f, symbol="INFY")["pat"] == 50


def test_units_and_currency():
    assert E.pick_numbers("DRREDDY", [table("consolidated", 2700, unit="million")])[0]["pat"][0] == 270
    assert E.pick_numbers("INFY", [table("consolidated", 400, "USD", "million")])[0] == {}


def test_page_dates_never_beat_a_named_results_date():
    """A January loan document carried tables, the results came on 14 February."""
    r = build(("a", D("2017-01-12"), filing([table("unknown", 9)], dateline=["2011-01-12"])),
              ("b", D("2017-02-14"), filing([table("consolidated", 5)], ["2011-02-14"])))
    assert (r["announced_on"], r["pat"]) == (D("2011-02-14"), 5)


def test_unit_mistake_is_caught():
    e = pd.DataFrame({"cik": 1, "basis": "consolidated", "revenue_ops": [100, 110, 11500, 120, 125.0],
                      "total_income": None})
    assert E.odd_size(e).tolist() == [False, False, True, False, False]
