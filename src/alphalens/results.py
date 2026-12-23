"""Reads quarterly results tables and announcement dates out of filing text.

Indian results tables list the same first columns every time: this quarter, the
quarter before, the same quarter last year. A table is only used when the dates in its
own header say exactly that, so columns are never guessed.
"""
import re
from dataclasses import dataclass, field

import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_M = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
DATE = re.compile(
    rf"(?i)\b{_M}\s*(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(?:(20\d\d)\b|(?=\D|$))"   # March 31, 2014
    rf"|\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:day of\s*)?[- ,]?\s*{_M}[\s,'’-]*(20\d\d)\b"  # 31 March 2014
    r"|\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b")                                 # 31.03.2014
YEAR = re.compile(r"\b(20\d\d)\b")
VALUE = re.compile(r"^\(?\s*-?\s*(\d[\d,]*\.?\d*|\.\d+)\s*\)?$")
NIL = {"-", "\u2013", "\u2014", "..", "...", "nil", "- -", "--"}


def _ts(y, m, d):
    try:
        return pd.Timestamp(int(y), int(m), int(d))
    except ValueError:
        return None


def dates_in(text: str) -> list:
    """Full dates in reading order. A 'June 30,' without its year comes back as (month, day)."""
    out = []
    for m in DATE.finditer(text):
        g = m.groups()
        if g[0]:
            mo = MONTHS[g[0][:3].lower()]
            out.append(_ts(g[2], mo, g[1]) if g[2] else (mo, int(g[1])))
        elif g[3]:
            out.append(_ts(g[5], MONTHS[g[4][:3].lower()], g[3]))
        else:
            out.append(_ts(g[8], g[7], g[6]))
    return [d for d in out if d is not None]


ROMAN = re.compile(r"(?i)^[\W]*[ivx]+[\W]*$")          # 'VII' numbers a row, it does not name it


def cells(line: str) -> tuple[str, list]:
    """Row label, then its numbers. Brackets split across cells are rejoined; nil is 0."""
    line = re.sub(r"\(\s*\|\s*", "(", line)
    line = re.sub(r"(\d)\s*\|\s*\)", r"\1)", line)
    parts = [p.strip() for p in line.split("|")]
    i = next((k for k, p in enumerate(parts) if len(re.findall(r"[A-Za-z]", p)) >= 3
              and not ROMAN.match(p)), None)
    if i is None:
        return "", []
    vals = []
    for p in parts[i + 1:]:
        q = re.sub(r"(?i)^(rs\.?|inr|us\$|u\.s\.\$|\$|₹|`)\s*", "", p).replace(" ", "")
        if q.lower() in NIL:
            vals.append(0.0)
        elif VALUE.match(q):
            v = float(re.sub(r"[^\d.]", "", q))
            vals.append(-v if q.startswith(("(", "-")) else v)
    return parts[i], vals


def quarter_before(q, n=1):
    return (q - pd.offsets.QuarterEnd(n)).normalize()


PBT = re.compile(r"(?i)before\s*(?:provision for\s*)?(?:income\s*)?tax(?!.*(margin|%|percent))|before exceptional items? and tax")
HEAD = re.compile(r"(?i)(quarters?|three[ -]*months?|3 months|six months|nine months|half[- ]year|year)\s*(period\s*)?end")
QUARTER = re.compile(r"(?i)quarter|three|\b3\b")
CONSOL = re.compile(r"(?i)(?<!un)(?<!non-)\bconsolidated")
SOLO = re.compile(r"(?i)standalone|stand-alone|unconsolidated|non-consolidated")


@dataclass
class Table:
    quarter: pd.Timestamp
    basis: str                 # consolidated / standalone / unknown
    unit: str                  # crore / lakh / million / unknown
    currency: str              # INR / USD / GBP / unknown
    line: int
    columns: tuple             # value positions of this quarter, the one before, last year
    year_inferred: bool        # header year was missing or misprinted
    exact: bool                # as many date columns in the header as numbers in the row
    numbers: dict = field(default_factory=dict)   # name -> [this, previous or None, last year]


