"""AlphaLens-IN, the Streamlit app. Start it with: streamlit run app.py"""
import math
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from alphalens.config import ROOT
from alphalens.dashboard import load
from alphalens.pdfcheck import MOST_PAGES, OCR, Refused, check_pdf, pictures

BLUE, ORANGE, RED, GRAY = "#257de0", "#f47230", "#ec4647", "#8a8a8a"
INPUTS = [("Income growth", lambda v: f"Income {pct(math.exp(v) - 1, 1)} on a year before"),
          ("Net profit change", lambda v: f"{pct(v, 1)} of last year's income"),
          ("Pre-tax profit change", lambda v: f"{pct(v, 1)} of last year's income"),
          ("Size of the surprise", lambda v: f"{v:.1f} times the usual change"),
          ("Change from last quarter", lambda v: f"{pct(v, 1)} of last year's income"),
          ("Growth speeding up", lambda v: f"{pct(v, 1)} against the quarter before")]
REPORTS = {"Final test": "final/REPORT.md", "Locked final model": "step8/LOCK.md", "Data sources and terms": "step1a/SOURCES.md", "Dataset": "step1b/REPORT.md",
           "Backtester and costs": "step2/REPORT.md", "Simple model": "step3/REPORT.md", "Scanned pages": "step4/REPORT.md", "Text": "step5/REPORT.md",
           "Charts": "step6/REPORT.md", "Volatility": "step7/REPORT.md", "Hidden year prices": "step8/PRICES.md", "List of experiments": "steps4to7/EXPERIMENTS.md"}


def pct(v, digits=2):
    return "n/a" if v is None else f"{v * 100:+.{digits}f}%"


def span(r):
    return f"{pct(r[1])} to {pct(r[2])}"


def day(text):
    d = date.fromisoformat(text)
    return f"{d.day} {d:%b %Y}"


@st.cache_data(show_spinner="Loading the results")
def results():
    return load()


@st.cache_data(show_spinner=False)
def scan(name):
    path = ROOT / f"data/interim/scans/pdf/{name}.pdf"
    return pictures(path) if path.exists() else []


def show(rows, **config):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config=config or None)


def ranges(rows, title):
    """One line per row: the dot is the average, the line is the range."""
    d = pd.DataFrame([{"name": n, "average": v[0], "low": v[1], "high": v[2], "Average": pct(v[0]), "Range": span(v)} for n, v in rows])
    base = alt.Chart(d).encode(y=alt.Y("name:N", sort=None, title=None, axis=alt.Axis(labelLimit=320, ticks=False, domain=False)), tooltip=[alt.Tooltip("name", title="Test"), "Average", "Range"])
    line = base.mark_rule(color=BLUE, strokeWidth=2).encode(x=alt.X("low:Q", title=title, axis=alt.Axis(format="+.1%", tickCount=6)), x2="high:Q")
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=GRAY, strokeWidth=1.5).encode(x="x:Q")
    st.altair_chart((zero + line + base.mark_point(color=BLUE, filled=True, size=90, opacity=1).encode(x="average:Q")).properties(height=44 * len(d) + 50), width="stretch")


