"""The scan reader: rebuilding a table from loose words, and refusing numbers it cannot trust."""
import copy
import math

import pandas as pd
import pytest

from alphalens.scans import GROUPED, NUM, read, split_glued

Q = pd.Timestamp("2023-09-30")
ROWS = [("Revenue from operations", "1,24,356", "1,18,902", "1,10,440"), ("Other income", "2,310", "1,987", "1,560"),
        ("Total income", "1,26,666", "1,20,889", "1,12,000"), ("Employee cost", "61,204", "58,110", "55,000"),
        ("Other expenses", "33,833", "32,503", "30,000"), ("Total expenses", "95,037", "90,613", "85,000"),
        ("Profit before tax", "31,629", "30,276", "27,000"), ("Tax expense", "8,012", "7,690", "7,000"),
        ("Profit for the period", "23,617", "22,586", "20,000")]
HEAD = [[(300, "Quarter ended")], [(560, "September 30,"), (760, "June 30,"), (960, "September 30,")],
        [(600, "2023"), (800, "2023"), (1000, "2022")]]


def box(text, right, y, tilt, width=1700, height=2200, left=None):
    w = 11 * len(text)
    x0, x1 = (left, left + w) if left is not None else (right - w, right)
    t = math.tan(math.radians(tilt))
    pts = [(x0, y - 14), (x1, y - 14), (x1, y + 14), (x0, y + 14)]
    return [text, 0.99, [[x - t * (yy - height / 2), yy + t * (x - width / 2)] for x, yy in pts]]


def page(rows=ROWS, head=HEAD, tilt=0.6):
    out, y = [], 200
    for line in head:
        out += [box(t, 0, y, tilt, left=x) for x, t in line]
        y += 30
    for label, *vals in rows:
        parts = label.split("/")                       # '/' marks where the label wraps to a new line
        for part in parts:
            out.append(box(part, 0, y, tilt, left=90))
            y += 34
        out += [box(v, 660 + 200 * k, y - 34, tilt) for k, v in enumerate(vals) if v]
    return out


def doc(first, second=None):
    return [{"width": 1700, "height": 2200, "reads": [first, copy.deepcopy(second or first)]}]


def change(boxes, old, new):
    return [[new if t == old else t, s, p] for t, s, p in boxes]


@pytest.mark.parametrize("tilt", [-0.8, 0, 0.8])
def test_reads_a_tilted_page_with_stacked_dates(tilt):
    got = read(doc(page(tilt=tilt)), Q)
    assert {k: v["value"] for k, v in got.items() if k[0] in ("total_income", "pbt", "pat")} == {
        ("total_income", 0): 126666, ("total_income", 1): 112000, ("pbt", 0): 31629, ("pbt", 1): 27000,
        ("pat", 0): 23617, ("pat", 1): 20000}
    assert all(v["use"] and v["confirmed"] for k, v in got.items() if k[0] != "revenue_ops")


def test_wrapped_labels_are_joined():
    rows = [r if r[0] != "Profit before tax" else ("7 Profit from ordinary/activities before/tax (5-6)", *r[1:]) for r in ROWS]
    assert read(doc(page(rows)), Q)["pbt", 0]["value"] == 31629


def test_a_misread_digit_breaks_the_sum_and_nothing_in_it_is_used():
    got = read(doc(change(page(), "31,629", "37,629")), Q)        # the same mistake in both readings
    assert got["pbt", 0]["why"] == ["sum fails"]
    assert not any(got[f, 0]["use"] for f in ("total_income", "pbt", "tax", "pat"))
    assert all(got[f, 1]["use"] for f in ("total_income", "pbt", "tax", "pat"))         # last year is untouched


def test_two_readings_that_differ_are_not_used():
    got = read(doc(page(), change(page(), "8,012", "8,072")), Q)
    assert not got["tax", 0]["use"] and "two readings differ" in got["tax", 0]["why"]
    assert got["tax", 0]["value"] == 8012                        # the one whose sum works


def test_a_missing_number_does_not_move_the_others_across():
    rows = [r if r[0] != "Tax expense" else (r[0], "", *r[2:]) for r in ROWS]
    got = read(doc(page(rows)), Q)
    assert got["tax", 1]["value"] == 7000
    assert not got["tax", 0]["use"]


def test_another_quarter_is_never_read_as_this_one():
    assert read(doc(page()), pd.Timestamp("2023-06-30")) == {}


def test_year_column_first_is_refused():
    head = [[(560, "Year ended"), (760, "Quarter ended"), (960, "Quarter ended")], *HEAD[1:]]
    assert read(doc(page(head=head)), Q) == {}


def test_point_misread_for_comma_is_mended():
    got = read(doc(change(page(), "23,617", "23.617")), Q)
    assert got["pat", 0]["value"] == 23617 and got["pat", 0]["use"]


@pytest.mark.parametrize("text,ok", [("1,23,456.78", True), ("123,456", True), ("123456", True), ("1,2345", False), ("12,34,5", False)])
def test_comma_places(text, ok):
    assert bool(GROUPED.match(text)) == ok


def test_dates_are_not_numbers_and_glued_words_split():
    assert not NUM.match("30.09.2023") and NUM.match("(1,234.5 )")
    assert split_glued("Profitbeforetax") == "Profit before tax" and split_glued("Bengaluru") == "Bengaluru"


def test_empty_page():
    assert read(doc([]), Q) == {}


def test_a_wrong_last_digit_is_caught_too():
    for old, new in (("31,629", "31,628"), ("23,617", "23,618"), ("1,26,666", "1,26,667")):
        f = {"31,629": "pbt", "23,617": "pat", "1,26,666": "total_income"}[old]
        assert not read(doc(change(page(), old, new)), Q)[f, 0]["use"]


def test_a_number_no_sum_confirms_is_held_back():
    rows = [r for r in ROWS if r[0] in ("Revenue from operations", "Profit before tax", "Tax expense", "Profit for the period")]
    got = read(doc(page(rows)), Q)
    assert got["revenue_ops", 0]["value"] == 124356 and got["revenue_ops", 0]["why"] == ["no sum confirms it"]
    assert got["pbt", 0]["use"]
