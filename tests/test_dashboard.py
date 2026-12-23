"""Step 9: the app shows the same numbers as the reports, and refuses files it cannot read."""
import json
import re
import tomllib

import pytest

from streamlit.testing.v1 import AppTest

import app
from alphalens.config import ROOT
from alphalens.dashboard import load
from alphalens.pdfcheck import MOST_PAGES, Refused, check_pdf

R = ROOT / "reports"


@pytest.fixture(scope="module")
def data():
    return load()


def text(name):
    return (R / name / "REPORT.md").read_text(encoding="utf-8").replace("\u2212", "-").replace("%", "")


def pct(v):
    return f"{v * 100:+.2f}"


def shown(value, doc):
    """The average and its whole range, as the reports print them."""
    return pct(value[0]) in doc and f"{pct(value[1])} to {pct(value[2])}" in doc


@pytest.mark.parametrize("step", [3, 5, 6])
def test_strategies_match_the_reports(data, step):
    rows, doc = [s for s in data["strategies"] if s["step"] == step], text(f"step{step}")
    assert rows
    for s in rows:
        assert shown(s["runs"]["1"]["over"], doc), s["name"]
        assert re.search(rf"\b{s['runs']['1']['trades']}\b", doc), s["name"]


def test_final_test_matches_the_final_report(data):
    f, doc = data["final"], text("final")
    assert f["verdict"] == "too few trades to judge" and f["verdict"] in doc
    assert (f["results"], f["bought"]) == (16, 3)
    for k in ("ridge@1", "buy_all@1"):
        assert pct(f["runs"][k]["over"][0]) in doc


def test_trade_list_gives_the_same_averages(data):
    model = next(s for s in data["strategies"] if s["id"] == "ridge")["runs"]["1"]
    for hidden, want in ((False, model), (True, data["final"]["runs"]["ridge@1"])):
        got = [t["over"] for t in data["trades"] if t["hidden"] is hidden and t["bought"]]
        assert len(got) == want["trades"] and sum(got) / len(got) == pytest.approx(want["over"][0], abs=1e-9)


def test_every_reason_adds_up_and_agrees_with_the_decision(data):
    for t in data["trades"]:
        assert t["start"] + sum(t["pushes"]) == pytest.approx(t["forecast"], abs=1e-9)
        assert t["bought"] == (t["forecast"] > t["line"])


def test_experiments_pdf_and_log(data):
    e = {x["id"]: x for x in data["experiments"]}
    assert len(e) == 10 and not any(x["won"] for x in e.values())
    for k, step in (("T1", "step5"), ("T2", "step5"), ("T3", "step5"), ("C1", "step6"), ("C2", "step6")):
        assert shown(e[k]["value"], text(step)), k
    assert [f"{v:+.3f}" in text("step7") for v in e["V1"]["value"]] == [True] * 3
    assert f"{data['volatility']['errors']['error_har']:.3f}" in text("step7") and f"{data['volatility']['errors']['error_patchtst']:.3f}" in text("step7")
    p = data["pdf"]
    rows = [r for x in p["pages"] for r in x["rows"]]
    assert (len(p["pages"]), len(rows), sum(r["right"] for r in rows), sum(r["used"] for r in rows), sum(r["used"] and not r["right"] for r in rows)) == (70, p["numbers"], p["right"], p["used"], p["wrong_among_used"])
    assert f"{p['right']} of {p['numbers']}" in text("step4")
    assert len(data["log"]) == len((R / "experiments.jsonl").read_text(encoding="utf-8").splitlines())


def page(name):
    a = AppTest.from_string(f"import app\napp.{name}()", default_timeout=60).run()
    assert not a.exception, a.exception
    return a


@pytest.mark.parametrize("name", ["overview", "trades", "experiments", "pdf_checker", "reports"])
def test_every_page_opens(name):
    assert page(name).title


def test_app_starts():
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not a.exception and a.title[0].value == "AlphaLens-IN"


def test_overview_shows_the_headline_numbers_at_every_slippage(data):
    a = page("overview")
    model = next(s for s in data["strategies"] if s["id"] == "ridge")
    assert [m.value for m in a.metric] == [app.pct(model["runs"]["1"]["over"][0]), app.pct(data["final"]["runs"]["ridge@1"]["over"][0]), "0 of 6"] == ["-0.53%", "-1.34%", "0 of 6"]
    for level, k in (("Normal", "1"), ("Doubled", "2"), ("Tripled", "3")):
        a.session_state["slippage"] = level
        table = a.run().dataframe[0].value
        assert table.loc[0, "Return vs EPI"] == app.pct(model["runs"][k]["over"][0])


def test_trade_filters(data):
    a = page("trades")
    assert "291 results, 165 bought" in a.markdown[1].value and "-0.53%" in a.markdown[1].value
    a.selectbox[0].select("Hidden year").run()
    assert "16 results, 3 bought" in a.markdown[1].value and "-1.34%" in a.markdown[1].value
    a.selectbox[3].select("Bought").run()
    assert not a.exception and len(a.dataframe[0].value) == 3


def test_every_report_can_be_opened():
    a = page("reports")
    for name in app.REPORTS:
        a.selectbox[0].select(name).run()
        assert not a.exception and len(a.markdown[0].value) > 200, name


@pytest.mark.parametrize("body, quarter, words", [(b"hello", "2024-12-31", "not a PDF"), (b"%PDF-1.4 broken", "2024-12-31", "cannot be opened"), (b"%PDF", "2024-12-30", "Choose the quarter")])
def test_bad_files_get_a_clear_message(body, quarter, words):
    with pytest.raises(Refused, match=words):
        check_pdf(body, quarter)


def test_too_many_pages_are_refused(tmp_path):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument.new()
    for _ in range(MOST_PAGES + 1):
        doc.new_page(100, 100)
    doc.save(tmp_path / "long.pdf")
    with pytest.raises(Refused, match="7 pages"):
        check_pdf((tmp_path / "long.pdf").read_bytes(), "2024-12-31")


def test_app_is_open_only_on_this_computer():
    c = tomllib.loads((ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))
    assert c["server"]["address"] == "localhost" and c["browser"]["gatherUsageStats"] is False


def test_page_reader_settings_are_those_of_step_4():
    def settings(p):
        t = (ROOT / p).read_text(encoding="utf-8")
        return re.sub(r"\s+", "", re.search(r"PaddleOCR\((.*?)\)\n", t, re.S)[1]), re.search(r"SIZES = (\(.*?\))", t)[1], "scale=200 / 72 * size" in t
    assert settings("scripts/step9/ocr_one.py") == settings("scripts/step4/ocr_pages.py")