def overview():
    d = results()
    model, final = next(s for s in d["strategies"] if s["id"] == "ridge"), d["final"]
    st.title("AlphaLens-IN")
    st.markdown("#### Can we predict how a share moves after an Indian company's quarterly results, and is any profit left after costs?")
    st.markdown("**The answer: no profitable pattern was found** with these seven companies and this data.")
    run, hidden = model["runs"]["1"], final["runs"]["ridge@1"]
    decided = [e for e in d["experiments"] if e["won"] is not None]
    a, b, c = st.columns(3)
    with a.container(border=True, height="stretch"):
        st.metric("Main model vs EPI, per trade", pct(run["over"][0]))
        st.caption(f"95% range {span(run['over'])}. {run['trades']} trades from {model['results']} results, 2014 to 2025.")
    with b.container(border=True, height="stretch"):
        st.metric("Final test on the hidden year", pct(hidden["over"][0]))
        st.caption(f"Only {final['bought']} trades from {final['results']} results: {final['verdict']}.")
    with c.container(border=True, height="stretch"):
        st.metric("Experiments that won", f"{sum(e['won'] for e in decided)} of {len(decided)}")
        st.caption(f"{len(d['experiments']) - len(decided)} more were run only for comparison.")

    st.header("About this project")
    st.markdown("""
**What it is.** A research project that tests a known idea from finance: after a company reports its results, its share price may keep moving in the same direction for some weeks. This is called *post-earnings drift*.

**What it does.** It collects the quarterly results of seven large Indian companies from official US filings, turns them into six numbers, and lets a model decide which shares to buy. Every decision is then tested on past prices with all trading costs included.

**How one trade works.** Buy the company's US-listed share on the first US trading day after its results. Hold it for 20 trading days. Compare the return with holding the India fund EPI over the same days.

**What it is not.** It does not place real trades, and nothing here is advice to buy or sell.
""")

    st.header("How every strategy did after costs")
    st.markdown("The dot is the average and the line is the 95% range. Where the line crosses zero, the result could be luck.")
    names = {"Normal": "1", "Doubled": "2", "Tripled": "3"}
    level = names[st.segmented_control("Slippage (the price lost when trading)", list(names), default="Normal", required=True, key="slippage")]
    for results_used, title in ((291, "On all 291 results, 2014 to 2025"), (196, "On the 196 results that had usable text")):
        part = [s for s in d["strategies"] if s["results"] == results_used]
        st.subheader(title)
        ranges([(s["name"], s["runs"][level]["over"]) for s in part], "Average return per trade, minus EPI")
        with st.expander("Show all the numbers"):
            show([{"Strategy": s["name"], "Trades": r["trades"], "Return vs EPI": pct(r["over"][0]), "95% range": span(r["over"]), "Own return": pct(r["net_per_trade"]), "Sharpe": f"{r['sharpe']:.2f}",
                   "Worst fall": pct(r["worst_fall"], 0), "Win rate": f"{r['win_rate']:.0%}", "Yearly turnover": f"{r['yearly_turnover']:.2f}x"} for s in part for r in [s["runs"][level]]])

    st.header("The final test")
    st.markdown(f"One year of results, announced from 15 November 2025 to 14 November 2026, was locked away. The model and the pass mark were fixed first, and the year was opened once, on {day(final['opened'])}. "
                f"At least 5 trades in 3 quarters were needed. There were {final['bought']} trades, so the verdict is **{final['verdict']}**.")
    show([{"Strategy": n, "Trades": r["trades"], "Return vs EPI": pct(r["over"][0]), "95% range": span(r["over"]), "Own return": pct(r["net_per_trade"]),
           "Vs EPI, doubled slippage": pct(final["runs"][k + "@2"]["over"][0]), "Vs EPI, tripled slippage": pct(final["runs"][k + "@3"]["over"][0])}
          for n, k in (("Main model", "ridge"), ("Buy after every result", "buy_all")) for r in [final["runs"][k + "@1"]]])

    st.header("Year by year")
    st.markdown("Average return per trade against EPI. This only describes the past. No good year may be picked from it.")
    years = pd.DataFrame([{"Year": y, "Strategy": n, "average": v[k]["mean"], "Average": pct(v[k]["mean"]), "Trades": v[k]["count"]}
                          for y, v in d["by_year"].items() for n, k in (("Main model", "model"), ("Buy after every result", "all")) if v[k]])
    st.altair_chart(alt.Chart(years).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("Year:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset=alt.XOffset("Strategy:N", sort=None), y=alt.Y("average:Q", title=None, axis=alt.Axis(format="+.0%")),
        color=alt.Color("Strategy:N", sort=None, title=None, scale=alt.Scale(domain=["Main model", "Buy after every result"], range=[BLUE, ORANGE]), legend=alt.Legend(orient="top")),
        tooltip=["Year", "Strategy", "Average", "Trades"]).properties(height=320), width="stretch")
    with st.expander("Show all the numbers"):
        show(years.pivot(index="Year", columns="Strategy", values=["Average", "Trades"]).pipe(lambda t: t.set_axis([f"{b}: {a.lower()}" for a, b in t.columns], axis=1)).reset_index())

    st.header("Limits")
    st.markdown("""
- Only seven companies and only their US-listed shares. Free sources with clear permission did not allow more.
- This does not prove that no pattern exists for other companies, more data or another holding time.
- Slippage is an assumption: 0.10% of the price on each side, or one cent if that is more.
""")