def _match(block: str, q) -> tuple | None:
    """Which value columns hold this quarter, the one before and last year, from a header."""
    prev, ly = quarter_before(q), quarter_before(q, 4)
    got = dates_in(block)
    if not got:
        return None
    period = HEAD.search(block)
    lead = DATE.search(block)
    if period and period.start() < lead.start() and not QUARTER.search(period.group(1)):
        return None                       # a year or nine-month column comes first
    kinds = [bool(QUARTER.search(m.group(1))) for m in HEAD.finditer(block)]
    if kinds[:3] == [True, False, True]:
        return None                       # quarter, then a year or half-year, then last year's quarter
    spots = [m.start() for m in DATE.finditer(block)]
    second_is_year = len(spots) > 1 and re.search(r"(?i)year", block[spots[0]:spots[1]])
    if isinstance(got[0], pd.Timestamp):
        if second_is_year:
            return None
        full = [g for g in got if isinstance(g, pd.Timestamp)]
        for want, cols in (([q, prev, ly], (0, 1, 2)), ([q, ly], (0, None, 1)), ([ly, q], (1, None, 0))):
            if full[:len(want)] == want:
                return cols, False, len(full)
        return None
    md = [(g.month, g.day) if isinstance(g, pd.Timestamp) else g for g in got]
    years = [int(y) for y in YEAR.findall(DATE.sub(lambda m: " " if YEAR.search(m.group()) else m.group(), block))]
    if md[0] != (q.month, q.day) or len(years) < 2:
        return None
    if md[1:3] == [(prev.month, prev.day), (q.month, q.day)] and not second_is_year:
        return (0, 1, 2), years[:3] != [q.year, prev.year, ly.year], len(years)
    if years[:2] == [q.year, ly.year]:
        return (0, None, 1), False, len(years)
    if years[:2] == [ly.year, q.year]:
        return (1, None, 0), False, len(years)
    return None


def _rupee_dollar(rows, i, q) -> tuple | None:
    """Dr Reddy's press tables: 'Q1 FY11 | Q1 FY10' over '($) | (Rs.) | %' columns."""
    fy = q.year + (q.month > 3)
    qn = {6: 1, 9: 2, 12: 3, 3: 4}[q.month]
    for j in range(i - 1, max(-1, i - 25), -1):
        m = re.findall(r"(?i)\bQ([1-4])\s*FY\s*'?(?:20)?(\d\d)\b", rows[j])
        if len(rows[j]) < 160 and m[:2] == [(str(qn), str(fy)[2:]), (str(qn), str(fy - 1)[2:])]:
            sub = next((r for r in rows[j:j + 3] if len(re.findall(r"(?i)\brs\b|₹|\(\s*`?\s*\)", r)) >= 2), "")
            kinds = re.findall(r"(?i)\$|\brs\b|₹|%|\(\s*`?\s*\)", sub)    # "( )" is a lost rupee sign
            rupee = [k for k, t in enumerate(kinds) if re.search(r"(?i)rs|₹|\(", t)]
            return ((rupee[0], None, rupee[1]), j) if len(rupee) >= 2 else None
        if len(m) >= 1 and len(rows[j]) < 160:
            return None
    return None


def _header(rows, i, q):
    for j in range(i - 1, max(-1, i - 60), -1):
        if len(rows[j]) > 400 or max(map(len, rows[j].split(" | "))) > 150 or not dates_in(rows[j]):
            continue
        above = rows[j - 1] if j and len(rows[j - 1]) < 200 and not dates_in(rows[j - 1]) else ""
        kinds = [bool(QUARTER.search(m.group(1))) for m in HEAD.finditer(above)]
        if kinds and (not kinds[0] or kinds[:3] == [True, False, True]):
            continue                      # column groups on the line above are in another order
        for span in (1, 2, 3):
            block = " | ".join(r for r in rows[j:min(j + span, i)] if len(r) <= 400)
            m = _match(block, q)
            if m:
                return m[0], j, m[1], m[2]
    m = _rupee_dollar(rows, i, q)
    return (m[0], m[1], False, -1) if m else None


