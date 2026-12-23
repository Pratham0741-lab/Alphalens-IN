"""Results tables from our SEC filings -> scanned-looking PDF pages with known numbers.

Test set: 10 per company, seed 4 (config/steps4to7.yaml). Practice set: 6 per company, from other results.
Every page is an image only, so nothing can be read except by looking at it.
"""
import html
import json
import re
import shutil
import subprocess
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from io import BytesIO

import numpy as np
import pandas as pd
import pypdfium2 as pdfium
from PIL import Image, ImageFilter

from alphalens.config import ROOT, load_settings
from alphalens.filings import rows
from alphalens.holdout import load_events
from alphalens.results import PBT, cells, tables

OUT = ROOT / "data/interim/scans"
BROWSER = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
STYLE = "<style>body{font:11px Times New Roman;margin:12px}table{border-collapse:collapse}td,th{padding:1px 4px}</style>"


def snippet(acc, quarter, pat_crore):
    """The smallest HTML table holding this quarter's results, and what our text reader sees in it."""
    p = next((q for q in (ROOT / f"data/raw/sec/full/{acc}.txt", ROOT / f"data/raw/sec/head/{acc}.txt") if q.exists()))
    raw = p.read_text(encoding="utf-8", errors="replace")
    best = None
    for m in re.finditer(r"(?is)<table\b(?:(?!<table\b).)*?</table>", raw):
        if not PBT.search(m[0]) and "before" not in m[0].lower():
            continue
        lead = rows(re.sub(r"(?is)^[^<]*>", "", raw[max(0, m.start() - 2500):m.start()]))[-5:]
        lead = [x for x in lead if len(x) < 300]
        page = "".join(f"<p>{html.escape(x)}</p>" for x in lead) + re.sub(r"(?is)<(script|style|img|link)\b[^>]*>", "", m[0])
        for t in tables(without_notes(rows(page)), quarter):
            pat = t.numbers.get("pat", [None])[0]
            scale = [k for k in (1, .01, .1) if pat is not None and abs(pat * k - pat_crore) <= 0.006 * max(1, abs(pat_crore))]
            if scale and (best is None or len(page) < len(best[0])):
                best = (page, t)
    return best


