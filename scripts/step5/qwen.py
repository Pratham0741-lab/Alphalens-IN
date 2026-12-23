"""Qwen's five answers per hidden text, or its guess at the company: python qwen.py answers|names. No returns are read.
Finished texts are kept, so a stopped run carries on where it was. A second argument is the most seconds to run for.
Before every text it checks free memory, and stops cleanly, unloading Qwen, when the laptop runs low."""
import json
import random
import sys
import time
import urllib.request

import yaml

from alphalens.config import ROOT
from alphalens.machine import memory

OUT = ROOT / "data/interim/text"
Q = yaml.safe_load((ROOT / "config/step5.yaml").read_text(encoding="utf-8"))["qwen"]
KEYS = ["outlook", "demand", "costs_margins", "one_off", "next_quarter"]
ANSWERS = {"type": "object", "required": KEYS, "properties": {k: {
    "type": "object", "required": ["quote", "score"], "properties": {
        "quote": {"type": "string"}, "score": {"type": "integer", "enum": [-2, -1, 0, 1, 2]}}} for k in KEYS}}
NAMES = {"type": "object", "required": ["company", "year"], "properties": {"company": {"type": "string"}, "year": {"type": "integer"}}}


def call(path, body=None):
    req = urllib.request.Request("http://127.0.0.1:11434/api/" + path, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def ask(prompt, schema):
    r = call("chat", {"model": Q["model"], "stream": False, "think": Q["thinking"], "format": schema, "keep_alive": "2m",
                      "options": {**Q["options"], "use_mmap": True}, "messages": [{"role": "user", "content": prompt}]})
    return {"answer": r["message"]["content"], "read": r["prompt_eval_count"], "wrote": r["eval_count"], "stopped": r["done_reason"]}


LOW = 2.0       # GB: below this, in either count, Qwen is unloaded; after three tries the run stops


def enough():
    for _ in range(3):
        if min(memory()) >= LOW:
            return True
        call("generate", {"model": Q["model"], "keep_alive": 0})
        time.sleep(8)
    return False


def main(kind, seconds=1e9):
    assert next(m for m in call("tags")["models"] if m["name"] == Q["model"])["digest"].startswith(Q["digest"])
    texts = [t for t in json.loads((OUT / "texts.json").read_text(encoding="utf-8")) if t["words"] >= 150]
    if kind == "names":
        texts = random.Random(5).sample(texts, 50)
    file = OUT / f"qwen_{kind}.jsonl"
    done = {json.loads(x)["event_id"] for x in file.read_text(encoding="utf-8").splitlines()} if file.exists() else set()
    prompt, schema = (Q["prompt"], ANSWERS) if kind == "answers" else (Q["name_question"], NAMES)
    start, n, least, why = time.time(), 0, memory(), "all done"
    try:
        with file.open("a", encoding="utf-8") as f:
            for t in [t for t in texts if t["event_id"] not in done]:
                least = tuple(map(min, least, memory()))
                if time.time() - start > seconds or not enough():
                    why = "time is up" if time.time() - start > seconds else "memory low"
                    break
                r = ask(prompt.replace("{text}", "\n".join(t["text"])), schema)
                f.write(json.dumps({"event_id": t["event_id"], **r}, ensure_ascii=False) + "\n")
                f.flush()
                n += 1
        gpu = max((m["size_vram"] / 1e9 for m in call("ps")["models"] if m["name"] == Q["model"]), default=0)
        print(f"{why}: {n} texts in {time.time() - start:.0f} s, {len(texts) - len(done) - n} left; GPU {gpu:.1f} GB; "
              f"least free RAM {least[0]:.1f} GB, least left to hand out {least[1]:.1f} GB")
    finally:
        call("generate", {"model": Q["model"], "keep_alive": 0})        # free the GPU


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1e9)