FIELDS = {
    # name: (label must match, label must not match)
    "total_income": (r"^\W*(\w{1,3}[\s.)]+)?([a-z]\)\s*)?total (income|revenue)\b(?! from op)", r"comprehensive|segment|operating"),
    "revenue_ops": (r"(total )?(revenues?|income|sales)[^|]{0,30} from operations|^\W*(gross |total )?revenues?\W*$|net sales|^income from (software )?services",
                    r"segment|other (operating )?income|profit|discontinu"),
    "exceptional": (r"exceptional (items?|\()", r"before|after|profit"),
    "tax": (r"^\W*[ivx\d]*\W*(total )?(tax expenses?|provision for tax|income tax|taxes)", r"current|deferred|before|net of"),
    "eps_basic": (r"^\W*(\(?[a-z]\)\s*)?basic", r"weighted|shares|%"),
}
PAT = re.compile(r"(?i)(net )?(profit|income|proft)[^|]{0,70}(for the (period|quarter|year)|after tax|from the period|from ordinary activities)|^\W*[ivx\d]*\W*net profit\W*$")
NOT_PAT = re.compile(r"(?i)before(?! share in)|comprehensive|segment|discontinued|attributable|margin|minority|share of|from continuing")
OWN = re.compile(r"(?i)^[^|]{0,40}(owners|shareholders|equity ?holders)\b|after (taxes, )?minority interest")
STOP = re.compile(r"(?i)other comprehensive|paid[- ]?up|earnings per|^\W*eps")


SHORT_Q = re.compile(r"(?i)\bQ[1-4][- ]?(?:FY)?[- ]?'?\d{2,4}\b")


def _unit(text):
    for pat, u in ((r"crore", "crore"), (r"lakh|\blacs?\b", "lakh"), (r"million", "million"), (r"billion", "billion")):
        if re.search(pat, text, re.I):
            return u
    return "unknown"


def _currency(text):
    text = re.sub(r"(?i)convenience translation[^|]*", " ", text)
    if re.search(r"(?i)crore|lakh|\blacs?\b|rupees|\brs\b|₹|`", text):
        return "INR"
    if re.search(r"(?i)£|gbp", text):
        return "GBP"
    return "USD" if re.search(r"(?i)dollar|us ?\$|\$", text) else "unknown"


def tables(rows: list[str], quarter: pd.Timestamp) -> list[Table]:
    """Every results table in the filing for this quarter."""
    out, used = [], set()
    for i, line in enumerate(rows):
        if not PBT.search(line[:200]):
            continue
        label, vals = cells(line)
        if len(vals) < 2 or not PBT.search(label):
            continue
        found = _header(rows, i, quarter)
        if found is None or found[1] in used:
            continue
        cols, h, inferred, width = found
        if width != -1 and any(len(SHORT_Q.findall(rows[k])) >= 2 for k in range(h + 1, i)):
            continue                      # a nearer header names other columns (Q4-2010 | Q4-2011)
        used.add(h)
        above = [r[:300] for r in rows[max(0, h - 8):h + 3]]
        title = " ".join(above)
        near = [(m.start(), "standalone") for m in SOLO.finditer(title)]
        near += [(m.start(), "consolidated") for m in CONSOL.finditer(title)]
        money = " ".join(r for r in above[-6:] if re.search(r"(?i)crore|lakh|lacs|million|£|\$|₹|rs\b", r))
        unit, currency = _unit(money), _currency(money)
        if width == -1:
            unit, currency = "million", "INR"       # the rupee columns were picked by their sign
        t = Table(quarter, max(near)[1] if near else "unknown", unit, currency, h, cols, inferred,
                  width in (-1, len(vals)))
        _fill(t, rows, h, len(vals))
        if "pbt" in t.numbers:
            out.append(t)
    return out


def _fill(t, rows, h, width):
    n, closed = t.numbers, False
    need = max(c for c in t.columns if c is not None) + 1
    for k in range(h + 1, min(h + 90, len(rows))):
        if k > h + 8 and "pbt" in n and HEAD.search(rows[k][:200]) and len(rows[k]) < 300 and " | " in rows[k]:
            break
        label, v = cells(rows[k])
        if len(v) < need or not label:
            continue
        v = [None if c is None else v[c] for c in t.columns]
        for name, (yes, no) in FIELDS.items():
            if name not in n and re.search(yes, label, re.I) and not re.search(no, label, re.I):
                n[name] = v
        if PBT.search(label) and not closed:
            early = re.search(r"(?i)exceptional", label) and not re.search(r"(?i)after exceptional", label)
            n["pbt_before_exceptional" if early else "pbt"] = v
            n.pop("pat", None)             # profit after tax always follows this line
        elif PAT.search(label) and not NOT_PAT.search(label) and not closed and (
                "pbt" in n or "pbt_before_exceptional" in n):
            n["pat"] = v
        elif OWN.search(label) and "pat" in n and "pat_owners" not in n and not closed:
            n["pat_owners"] = v
        if "pat" in n and STOP.search(label):
            closed = True
    if "pbt" not in n and "pbt_before_exceptional" in n:
        n["pbt"] = n["pbt_before_exceptional"]
    if all(k in n and n[k][0] is not None for k in ("pbt", "tax", "pat")):
        pbt, tax, pat = (n[k][0] for k in ("pbt", "tax", "pat"))
        if abs(pbt + tax - pat) < abs(pbt - tax - pat):    # printed as a deduction
            n["tax"] = [None if x is None else -x for x in n["tax"]]