def draw(name, page):
    """Edge prints the table to PDF. No network, and one profile per worker, kept between pages."""
    src, pdf = OUT / f"html/{name}.html", OUT / f"clean/{name}.pdf"
    page = f"<meta charset=utf-8>{STYLE}{page}"
    if pdf.exists() and src.exists() and src.read_text(encoding="utf-8") == page:
        return pdf
    src.write_text(page, encoding="utf-8")
    pdf.unlink(missing_ok=True)
    for attempt in range(3):
        profile = (OUT / "profile" / f"{threading.get_ident()}_{attempt}").as_posix()
        subprocess.run([BROWSER, "--headless", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync",
                        "--disable-background-networking", "--no-pdf-header-footer", "--host-resolver-rules=MAP * ~NOTFOUND",
                        f"--user-data-dir={profile}", f"--print-to-pdf={pdf.as_posix()}", src.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        end = time.time() + 10              # the launcher returns before the file is written
        while time.time() < end:
            if pdf.exists() and pdf.read_bytes().rstrip().endswith(b"%%EOF"):
                return pdf
            time.sleep(0.1)
    raise RuntimeError(f"could not print {name}")


def scan(name, pdf, seed):
    """Tilt, blur, uneven light, noise, low-quality JPEG, back into an image-only PDF."""
    rng, pages = np.random.default_rng(seed), []
    doc = pdfium.PdfDocument(pdf)
    for i in range(min(len(doc), 3)):
        im = doc[i].render(scale=200 / 72).to_pil().convert("L")
        im = im.rotate(rng.uniform(-0.8, 0.8), fillcolor=255, resample=Image.BICUBIC)
        im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
        a = np.asarray(im, float)
        light = np.linspace(rng.uniform(-18, 0), rng.uniform(-18, 0), a.shape[1])
        a = 30 + a * rng.uniform(0.8, 0.88) + light + rng.normal(0, rng.uniform(6, 16), a.shape)
        buf = BytesIO()
        Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(buf, "JPEG", quality=int(rng.integers(45, 75)))
        pages.append(Image.open(buf).convert("L"))
    pages[0].save(OUT / f"pdf/{name}.pdf", save_all=True, append_images=pages[1:], resolution=200)
    return len(pages)


def without_notes(lines):
    """Drop the note number that some rows carry before their first amount ('Gross revenues | 17 | 111,358')."""
    sizes = Counter(len(v) for _, v in map(cells, lines) if len(v) >= 2)
    if not sizes:
        return lines
    n = sizes.most_common(1)[0][0]
    out = []
    for x in lines:
        label, v = cells(x)
        if len(v) == n + 1 and 0 < v[0] < 100 and v[0] == int(v[0]):
            x = re.sub(r"\|\s*\d{1,2}\s*\|", "|", x, count=1)
        out.append(x)
    return out


def differs(truth, r):
    """Where the page and the frozen dataset (built from several tables per result) disagree. For information."""
    scale = min((1, .01, .1), key=lambda k: abs(truth["pbt"][0] * k - r["pbt"]))
    return [[f + end, v, round(r[f + end] / scale, 2)] for f, pair in truth.items() for v, end in zip(pair, ("", "_ly"))
            if pd.notna(r[f + end]) and abs(abs(v) * scale - abs(r[f + end])) > 0.006 * max(1, scale * 100)]


def cut(job):
    """Step one for a result: find its table and the true numbers."""
    name, seed, r = job
    about = {"name": name, "event_id": r["event_id"], "company": r["ticker"], "quarter": str(r["quarter_end"].date())}
    for acc in r["filings"].split(","):
        if got := snippet(acc, r["quarter_end"], r["pat"]):
            page, t = got
            truth = {f: [t.numbers[f][0], t.numbers[f][2]] for f in ("total_income", "revenue_ops", "pbt", "tax", "pat") if f in t.numbers}
            if "total_income" in truth:
                truth.pop("revenue_ops", None)
            return {**about, "seed": seed, "filing": acc, "truth": truth, "differs_from_dataset": differs(truth, r), "page": page}
    return {**about, "failed": "table not found on its own"}


def main():
    for d in ("html", "clean", "pdf", "profile"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    e = load_events(load_settings())
    e = e[["event_id", "ticker", "quarter_end", "filings", *(f + end for f in ("total_income", "revenue_ops", "pbt", "tax", "pat")
                                                             for end in ("", "_ly"))]]
    order = {t: g.sample(frac=1, random_state=4).to_dict("records") for t, g in e.groupby("ticker")}
    practice = [(f"practice_{t}_{k}", 9000 + 20 * i + k, r) for i, (t, v) in enumerate(order.items())
                for k, r in enumerate(v[-12:])]
    test = [(f"test_{t}_{k:02d}", 100 * i + k, r) for i, (t, v) in enumerate(order.items()) for k, r in enumerate(v[:16])]
    assert not {r["event_id"] for _, _, r in practice} & {r["event_id"] for _, _, r in test}
    clock = time.time()
    with ProcessPoolExecutor(10) as ex:
        made = list(ex.map(cut, practice + test))
    print(f"tables cut out in {time.time() - clock:.0f} s")
    keep, skipped = [], [m for m in made if "failed" in m]
    for group, n in (("practice", 6), ("test", 10)):
        for t in order:                     # the first n in random order whose table can be cut out
            keep += [dict(m, set=group) for m in made if m["name"].startswith(f"{group}_{t}_") and "failed" not in m][:n]
    with ThreadPoolExecutor(3) as ex:       # more browsers at once than this get in each other's way
        pdfs = list(ex.map(lambda m: draw(m["name"], m.pop("page")), keep))
    print(f"printed after {time.time() - clock:.0f} s")
    with ProcessPoolExecutor(8) as ex:
        for m, n in zip(keep, ex.map(scan, [m["name"] for m in keep], pdfs, [m["seed"] for m in keep])):
            m["pages"] = n
    shutil.rmtree(OUT / "profile", ignore_errors=True)
    (OUT / "truth.json").write_text(json.dumps({"pages": keep, "skipped": skipped}, indent=1), encoding="utf-8")
    d = pd.DataFrame(keep)
    print(d.groupby(["set", "company"]).agg(tables=("name", "size"), pages=("pages", "sum")).unstack(0).to_string())
    print("could not be cut out:", [(m["name"], m["event_id"]) for m in skipped])
    for m in keep:
        if m["differs_from_dataset"]:
            print("page / dataset differ:", m["name"], m["differs_from_dataset"])
    print("numbers in the test set:", sum(len(v) for m in keep if m["set"] == "test" for v in m["truth"].values()))


if __name__ == "__main__":
    main()
