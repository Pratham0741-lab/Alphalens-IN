"""Turns words found on a scanned page back into a results table, and decides which numbers to trust.

The words come from scripts/step4/ocr_pages.py, every page read twice. The table itself is
understood by the same rules as our filing text (results.tables). A number is used only if
  - both readings give the same number,
  - it is printed the way numbers are (commas in the right places, as many decimals as the rest), and
  - a sum on the page confirms it and none fails: income - expenses = profit before tax, profit - tax = net profit.
"""
import re
from collections import Counter
from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd

from . import results as R

FIELDS = ("total_income", "revenue_ops", "pbt", "tax", "pat")
NUM = re.compile(r"^(?!\d{1,2}\.\d{1,2}\.\d{4}$)[(\-\u2013\u2014]*\s*\d([\d,.]*\d)?\s*\)?$")
DASH = re.compile(r"(?i)^([-\u2013\u2014_=.]{1,3}|nil|na|n\.a\.?)$")
YEAR = re.compile(r"^20\d\d$")
GROUPED = re.compile(r"^(\d+|\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})*,\d{3})(\.\d+)?$")    # plain, 1,234,567 or 12,34,567
DATE_BIT = re.compile(rf"(?i)^\W*({R._M}|\d{{1,2}}(,|,? ?20\d\d)$|20\d\d$|\d{{1,2}}[./-]\d{{1,2}}[./-]20\d\d)")
SHORT_Q = re.compile(r"(?i)\bQ([1-4])\s*FY\s*'?(?:20)?(\d\d)\b")
MARK = re.compile(r"^(\(?[a-z]\)|\d{1,2}\s*[.)]?\s*(?=[A-Z])|[IVX]{1,5}[.\s)]+(?=[A-Z]))")
EXPENSES = re.compile(r"(?i)total (expenses|expenditure)|^\W*\w{0,3}\W*expenditure[^|]*excluding")
VOCAB = re.compile(
    r"(?i)(total|other|income|revenues?|sales|gross|net|profit|loss|before|after|from|ordinary|activit(?:ies|y)|operations|"
    r"operating|for|the|period|quarter|year|tax|taxes|taxation|expenses?|expenditure|provisions?|exceptional|extraordinary|items?|"
    r"and|of|in|on|share|associates?|minority|interest|current|deferred|excluding|contingencies|continuing|discontinued)")


@dataclass
class Word:
    text: str
    score: float
    left: float
    right: float
    y: float
    h: float
    mended: bool = False


def split_glued(text):
    """'Profitbeforetax' -> 'Profit before tax'. Only when every piece is a word these tables use."""
    def fix(m):
        parts = VOCAB.findall(m[0])
        return " ".join(parts) if len(parts) > 1 and "".join(parts) == m[0] else m[0]
    return re.sub(r"[A-Za-z]{6,}", fix, text)


def straighten(boxes, width, height):
    """Undo the tilt: the angle at which the numbers line up best in rows."""
    c = [((p[0][0] + p[1][0] + p[2][0] + p[3][0]) / 4 - width / 2,
          (p[0][1] + p[1][1] + p[2][1] + p[3][1]) / 4 - height / 2) for _, _, p in boxes]
    is_num = np.array([bool(NUM.match(t.strip())) for t, _, _ in boxes])
    xy = np.array(c)
    pick = xy[is_num] if is_num.sum() >= 8 else xy

    def lined_up(deg):
        y = pick[:, 1] - np.tan(np.radians(deg)) * pick[:, 0]
        d = np.abs(y[:, None] - y[None, :])
        return np.exp(-(d / 3) ** 2).sum()
    tan = np.tan(np.radians(max(np.arange(-1.5, 1.51, 0.05), key=lined_up)))
    out = []
    for (text, score, p), (x, y) in zip(boxes, c):
        x0, x1 = min(q[0] for q in p) - width / 2, max(q[0] for q in p) - width / 2
        h = max(q[1] for q in p) - min(q[1] for q in p)
        out.append(Word(text.strip(), score, x0 + tan * y, x1 + tan * y, y - tan * x, h))
    return out


def split_numbers(w):
    """'223,016 219,638' read as one word is two numbers."""
    parts = re.sub(r"\(\s+", "(", re.sub(r"(?<=\d)\s+\)", ")", w.text)).split()
    months = [m.start() for m in re.finditer(rf"(?i)\b{R._M}", w.text)]
    if len(months) == 2 and months[0] == 0 and len(w.text) < 36:            # 'June 30, September 30,'
        parts = [w.text[:months[1]].strip(), w.text[months[1]:]]
    elif len(parts) < 2 or not all(NUM.match(p) or DASH.match(p) for p in parts):
        return [w]
    n, out, at = len(w.text), [], 0
    for p in parts:
        k = w.text.find(p[:3], at)
        k = at if k < 0 else k
        at = k + len(p)
        step = (w.right - w.left) / n
        out.append(Word(p, w.score, w.left + k * step, w.left + min(at, n) * step, w.y, w.h))
    return out


