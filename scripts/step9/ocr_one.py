"""One PDF -> text boxes, read exactly as in Step 4 (scripts/step4/ocr_pages.py): python ocr_one.py in.pdf out.json. Runs in .venv-ocr."""
import json
import os
import site
import sys
from pathlib import Path

import numpy as np

# Paddle 3.4 on Windows does not search the folders where pip puts the CUDA libraries.
dll_dirs = {str(d.parent) for s in site.getsitepackages() for d in Path(s, "nvidia").rglob("*.dll")}
os.environ["PATH"] = os.pathsep.join([*sorted(dll_dirs), os.environ["PATH"]])

import paddle  # noqa: F401, loads the CUDA libraries
import pypdfium2 as pdfium
from paddleocr import PaddleOCR

SIZES = (1.0, 1.35)            # 200 dpi scan as it is, and enlarged

ocr = PaddleOCR(device="gpu", enable_mkldnn=False, text_detection_model_name="PP-OCRv5_mobile_det",
                text_recognition_model_name="en_PP-OCRv5_mobile_rec", use_doc_orientation_classify=False,
                use_doc_unwarping=False, use_textline_orientation=False,
                text_det_limit_type="max", text_det_limit_side_len=3200,
                text_recognition_batch_size=32)
out = []
for page in pdfium.PdfDocument(sys.argv[1]):
    reads = []
    for size in SIZES:
        img = np.ascontiguousarray(np.asarray(page.render(scale=200 / 72 * size).to_pil().convert("RGB"))[:, :, ::-1])
        r = ocr.predict(img)[0]
        reads.append([[t, round(float(s), 4), (np.asarray(p, float) / size).round(1).tolist()]
                      for t, s, p in zip(r["rec_texts"], r["rec_scores"], r["rec_polys"])])
    out.append({"width": img.shape[1] / size, "height": img.shape[0] / size, "reads": reads})
Path(sys.argv[2]).write_text(json.dumps(out), encoding="utf-8")
