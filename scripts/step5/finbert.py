"""FinBERT score of every hidden text: average of P(positive) - P(negative) over its sentences. No returns are read."""
import json
import time

import torch
import yaml
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from alphalens.config import ROOT
from alphalens.text import sentences

OUT = ROOT / "data/interim/text"
cfg = yaml.safe_load((ROOT / "config/step5.yaml").read_text(encoding="utf-8"))
f = cfg["finbert"]
kw = {"revision": f["revision"], "local_files_only": True}
tok = AutoTokenizer.from_pretrained(f["model"], **kw)
model = AutoModelForSequenceClassification.from_pretrained(f["model"], dtype=torch.float16, **kw).to("cuda").eval()
pos, neg = (next(i for i, n in model.config.id2label.items() if n.lower() == x) for x in ("positive", "negative"))
start, out, n = time.time(), {}, 0
for t in json.loads((OUT / "texts.json").read_text(encoding="utf-8")):
    s = sentences(t["text"]) if t["words"] >= 150 else []
    if not s:
        continue
    got = []
    with torch.inference_mode():
        for i in range(0, len(s), 32):
            x = tok(s[i:i + 32], return_tensors="pt", padding=True, truncation=True, max_length=256).to("cuda")
            p = model(**x).logits.float().softmax(-1)
            got += (p[:, pos] - p[:, neg]).tolist()
    out[t["event_id"]] = {"finbert": sum(got) / len(got), "sentences": len(got), "each": [round(v, 3) for v in got]}
    n += len(got)
(OUT / "finbert.json").write_text(json.dumps(out), encoding="utf-8")
print(f"{len(out)} texts, {n} sentences in {time.time() - start:.0f} s; peak GPU memory {torch.cuda.max_memory_reserved() / 1e9:.2f} GB")