def trades():
    d = results()["trades"]
    st.title("Trades")
    st.markdown("Every tested result, with the main model's decision and the reason for it. Shares that were not bought are shown as if they had been. Returns are after costs at normal slippage.")
    a, b, c, e = st.columns(4)
    hidden = a.selectbox("Period", ["2014 to 2025", "Hidden year"]) == "Hidden year"
    here = [t for t in d if t["hidden"] == hidden]
    company = b.selectbox("Company", ["All", *sorted({t["company"] for t in here})])
    year = c.selectbox("Year", ["All", *sorted({t["announced"][:4] for t in here}, reverse=True)])
    decision = e.selectbox("Decision", ["All", "Bought", "Not bought"])
    rows = [t for t in here if company in ("All", t["company"]) and year in ("All", t["announced"][:4]) and (decision == "All" or t["bought"] == (decision == "Bought"))]
    if not rows:
        st.info("No results match. Change a filter above.")
        return
    bought = [t["over"] for t in rows if t["bought"]]
    st.markdown(f"**{len(rows)} results, {len(bought)} bought.**" + (f" The bought ones returned {pct(sum(bought) / len(bought))} against EPI on average." if bought else ""))
    left, right = st.columns([1.2, 1], gap="small")
    with left:
        st.caption("Click the box at the start of a row to see the reason.")
        table = pd.DataFrame([{"Results on": date.fromisoformat(t["announced"]), "Company": t["company"], "Decision": "Bought" if t["bought"] else "Not bought", "Return": t["own"] * 100, "Vs EPI": t["over"] * 100} for t in rows])
        number = st.column_config.NumberColumn(format="%+.1f%%")
        picked = st.dataframe(table, hide_index=True, width="stretch", height=620, on_select="rerun", selection_mode="single-row", key=f"list-{hidden}-{company}-{year}-{decision}",
                              column_config={"Results on": st.column_config.DateColumn(format="D MMM YYYY"), "Return": number, "Vs EPI": number}).selection.rows
    with right.container(border=True):
        reason(rows[picked[0] if picked else 0])


def reason(t):
    gap = t["forecast"] - t["line"]
    top = max(range(6), key=lambda i: abs(t["pushes"][i]))
    st.markdown(f"#### {t['company']}, quarter to {day(t['quarter'])}")
    st.caption(f"Results on {day(t['announced'])}")
    st.markdown(f"**{'Bought' if t['bought'] else 'Not bought'}.** The forecast was {pct(t['forecast'], 3)} and the buying line was {pct(t['line'], 3)}, so it was {abs(gap) * 100:.3f}% {'above' if gap > 0 else 'below'} the line. "
                f"The largest push came from \"{INPUTS[top][0].lower()}\".")
    d = pd.DataFrame([{"Input": n, "push": p, "Push": pct(p, 3), "Value": "Not available, so the usual value was used" if v is None else say(v), "Direction": "Up" if p >= 0 else "Down"}
                      for (n, say), v, p in zip(INPUTS, t["inputs"], t["pushes"])])
    st.markdown("**What moved the forecast**")
    st.altair_chart(alt.Chart(d).mark_bar(cornerRadiusEnd=4, size=16).encode(
        y=alt.Y("Input:N", sort=None, title=None, axis=alt.Axis(labelLimit=200, ticks=False, domain=False)), x=alt.X("push:Q", title=None, axis=alt.Axis(format="+.2%", tickCount=4)),
        color=alt.Color("Direction:N", scale=alt.Scale(domain=["Up", "Down"], range=[BLUE, RED]), legend=None), tooltip=["Input", "Value", "Push"]).properties(height=220), width="stretch")
    with st.expander("Show the six inputs"):
        show(d[["Input", "Value", "Push"]])
    st.markdown("**What happened**" if t["bought"] else "**What would have happened**")
    st.caption(f"From the open on {day(t['entry'])} to the open on {day(t['exit'])}")
    for box, name, v in zip(st.columns(3), ("Share, after costs", "EPI", "Difference"), (t["own"], t["epi"], t["over"])):
        box.metric(name, pct(v, 1))


def experiments():
    d = results()
    st.title("Experiments")
    st.markdown("Ten experiments were written down before they were run, with their pass marks. All ten are shown, including the ones that failed.")
    plain = lambda e: (f"{e['value'][0]:+.3f}", f"{e['value'][1]:+.3f} to {e['value'][2]:+.3f}") if e.get("unit") else (pct(e["value"][0]), span(e["value"]))
    show([{"ID": e["id"], "Experiment": e["name"], "Outcome": "For comparison" if e["won"] is None else "Won" if e["won"] else "Did not win", "Compared with": e["against"], "Difference": plain(e)[0], "Range": plain(e)[1], "Range level": f"{e['level']}%"} for e in d["experiments"]])
    st.caption("V1 is measured as a forecast error, not as a return.")
    st.header("Did text or charts add anything?")
    st.markdown("The gain per trade over the comparison, with the 99% range. To win, the whole line had to be to the right of zero. C2 was only the bar for C1.")
    ranges([(f"{e['id']}: {e['name']}", e["value"]) for e in d["experiments"] if e["level"] == 99 and not e.get("unit")], "Difference per trade")
    v = d["volatility"]
    st.header("Forecasting the size of price swings")
    st.markdown(f"Average error over {v['days']:,} forecasts. Lower is better, so the simple method (HAR) stays.")
    show([{"Method": n, "Average error": f"{v['errors'][k]:.3f}"} for n, k in (("HAR: last 1, 5 and 22 days", "error_har"), ("PatchTST: last 252 days", "error_patchtst"), ("Expecting the last 22 days again", "error_same_again"))])
    st.header("The log")
    st.markdown(f"Written by the test scripts, one line per run. Most experiments were run at three slippage levels, so there are {len(d['log'])} lines. \"@2\" means doubled slippage.")
    with st.expander("Show the log"):
        show([{"Time (UTC)": r["at"][:16].replace("T", " "), "Step": r["step"], "Run": r["experiment"], "Trades": "" if r["trades"] is None else str(r["trades"]),
               "Result": pct(r["over"][0]) if r["over"] else f"error {r['error']['error_patchtst']:.3f}, HAR {r['error']['error_har']:.3f}" if r["error"] else "", "95% range": span(r["over"]) if r["over"] else ""} for r in d["log"]])


