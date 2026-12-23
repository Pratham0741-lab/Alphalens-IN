"""Scanned PDFs -> text boxes (JSON). Reads only the page images: python ocr_pages.py practice|test

Each page is read twice, at two sizes, so the reader can keep only numbers that came out the same both times.
Runs in .venv-ocr. The true numbers are never opened here.
"""
import json
import os
import site
import sys
import time
from pathlib import Path

import numpy as np

# Paddle 3.4 on Windows does not search the folders where pip puts the CUDA libraries.
dll_dirs = {str(d.parent) for s in site.getsitepackages() for d in Path(s, "nvidia").rglob("*.dll")}
os.environ["PATH"] = os.pathsep.join([*sorted(dll_dirs), os.environ["PATH"]])

import paddle
import pypdfium2 as pdfium
from paddleocr import PaddleOCR

SIZES = (1.0, 1.35)            # 200 dpi scan as it is, and enlarged
IN = Path(__file__).resolve().parents[2] / "data/interim/scans"

group = sys.argv[1]
ocr = PaddleOCR(device="gpu", enable_mkldnn=False, text_detection_model_name="PP-OCRv5_mobile_det",
                text_recognition_model_name="en_PP-OCRv5_mobile_rec", use_doc_orientation_classify=False,
                use_doc_unwarping=False, use_textline_orientation=False,
                text_det_limit_type="max", text_det_limit_side_len=3200,
                text_recognition_batch_size=32)
(IN / "ocr").mkdir(exist_ok=True)
start, n = time.time(), 0
for pdf in sorted((IN / "pdf").glob(f"{group}_*.pdf")):
    done = IN / f"ocr/{pdf.stem}.json"
    if done.exists() and done.stat().st_mtime > max(pdf.stat().st_mtime, Path(__file__).stat().st_mtime):
        continue                                 # already read by this very script
    out = []
    for page in pdfium.PdfDocument(pdf):
        reads = []
        for size in SIZES:
            img = np.ascontiguousarray(np.asarray(page.render(scale=200 / 72 * size).to_pil().convert("RGB"))[:, :, ::-1])
            r = ocr.predict(img)[0]
            reads.append([[t, round(float(s), 4), (np.asarray(p, float) / size).round(1).tolist()]
                          for t, s, p in zip(r["rec_texts"], r["rec_scores"], r["rec_polys"])])
        out.append({"width": img.shape[1] / size, "height": img.shape[0] / size, "reads": reads})
        n += 1
    done.write_text(json.dumps(out), encoding="utf-8")
print(f"{n} pages, each read twice, in {time.time() - start:.0f} s; "
      f"peak GPU memory {paddle.device.cuda.max_memory_reserved() / 1e9:.2f} GB")