def lines_of(words):
    """Words that stand on the same line, top to bottom."""
    out = []
    for w in sorted(words, key=lambda w: w.y):
        if out and abs(w.y - np.mean([v.y for v in out[-1]])) < 0.4 * np.median([w.h, *[v.h for v in out[-1]]]):
            out[-1].append(w)
        else:
            out.append([w])
    return [sorted(x, key=lambda w: w.left) for x in out]


def columns_of(words):
    """Right edges of the number columns, and where the first column begins."""
    letters = [w.left for w in words if len(re.findall("[A-Za-z]", w.text)) >= 5]
    text_left = np.percentile(letters, 25) if letters else 0
    nums = [w for w in words if NUM.match(w.text) and not YEAR.match(w.text)
            and w.left > text_left + 60 and len(re.sub(r"\D", "", w.text)) >= 2]
    groups = []
    for w in sorted(nums, key=lambda w: w.right):
        if groups and w.right - groups[-1][-1].right < 22:
            groups[-1].append(w)
        else:
            groups.append([w])
    most = max(map(len, groups), default=0)
    groups = [g for g in groups if len(g) >= max(3, 0.25 * most)]
    if not groups:
        return [], 0
    return [float(np.median([w.right for w in g])) for g in groups], float(np.percentile([w.left for w in groups[0]], 5))


def grid(pages):
    """Every line of the document: ('text', text) or ('label', text) or ('row', label, {column: word})."""
    pages = [[v for w in straighten(p["boxes"], p["width"], p["height"]) for v in split_numbers(w)
              if re.search(r"\w", v.text) or DASH.match(v.text)] for p in pages if p["boxes"]]
    for w in (w for p in pages for w in p):
        if NUM.match(w.text) and w.text.endswith(")"):              # the closing bracket hangs outside the column
            w.right -= (w.right - w.left) / len(w.text) * (len(w.text) - len(w.text.rstrip(") ")))
    cols, first = columns_of([w for p in pages for w in p])
    out = []
    if not cols:
        return out, 0
    gap = min(np.diff(cols)) if len(cols) > 1 else 100
    for page in pages:
        for line in lines_of(page):
            values, label, other = {}, [], []
            for w in line:
                k = int(np.argmin([abs(w.right - c) for c in cols]))
                fits = abs(w.right - cols[k]) < 0.45 * gap
                if fits and w.left > first - 40 and (NUM.match(w.text) or DASH.match(w.text)):
                    values[k] = w
                elif w.left < first - 15:
                    label.append(w)
                else:
                    other.append(w)
            text = " ".join(split_glued(w.text) for w in label)
            real = [w for w in values.values() if NUM.match(w.text) and not YEAR.match(w.text)]
            y = float(np.mean([w.y for w in line]))
            dates = values and all(YEAR.match(w.text) or DATE_BIT.match(w.text) for w in line if w.left > first - 40 and w.text)
            if not dates and (len(real) >= 2 or (real and len(values) >= max(2, len(cols) - 1))):
                out.append(("row", text, values, y, line))
            elif other or dates or (values and not label):
                out.append(("text", " | ".join(split_glued(w.text) for w in line), None, y, line))
            elif label:
                out.append(("label", text, None, y, line))
    if pick := rupee_columns(out, cols):
        keep, at, header = pick
        out = [("row", x[1], {i: x[2][k] for i, k in enumerate(keep) if k in x[2]}, *x[3:]) if x[0] == "row" else x for x in out]
        out.insert(at, ("text", header, None, out[at][3], []))
        return out, len(keep)
    if dated := column_dates(out, cols):
        at, header, keep = dated
        first_row = next(i for i, x in enumerate(out) if x[0] == "row")
        out[at:first_row] = [("text", "-", None, out[at][3], []), ("text", header, None, out[at][3], [])] + [x for x in out[at:first_row] if not R.dates_in(x[1]) and not R.SHORT_Q.search(x[1])
                                                                       and not any(DATE_BIT.match(w.text) for w in x[4])]
        out = [("row", x[1], {i: x[2][k] for i, k in enumerate(keep) if k in x[2]}, *x[3:]) if x[0] == "row" else x for x in out]
        return out, len(keep)
    return out, len(cols)


