"""Exact membership dates against 216 independent full member lists."""
from datetime import date

import pytest

from alphalens.index import LISTS, member_lists, members_on

SPANS = {"known_to": "2020-12-31", "members": {"A": [["2020-01-01", "2020-03-01"], ["2020-06-01", None]]}}


@pytest.mark.parametrize("day,want", [("2020-01-01", "yes"), ("2020-02-29", "yes"), ("2020-03-01", "no"),
                                      ("2020-06-01", "yes"), ("2021-01-01", "no data")])
def test_first_and_last_day(day, want):
    assert members_on("A", day, SPANS) == want


def test_unknown_company():
    assert members_on("B", "2020-01-05", SPANS) == "no data"


@pytest.mark.skipif(not LISTS.exists(), reason="member lists not downloaded")
def test_exact_dates_agree_with_every_dated_list():
    lists = member_lists()
    wrong = []
    for sym in ("INFY", "HDFCBANK", "ICICIBANK", "TATAMOTORS", "WIPRO", "DRREDDY", "STER"):
        wrong += [(sym, d.date()) for d, x in lists[sym].items() if (members_on(sym, d) == "yes") != x]
    vedl = lists["VEDL"] | (lists["SESAGOA"] & (lists.index >= "2013-09-27"))    # renamed in 2013
    wrong += [("VEDL", d.date()) for d, x in vedl.items() if (members_on("VEDL", d) == "yes") != x]
    # Two lists stamped 1 to 3 days after a change still show the old members.
    late = [("WIPRO", date(2013, 9, 30)), ("STER", date(2012, 9, 30))]
    assert sorted(wrong) == sorted(late)
