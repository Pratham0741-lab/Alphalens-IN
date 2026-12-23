"""The table reader, on header layouts copied from real filings (values shortened)."""
import pandas as pd
import pytest

from alphalens import results as R

Q = pd.Timestamp("2014-06-30")
BODY = ["Total income from operations | 100 | 90 | 80 | 400",
        "9 | Profit before tax (7 - 8) | 30 | (20 | ) | 10 | 99",
        "10 | Tax expense | 10 | 5 | 4 | 40",
        "13 | Net Profit for the period (11 + 12) | 20 | (25 | ) | 6 | 59",
        "Basic | 1.5 | (2.0 | ) | 0.5 | 6"]


def read(header, body=BODY, q=Q, title="STATEMENT OF CONSOLIDATED RESULTS (Rs. in crores)"):
    return R.tables([title, *header, *body], q)


@pytest.mark.parametrize("header", [
    ["June 30, 2014 | March 31, 2014 | June 30, 2013 | March 31, 2014"],
    ["Quarter ended | Year ended", "30.06.2014 | 31.03.2014 | 30.06.2013 | 31.03.2014"],
    ["June 30, | March 31, | June 30, | March 31,", "2014 | 2014 | 2013 | 2014"],
    ["30 June 2014 | 31 March 2014 | 30 June 2013 | 31 March 2014"],
    ["June 30, | March 31, | June 30, | Year ended March 31,", "2014 | 2014 | 2013 | 2014"],
])
def test_three_quarter_columns(header):
    t, = read(header)
    assert t.numbers["pbt"] == [30, -20, 10]
    assert t.numbers["pat"] == [20, -25, 6]
    assert (t.basis, t.unit, t.currency, t.year_inferred) == ("consolidated", "crore", "INR", False)


def test_old_layout_without_previous_quarter():
    t, = read(["Quarter ended June 30, | Year ended March 31,", "2014 | 2013 | 2014"],
              ["Profit before tax | 30 | 10 | 99", "Net profit for the period | 20 | 6 | 59"])
    assert t.numbers["pat"] == [20, None, 6]


def test_wipro_prints_last_year_first():
    t, = read(["Three months ended June 30,", "2013 | 2014 | 2014"],
              ["Profit before tax | 10 | 30 | 0.5", "Income tax expense | (4 | ) | (10 | ) | (0.2 | )",
               "Profit for the period | 6 | 20 | 0.3"])
    assert t.numbers["pat"] == [20, None, 6]
    assert t.numbers["tax"] == [10, None, 4]        # printed as a deduction, stored as a cost


def test_dollar_rupee_columns_use_rupees():
    t, = read(["Q1 FY15 | Q1 FY14 | Growth %", "Particulars | ($) | (Rs.) | % | ($) | (Rs.) | %"],
              ["Profit before income tax | 5 | 300 | 15 | 2 | 100 | 9 | 200",
               "Profit for the period | 3 | 200 | 10 | 1 | 60 | 5 | 233"])
    assert t.numbers["pat"] == [200, None, 60] and t.unit == "million"


@pytest.mark.parametrize("header", [
    ["Nine months ended June 30, | Three months ended June 30,", "2014 | 2013 | 2014 | 2013"],
    ["Quarter ended | Year ended | Quarter ended", "June 30, 2014 | March 31, 2014 | June 30, 2013"],
    ["30.06.2014 | Quarter ended | Year ended 31.03.2014", "30.06.2013"],
    ["September 30, 2014 | June 30, 2014 | September 30, 2013"],
])
def test_wrong_or_scrambled_columns_are_refused(header):
    assert read(header) == []


def test_misprinted_year_is_flagged():
    t, = read(["June 30, | March 31, | June 30, | March 31,", "2014 | 2013 | 2014 | 2014"])
    assert t.year_inferred


def test_roman_numeral_is_not_a_label():
    assert R.cells("VII | Profit before tax | 5 | (6 | ) | \u2013") == ("Profit before tax", [5, -6, 0])


def test_board_date_not_audit_committee_date():
    row = ("The above results were reviewed by the Audit Committee at its meeting held on July 27, 2014 "
           "and approved by the Board of Directors at its meeting held on July 28, 2014.")
    assert R.meeting_dates([row], Q, pd.Timestamp("2014-08-05")) == [pd.Timestamp("2014-07-28")]


def test_future_and_unrelated_meetings_are_ignored():
    rows = ["A meeting of the Board will be held on July 28, 2014 to consider the financial results.",
            "The results were approved by the Board at its meeting held on September 9, 2014."]
    assert R.meeting_dates(rows, Q, pd.Timestamp("2014-08-05")) == []


def test_product_news_is_not_a_results_announcement():
    up = pd.Timestamp("2014-08-05")
    assert R.announced_dates(["Hyderabad, India, July 3, 2014: Dr. Reddy's today announced the launch of a drug "
                              "with quarterly brand sales of $50 million."], Q, up) == []
    assert R.announced_dates(["Hyderabad, India, July 31, 2014: Dr. Reddy's today announced its consolidated "
                              "financial results for the quarter ended June 30, 2014."], Q, up) == [pd.Timestamp("2014-07-31")]


def test_meeting_end_time():
    assert R.end_time(["The meeting commenced at 11:00 a.m. and concluded at 4:45 p.m."]) == "16:45"
    assert R.end_time(["The Board meeting held today commenced at 1.30 p.m and concluded at 4.15 p.m."]) == "16:15"


def test_dates_in_a_footnote_are_not_a_header():
    note = ("10) | Public Shareholding of Ordinary Shares as on June 30, 2014 excludes 11.89% (13.10% as on "
            "June 30, 2013) of Citibank N.A. as Custodian for Depository Receipt holders, and the note goes on for "
            "a long while after that, as these notes always do in the filings.")
    assert read([note]) == []


def test_annual_only_table_is_refused():
    assert read(["Year ended", "June 30, 2014 | June 30, 2013"]) == []


@pytest.mark.parametrize("label", ["3. TOTAL INCOME (1)+(2)", "A) TOTAL INCOME (1) + (2)", "3 TOTAL INCOME (1)+(2)"])
def test_bank_total_income_labels(label):
    t, = read(["30.06.2014 | 31.03.2014 | 30.06.2013"],
              [f"{label} | 500 | 400 | 300", "Profit before tax | 30 | 20 | 10", "Net profit for the period | 20 | 15 | 6"])
    assert t.numbers["total_income"] == [500, 400, 300]
