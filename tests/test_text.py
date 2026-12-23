"""Text for Step 5: only what was public before the trade, names hidden, quotes checked."""
import pandas as pd
import pytest

from alphalens.text import first_words, hide, lower_use, prose, public_filings, quoted, sentences

T = pd.Timestamp


def test_only_filings_public_before_the_us_open():
    ix = pd.DataFrame({"cik": 1, "accessionNumber": list("abcdef"), "et": [
        T("2020-01-15 23:59"), T("2020-01-16 00:00"), T("2020-01-17 18:00"), T("2020-01-20 09:29"), T("2020-01-20 09:30"), T("2020-01-21 08:00")]})
    ix = pd.concat([ix, ix.assign(cik=2, accessionNumber="x")]).sample(frac=1, random_state=0)
    assert public_filings(ix, 1, T("2020-01-17"), T("2020-01-20")) == ["b", "c", "d"]


def test_tables_cover_sheets_and_pictures_are_not_prose():
    good = "Demand for commercial vehicles was strong in the quarter and margins improved on lower costs."
    lines = [good, "Revenue | 100 | 90 | 80 and a good many further words to make this line long enough",
             "Indicate by check mark whether the registrant files or will file annual reports under cover Form 20-F.",
             good + " GRAPHIC 2 g1.jpg begin 644 g1.jpg M_]C_X 02D9)1@ ! @$ 8 !@ #_X1\\G17AI9@", "Short line"]
    assert prose(lines) == [good, good]


def test_first_words_stops_exactly():
    assert first_words(["a b c", "d e f"], 4) == ["a b c", "d"]


USED = lower_use({"A": ["the bank and motors said demand was strong in the second quarter"],
                  "B": ["the bank and motors said demand was strong in the second quarter for reserve"]})
ENG = {"the", "bank", "demand", "strong", "sluggish"}


@pytest.mark.parametrize("name", ["Infosys", "Tata Motors", "Jaguar Land Rover", "Dr. Reddy’s", "HDFC Bank", "Salil Parekh", "Mumbai",
                                  "Hindustan Zinc", "Finacle", "U.S.", "India", "S. D. Shibulal", "saxagliptin", "iMobile", "eHDFC"])
def test_names_are_hidden(name):
    out = hide(f"Demand said {name} was strong in the second quarter", USED, ENG)
    assert "[NAME]" in out
    for part in name.replace(".", " ").split():
        assert len(part) < 3 or part not in out


@pytest.mark.parametrize("date", ["March 31, 2019", "31 December 2015", "31st December, 2018", "Q3 FY14", "FY2014", "2017/18", "30.09.2023",
                                  "Q1-2016", "H1 FY2020", "July 2012"])
def test_dates_are_hidden(date):
    out = hide(f"demand was strong in {date} for the bank", USED, ENG)
    assert "[DATE]" in out and not any(c.isdigit() for c in out)


def test_meaning_survives():
    out = hide("Demand was sluggish and may fall 12% to Rs. 1,250 crore; EBITDA margin 9.7%", USED, ENG)
    assert out == "Demand was sluggish and may fall 12% to Rs. 1,250 crore; EBITDA margin 9.7%"


def test_quotes_must_be_word_for_word():
    text = "The Bank’s margin fell  to 9.7%, on higher costs. Demand rose."
    assert quoted("The Bank's margin fell to 9.7%", text)
    assert not quoted("The Bank's margin dropped to 9.7%", text)
    assert not quoted("Demand rose", text) and not quoted("", text)


def test_sentences():
    assert len(sentences(["Demand was very strong. Costs fell in the period. Yes."])) == 2
