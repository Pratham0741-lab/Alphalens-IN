"""Reads the results table in one uploaded PDF with the frozen Step 4 reader. The file never leaves this computer."""
import io
import json
import subprocess
import tempfile
import threading
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium

from .config import ROOT
from .dashboard import PDF_NAMES
from .machine import memory
from .scans import FIELDS, read

MOST_PAGES, ROOM = 6, 3.0
OCR = ROOT / ".venv-ocr/Scripts/python.exe"
PDF_LOCK, READ_LOCK = threading.Lock(), threading.Lock()


class Refused(Exception):
    """A problem the user can fix. Its text is shown in the app."""


def pictures(pdf) -> list[bytes]:
    """Every page as a PNG. `pdf` is a path or the content of the file."""
    out = []
    with PDF_LOCK:                          # the PDF library handles one page at a time
        doc = pdfium.PdfDocument(pdf)
        try:
            for page in doc:
                png = io.BytesIO()
                page.render(scale=110 / 72).to_pil().convert("RGB").save(png, "PNG")
                out.append(png.getvalue())
        finally:
            doc.close()
    return out


def check_pdf(body: bytes, quarter) -> list[dict]:
    """Reads every page twice on the graphics card and applies the Step 4 checks to each number."""
    day = pd.Timestamp(quarter)
    if not day.is_quarter_end:
        raise Refused("Choose the quarter the results are for.")
    if not body.startswith(b"%PDF"):
        raise Refused("This file is not a PDF.")
    try:
        with PDF_LOCK:
            doc = pdfium.PdfDocument(body)
            pages = len(doc)
            doc.close()
    except pdfium.PdfiumError:
        raise Refused("This PDF cannot be opened. It may be damaged or need a password.") from None
    if pages > MOST_PAGES:
        raise Refused(f"This PDF has {pages} pages. Save only the pages with the results table, {MOST_PAGES} at most.")
    if not OCR.exists():
        raise Refused("The page reader (.venv-ocr) is not installed on this computer.")
    if not READ_LOCK.acquire(blocking=False):
        raise Refused("Another PDF is being read. Try again in a minute.")
    try:
        if min(memory()) < ROOM:
            raise Refused(f"Less than {ROOM:.0f} GB of memory is free. Close some programs and try again.")
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "in.pdf", Path(d) / "out.json"
            src.write_bytes(body)
            try:
                r = subprocess.run([str(OCR), "-I", str(ROOT / "scripts/step9/ocr_one.py"), str(src), str(out)], capture_output=True, text=True, timeout=300,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                raise Refused("Reading took longer than five minutes and was stopped.") from None
            if not out.exists():
                print(r.stderr[-2000:])
                raise Refused("The page reader failed. The reason is in the window where the app was started.")
            got = read(json.loads(out.read_text(encoding="utf-8")), day)
    finally:
        READ_LOCK.release()
    return [{"number": PDF_NAMES[f], "column": ("this quarter", "last year")[c], "read": g["value"], "used": g["use"], "why": ", ".join(g["why"])}
            for f in FIELDS for c in (0, 1) if (g := got.get((f, c)))]