MEETING = re.compile(
    r"(?i)(?:board|directors|meetings?)[^|]{0,200}?\b(?:held|meeting|concluded|record)\b[^|]{0,40}?\bon\b\s*")
CLOCK = re.compile(
    r"(?i)(?:commenc|start)\w*[^|]{0,60}?(\d{1,2}[.:]\d{2}\s*(?:a|p|noon)[^|]{0,60}?|\d{1,2}\s*(?:a|p)\.?m[^|]{0,60}?)"
    r"(?:conclud|end)\w*[^|]{0,30}?(\d{1,2}(?:[.:]\d{2})?)\s*(a|p|noon|hrs)")
DATELINE = re.compile(r"(?i)\b(bengaluru|bangalore|mumbai|hyderabad|london|goa|new delhi|vadodara|kolkata)\b")


def meeting_dates(rows, quarter, upper) -> list:
    """Dates given for the board meeting that approved these results.

    The audit committee often meets a day earlier and is named first in the same
    sentence, so only the last date of such a sentence is the board's.
    """
    found = []
    for r in rows:
        if not re.search(r"(?i)result|approved|board", r):
            continue
        here = []
        for m in MEETING.finditer(r):
            d = dates_in(r[m.end():m.end() + 40])
            if d and isinstance(d[0], pd.Timestamp) and quarter < d[0] <= upper:
                around = r[max(0, m.start() - 350):m.end() + 60]
                if re.search(r"(?i)result|statement|taken on record|outcome of", around) and not re.search(
                        r"(?i)will be held|to be held|scheduled|annual general", around):
                    here.append(d[0])
        if len(set(here)) > 1 and re.search(r"(?i)audit", r):
            here = [max(here)]
        found += here
    return found


ANNOUNCED = re.compile(
    r"(?i)(announce[sd]?|report(ed|s)|declare[sd]?|approved)\s[^|]{0,90}?\b(results\b|(net )?revenues? (\(net|of)|audited accounts)")
PERIOD = re.compile(r"(?i)quarter|year ended|full year|months ended|annual accounts|\bQ[1-4]\b")
WE_SAID = re.compile(r"(?i)\bon\s+(?=[a-z\d])[^|]{5,25}?,?\s*we announced our results")
DATED = re.compile(r"(?i)press release dated\s*")


def announced_dates(rows, quarter, upper) -> list:
    """Dates a press release gives for the results themselves."""
    found = []
    for r in rows:
        d = None
        m = WE_SAID.search(r)
        if m:
            d = dates_in(m.group())
        elif DATELINE.search(r[:120]) and ANNOUNCED.search(r[:700]) and PERIOD.search(r[:900]):
            d = dates_in(r[:220])
        elif DATED.search(r) and re.search(r"(?i)audited", r):
            d = dates_in(r[DATED.search(r).end():][:40])
        if d and isinstance(d[0], pd.Timestamp) and quarter < d[0] <= upper:
            found.append(d[0])
    return found


def datelines(rows, quarter, upper) -> list:
    """Dates at the top of press releases and letters, e.g. 'Mumbai, July 31, 2020'."""
    found = []
    for r in rows:
        m = DATELINE.search(r[:120])
        d = dates_in(r[:200]) if m or len(r) < 45 else []
        if d and isinstance(d[0], pd.Timestamp) and quarter < d[0] <= upper:
            found.append(d[0])
    return found


def end_time(rows) -> str | None:
    """When the board meeting ended, as written, if the filing says so."""
    for r in rows:
        m = CLOCK.search(r)
        if m:
            h, _, mi = m.group(2).replace(".", ":").partition(":")
            h, mi, half = int(h), int(mi or 0), m.group(3).lower()
            if half == "p" and h < 12:
                h += 12
            if h < 24 and mi < 60:
                return f"{h:02d}:{mi:02d}"
    return None