def column_dates(lines, cols):
    """A date for each column, even when 'September / 30, / 2023' is stacked over three lines or one
    'March 31,' stands over two years. Returns (first header line, header, columns to keep) or None."""
    first_row = next((i for i, x in enumerate(lines) if x[0] == "row"), 0)
    middle = [np.median([(x[2][k].left + x[2][k].right) / 2 for x in lines if x[0] == "row" and k in x[2]] or [c])
              for k, c in enumerate(cols)]
    stack, months, kinds, top = [""] * len(cols), [], [], None
    for i in range(max(0, first_row - 9), first_row):
        for w in lines[i][4]:
            at = (w.left + w.right) / 2
            found = [m.start() for m in re.finditer(rf"(?i){R._M}|\d{{1,2}}[./-]\d{{1,2}}[./-]20\d\d", w.text)]
            if len(found) > 1 and len(R.dates_in(w.text)) > 1:
                return None                  # a sentence with dates, or two columns read as one
            if len(w.text) < 45 and (kind := re.search(r"(?i)quarter|three|\bnine|half|\bsix|\byear", w.text)):
                kinds.append((at, bool(re.search("(?i)quarter|three", kind[0]))))
            if len(w.text) < 45 and found and (m := re.search(rf"(?i){R._M}\s*\d{{0,2}},?$", w.text)):
                months.append((at, m[0]))
            text = w.text[found[0]:] if found else w.text
            k = int(np.argmin([abs(at - m) for m in middle]))
            if DATE_BIT.match(text) and len(w.text) < 20 and abs(at - middle[k]) < 90:
                stack[k] += " " + text
                top = i if top is None else top

    def date(k):
        text = stack[k]
        full = [d for d in R.dates_in(text) if not isinstance(d, tuple)]
        year = re.search(r"20\d\d", text)
        if full or not year:
            return full[-1] if full else None      # the title may hold a date too; the nearest to the numbers counts
        month = re.search(rf"(?i){R._M}", text)
        if not month and months:               # one month over several years
            month = re.search(rf"(?i){R._M}", min(months, key=lambda m: abs(m[0] - middle[k]))[1])
        # the day was not seen; results are always for a month's end
        return pd.Timestamp(int(year[0]), R.MONTHS[month[1][:3].lower()], 1) + pd.offsets.MonthEnd(0) if month else None
    dated = [date(k) for k in range(len(cols))]
    start = next((k for k, d in enumerate(dated) if d is not None), len(cols))
    notes = [abs(value(x[2][k].text)) for k in range(start) for x in lines if x[0] == "row" and k in x[2] and NUM.match(x[2][k].text)]
    end = next((k for k in range(start, len(cols)) if dated[k] is None), len(cols))
    if top is None or end - start < 2 or any(v > 99 for v in notes):       # only a column of note numbers may be undated
        return None
    if kinds and not min(kinds, key=lambda x: abs(x[0] - middle[start]))[1]:
        return None                            # a year or half-year comes first
    return top, " | ".join(f"{d:%d.%m.%Y}" for d in dated[start:end]), list(range(start, end))


def rupee_columns(lines, cols):
    """Dr Reddy's prints dollars beside rupees. The rupee column is the one worth 40 to 95 times its neighbour."""
    first_row = next((i for i, x in enumerate(lines) if x[0] == "row"), 0)
    names = [m for x in lines[max(0, first_row - 6):first_row] if len(x[1]) < 160 for m in SHORT_Q.findall(x[1])]
    found = []
    for k in range(len(cols) - 1):
        pairs = [(value(x[2][k].text), value(x[2][k + 1].text)) for x in lines if x[0] == "row" and k in x[2] and k + 1 in x[2]
                 and NUM.match(x[2][k].text) and NUM.match(x[2][k + 1].text)]
        r = [b / a for a, b in pairs if abs(a) >= 20]
        if len(r) >= 4 and 40 < np.median(r) < 95 and np.mean(np.abs(np.array(r) / np.median(r) - 1) < 0.05) > 0.7:
            found.append(k + 1)
    if len(found) < 2 or len(names) < len(found):
        return None
    ends = {"1": (30, 6, -1), "2": (30, 9, -1), "3": (31, 12, -1), "4": (31, 3, 0)}
    header = [f"{ends[q][0]}.{ends[q][1]:02d}.{2000 + int(fy) + ends[q][2]}" for q, fy in names[:len(found)]]
    return found, first_row, "Quarter ended | " + " | ".join(header)