def numbers(rows, known):
    say = lambda v: "not found" if v is None else f"{v:,.10g}"
    show([{"Number": r["number"], "Column": r["column"], "Read": say(r["read"]), **({"Filing": say(r["true"]), "Correct": "Yes" if r["right"] else "No"} if known else {}),
           "Decision": "Used" if r["used"] else "Held back", "Reason": r["why"]} for r in rows])


def pdf_checker():
    d = results()["pdf"]
    st.title("PDF checker")
    st.markdown("Reads the key numbers from a scanned results table. Every page is read twice. A number is used only if both readings agree, it is printed in a normal way, and a sum on the page confirms it.")
    own, test = st.tabs(["Check your own PDF", "See the 70 test tables"])
    with own:
        if not OCR.exists():
            st.info("The page reader is not installed on this computer, so only the test tables can be shown.")
        else:
            st.markdown(f"Use a quarterly results table in English, {MOST_PAGES} pages at most. The file stays on this computer. The reader was built for seven companies, so compare the numbers with the page yourself.")
            ends = [str(p.end_time.date()) for p in pd.period_range("2005Q1", pd.Timestamp.now().to_period("Q") - 1, freq="Q")][::-1]
            file, quarter = st.file_uploader("PDF file", type="pdf"), st.selectbox("Results for the quarter to", ends, format_func=day)
            if st.button("Check this PDF", type="primary", disabled=file is None):
                try:
                    with st.spinner("Reading every page twice. This takes about half a minute, longer if another program is using the graphics card."):
                        rows, pages = check_pdf(file.getvalue(), quarter), pictures(file.getvalue())
                except Refused as e:
                    st.error(str(e))
                else:
                    if rows:
                        st.success(f"{len(rows)} numbers found, {sum(r['used'] for r in rows)} safe to use.")
                    else:
                        st.warning("No results table for this quarter was found. Check the quarter, or the pages in the file.")
                    a, b = st.columns([1, 1.6])
                    a.image(pages, width="stretch")
                    if rows:
                        with b:
                            numbers(rows, False)
    with test:
        st.markdown(f"{d['right']} of {d['numbers']} numbers were right ({d['right'] / d['numbers']:.1%}). The bar was 98%, so the test was **not passed**. {d['used']} numbers were used, and {d['wrong_among_used']} of those were wrong. "
                    "The pages are imitation scans made from clean tables.")
        pages = {p["name"]: p for p in sorted(d["pages"], key=lambda p: (p["company"], p["quarter"]))}
        label = lambda n: f"{pages[n]['company']}, quarter to {day(pages[n]['quarter'])}" + ("" if all(r["right"] for r in pages[n]["rows"]) else " (has mistakes)")
        name = st.selectbox("Table", list(pages), format_func=label)
        a, b = st.columns([1, 1.6])
        images = scan(name)
        if images:
            a.image(images, width="stretch")
        else:
            a.info("The scanned page is not on this computer.")
        with b:
            numbers(pages[name]["rows"], True)


def reports():
    st.title("Reports")
    name = st.selectbox("Report", list(REPORTS))
    with st.container(border=True):
        st.markdown((ROOT / "reports" / REPORTS[name]).read_text(encoding="utf-8").replace("$", "\\$"))


def main():
    st.set_page_config(page_title="AlphaLens-IN", page_icon=":material/monitoring:", layout="wide")
    st.navigation([st.Page(overview, title="Overview", icon=":material/home:", default=True), st.Page(trades, title="Trades", icon=":material/swap_vert:", url_path="trades"),
                   st.Page(experiments, title="Experiments", icon=":material/science:", url_path="experiments"), st.Page(pdf_checker, title="PDF checker", icon=":material/document_scanner:", url_path="pdf"),
                   st.Page(reports, title="Reports", icon=":material/description:", url_path="reports")]).run()


if __name__ == "__main__":
    main()
