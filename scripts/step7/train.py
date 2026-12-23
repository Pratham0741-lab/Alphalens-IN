"""V1: PatchTST on 252 days of moves and ranges, for every test year and seed. Prints no test error.
python train.py [most seconds]. Finished pairs are kept. When memory is low it waits, then stops cleanly."""
import hashlib
import json
import os
import sys
import time

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")  # each helper thread reserves memory
import numpy as np
import torch
import yaml
from torch import nn
from transformers import PatchTSTConfig, PatchTSTModel

from alphalens.charts import years
from alphalens.config import ROOT
from alphalens.machine import enough, memory
from alphalens.moves import BACK, table

PLANS = [ROOT / "config/steps4to7.yaml", ROOT / "config/step7.yaml"]
CFG = yaml.safe_load(PLANS[1].read_text(encoding="utf-8"))
OUT, DEV, P = ROOT / "data/interim/volatility", "cuda", CFG["PatchTST"]


def marks():
    return {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in PLANS}


class Windows:
    """All 252-day windows, cut out on the GPU when they are needed."""

    def __init__(self, s, series):
        names, start, parts = sorted(series), {}, []
        for t in names:
            start[t] = sum(map(len, parts))
            x = series[t]
            parts.append(np.column_stack([x["move"].fillna(0), np.log(x["range"])]))
        self.all = torch.tensor(np.concatenate(parts), dtype=torch.float32, device=DEV)
        self.end = torch.tensor((s["ticker"].map(start) + s["row"]).to_numpy(), device=DEV)   # the day of the trade, not included
        self.back = torch.arange(-BACK, 0, device=DEV)

    def __call__(self, i):
        return self.all[self.end[i][:, None] + self.back]


class Net(nn.Module):
    """PatchTST with its usual output layer: all patches side by side, then one number."""

    def __init__(self):
        super().__init__()
        n = P["network"]
        c = PatchTSTConfig(num_input_channels=2, context_length=BACK, scaling=None, attention_dropout=n["dropout"], ff_dropout=n["dropout"],
                           **{k: v for k, v in n.items() if k != "dropout"})
        self.body = PatchTSTModel(c)
        patches = (BACK - c.patch_length) // c.patch_stride + 1
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(n["dropout"]), nn.Linear(2 * patches * c.d_model, 1))

    def forward(self, x):
        return self.head(self.body(past_values=x).last_hidden_state)


def fit(win, y, rows, seed, epochs, check=None):
    """Trains on the days `rows`. With check=rows also returns the QLIKE error on them after every epoch."""
    torch.manual_seed(seed)
    at = lambda mask: torch.as_tensor(np.flatnonzero(mask), device=DEV)
    rows, errors = at(rows), []
    seen = win(rows[::20]).reshape(-1, 2)
    middle, wide, level = seen.mean(0), seen.std(0), torch.log(y[rows].mean())
    m = Net().to(DEV)
    opt = torch.optim.AdamW(m.parameters(), lr=P["optimiser"]["rate"], weight_decay=P["optimiser"]["weight_decay"])

    def out(i):
        with torch.autocast(DEV, dtype=torch.bfloat16):
            o = m((win(i) - middle) / wide)
        return o.squeeze(1).float() + level

    def forecast(i):
        m.eval()
        with torch.inference_mode():
            return torch.cat([out(b) for b in i.split(1024)])

    for _ in range(epochs):
        m.train()
        for k in torch.randperm(len(rows), device=DEV).split(P["batch"]):
            g = out(rows[k])
            loss = (y[rows[k]] * torch.exp(-g) + g).mean()      # QLIKE without the parts that do not depend on the forecast
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), P["optimiser"]["largest_step"])
            opt.step()
        if check is not None:
            i = at(check)
            r = y[i] * torch.exp(-forecast(i))
            errors.append(float((r - torch.log(r) - 1).mean()))
    return lambda mask: torch.exp(forecast(at(mask))).double().cpu().numpy(), errors


def one(win, s, cal, year, seed, ask):
    """Chooses the epochs on the last training year, trains again on all of it, forecasts the days `ask`."""
    train, early, late = years(s, cal, year, CFG["gap_days"])
    y = torch.tensor(s["target"].to_numpy(), dtype=torch.float32, device=DEV)
    _, errors = fit(win, y, early, seed, P["most_epochs"], late)
    best = int(np.argmin(errors)) + 1
    forecast, _ = fit(win, y, train, seed, best)
    return {"epochs": best, "errors": errors, "train": forecast(train), "test": forecast(ask)}


def test_days(s, year):
    return ((s["entry_date"].dt.year == year) & (s["row"] % CFG["horizon"] == 0)).to_numpy()


def main(seconds=1e9):
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_step3 import load
    OUT.mkdir(parents=True, exist_ok=True)
    lock, now = OUT / "plan.json", json.dumps(marks(), sort_keys=True)
    if not lock.exists():
        lock.write_text(now, encoding="utf-8")
    elif lock.read_text(encoding="utf-8") != now:
        raise SystemExit("refused: a plan file changed after the first training")
    cfg, _, p, cal = load()
    s, series = table(p, cal, CFG["horizon"])
    win, t = Windows(s, series), cfg["training"]
    todo = [(y, k) for y in range(t["first_test_year"], t["last_test_year"] + 1) for k in P["seeds"] if not (OUT / f"{y}_{k}.npz").exists()]
    start, n, least = time.time(), 0, memory()
    for year, seed in todo:
        least = tuple(map(min, least, memory()))
        if time.time() - start > seconds or not enough(torch.cuda.empty_cache, room=2.0):  # a run needs well under 1 GB more
            break
        half = OUT / f"{year}_{seed}.part.npz"
        np.savez(half, **one(win, s, cal, year, seed, test_days(s, year)))
        half.replace(OUT / f"{year}_{seed}.npz")
        n += 1
    print(json.dumps({"trained_now": n, "left": len(todo) - n, "seconds": round(time.time() - start), "least_free_gb": [round(x, 1) for x in least],
                      "gpu_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2)}))


if __name__ == "__main__":
    main(*(float(x) for x in sys.argv[1:2]))