def join_labels(lines, ncols, mode, serials=True):
    """Labels often wrap over lines while the numbers stand beside the last, first or middle one."""
    at = [i for i, x in enumerate(lines) if x[0] == "row"]
    owner = {}
    for i, x in enumerate(lines):
        if x[0] != "label":
            continue
        up = next((j for j in range(i - 1, -1, -1) if lines[j][0] != "label"), None)
        down = next((j for j in range(i + 1, len(lines)) if lines[j][0] != "label"), None)
        up = up if up in set(at) else None
        down = down if down in set(at) else None
        if mode == "last":
            owner[i] = down
        elif mode == "first":
            owner[i] = up
        else:
            far = [(abs(lines[j][3] - x[3]), j) for j in (up, down) if j is not None]
            owner[i] = min(far)[1] if far else None
    out, words = [], []
    for i, x in enumerate(lines):
        if x[0] == "row":
            parts = [lines[j][1] for j in range(i) if owner.get(j) == i]
            own = len(parts)
            parts += [x[1]] + [lines[j][1] for j in range(i + 1, len(lines)) if owner.get(j) == i]
            if not serials:                      # the row's number stands beside the middle of a wrapped label
                parts = [re.sub(r"^\d{1,2}\s*[.)]?\s*(?=[A-Za-z])", "", p) for p in parts]
            start = max((k for k in range(own + 1) if MARK.match(parts[k])), default=0)     # a new item begins here
            parts = ["" if p.startswith("%") else p for p in parts]          # '% of revenues' is a line of its own
            end = next((k for k in range(own + 1, len(parts)) if MARK.match(parts[k])), len(parts))
            label = " ".join(p for p in parts[start:end] if p).replace("|", " ")
            vals = [x[2][k].text if k in x[2] and NUM.match(x[2][k].text) else "-" for k in range(ncols)]
            out.append(" | ".join([label or "?", *vals]))
            words.append(x[2])
        elif x[0] == "text" or owner.get(i) is None:
            out.append(x[1])
            words.append(None)
    return out, words


def usual_decimals(printed):
    return Counter(len(re.sub(r"[^\d.]", "", p).partition(".")[2]) for p in printed).most_common(1)[0][0]


def value(text):
    v = float(re.sub(r"[^\d.]", "", text).rstrip(".") or 0) if text.count(".") <= 1 else float("nan")
    return -v if text.strip()[0] in "(-\u2013\u2014" else v


def same(a, b, whole):
    return abs(a - b) < (0.5 if whole else 0.005)      # exact: allowing for rounding would hide a wrong last digit


def leads_to(start, body, i, j, whole, waiting=()):
    """Walk down the statement from line i to line j: does each subtotal equal the last one plus or minus the
    lines between them? (Other income, provisions, exceptional items, share of associates and so on.)"""
    at, waiting = start, [w for w in waiting if w]
    for k in range(i + 1, j + 1):
        v = body[k]
        if not v:
            continue
        steps = [[1] * len(waiting), [-1] * len(waiting)]          # a long list is added up whole
        if len(waiting) <= 4:
            steps = product((0, 1, -1), repeat=len(waiting))
        if any(same(at + sum(a * w for a, w in zip(s, waiting)), v, whole) for s in steps):
            if k == j:
                return True
            at, waiting = v, []
        else:
            waiting.append(v)
    return False


def sums(n, where, labels, body, whole):
    """(numbers in a sum that works, numbers in a sum that fails), for one column."""
    good, bad = set(), set()
    if all(n.get(k) for k in ("pbt", "tax", "pat")):
        ok = any(leads_to(n["pbt"] - s * n["tax"], body, where["tax"], where["pat"], whole) for s in (1, -1))
        (good if ok else bad).update(("pbt", "tax", "pat"))
    elif n.get("pbt") and n.get("pat") and where["pbt"] < where["pat"]:        # tax printed only in parts
        if leads_to(n["pbt"], body, where["pbt"], where["pat"], whole):
            good.update(("pbt", "pat"))
    income = "total_income" if n.get("total_income") else "revenue_ops"
    if all(n.get(k) for k in (income, "expenses", "pbt")) and where[income] < where["expenses"] < where["pbt"]:
        i, x, p = where[income], where["expenses"], where["pbt"]
        early = [body[k] for k in range(i + 1, x) if re.search(r"(?i)other[^|]*income", labels[k])][:2]
        ok = leads_to(n[income] - n["expenses"], body, x, p, whole, early)
        for k in range(i + 1, x):               # or through a total such as 'total income from operations'
            ok = ok or (re.search("(?i)total", labels[k]) and leads_to(n[income], body, i, k, whole)
                        and leads_to(body[k] - n["expenses"], body, x, p, whole))
        (good if ok else bad).update((income, "pbt"))
    elif n.get(income) and n.get("pbt") and where[income] < where["pbt"]:      # by way of gross profit, without total expenses
        if leads_to(n[income], body, where[income], where["pbt"], whole):
            good.update((income, "pbt"))
    if income == "total_income" and n.get("revenue_ops") and where["revenue_ops"] < where[income] and income in good:
        if leads_to(n["revenue_ops"], body, where["revenue_ops"], where[income], whole):
            good.add("revenue_ops")
    return good, bad


def mend(rows):
    """In a table of whole numbers a point before exactly three digits is a comma that was misread."""
    big = [w for r in rows if r for w in r.values() if NUM.match(w.text) and len(re.sub(r"\D", "", w.text)) >= 4]
    if len(big) < 6 or np.mean(["." not in w.text for w in big]) < 0.8:
        return []
    fix = [(w, re.sub(r"[.,](?=\d{3}(\D|$))", ",", w.text)) for w in big]
    return [(w, new) for w, new in fix if new != w.text]


def read_once(pages, quarter, lines=None, ncols=0):
    """One reading of a document -> numbers, with the marks of each check. None if no table was understood."""
    if lines is None:
        lines, ncols = grid(pages)
    best = None
    for mode, serials in product(("last", "first", "middle"), (True, False)):
        text, words = join_labels(lines, ncols, mode, serials)
        for t in R.tables(text, quarter):
            c = (t.columns[0], t.columns[2])
            if mended := mend(words[t.line + 1:]):       # '6.253' among whole numbers is 6,253
                for w, new in mended:
                    w.text, w.mended = new, True
                return read_once(pages, quarter, lines, ncols)
            printed = [x.text for w in words[t.line + 1:] if w for x in w.values() if NUM.match(x.text)]
            decimals = usual_decimals(printed)
            body = []
            for line, w in zip(text[t.line + 1:], words[t.line + 1:]):
                label, v = R.cells(line)
                if w is not None and len(v) > max(c):
                    body.append((label, [v[c[0]], v[c[1]]], [w.get(c[0]), w.get(c[1])]))
            n = {k: [v[0], v[2]] for k, v in t.numbers.items() if k in FIELDS}
            exp = next((v for label, v, _ in body if EXPENSES.search(label)), None)
            if exp:
                n["expenses"] = exp
            where = {f: next((k for k, b in enumerate(body) if [*map(abs, b[1])] == [*map(abs, v)]), None) for f, v in n.items()}
            n = {f: v for f, v in n.items() if where[f] is not None}
            got, score = {}, 0
            for col in (0, 1):
                good, bad = sums({f: v[col] for f, v in n.items()}, where, [b[0] for b in body], [b[1][col] for b in body], decimals == 0)
                score += len(good) - 0.5 * len(bad)
                for f in FIELDS:
                    if f not in n:
                        continue
                    v = n[f][col]
                    word = body[where[f]][2][col]
                    why = []
                    if not v or word is None:
                        why.append("not read")
                    else:
                        digits = word.text.strip("()-\u2013\u2014 ")
                        if not GROUPED.match(digits) or len(digits.partition(".")[2]) != decimals:
                            why.append("odd print")
                    if f in bad:
                        why.append("sum fails")
                    elif f not in good:
                        why.append("no sum confirms it")
                    got[f, col] = (v, why, f in good)
                    score += 1
            if best is None or score > best[0]:
                best = (score, got)
    return best[1] if best else None


def read(doc, quarter):
    """Both readings together -> {(name, 0 this quarter / 1 last year): {value, use, why, confirmed}}."""
    a, b = (read_once([{"boxes": p["reads"][k], "width": p["width"], "height": p["height"]} for p in doc], quarter) or {}
            for k in (0, 1))
    out = {}
    for key in {**a, **b}:
        x, y = a.get(key), b.get(key)
        if x and y and x[0] == y[0]:
            pick, why = (x if len(x[1]) <= len(y[1]) else y), []
        else:                                   # keep the more believable one, but never use it
            pick = min((r for r in (x, y) if r), key=lambda r: (len(r[1]), not r[2]))
            why = ["two readings differ" if x and y else "seen in one reading only"]
        why = why + pick[1]
        out[key] = {"value": pick[0], "use": not why, "why": why, "confirmed": pick[2]}
    return out
