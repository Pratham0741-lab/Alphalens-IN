"""C1: ResNet-18 on chart pictures, for every test year and seed. Prints no link with any test return.
python train.py [most seconds]. Finished pairs are kept, so a stopped run carries on. When memory is low it waits, then stops cleanly."""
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
from torchvision.models import resnet18

from alphalens.charts import draw, result_windows, samples, years
from alphalens.config import ROOT
from alphalens.machine import enough, memory

PLANS = [ROOT / "config/steps4to7.yaml", ROOT / "config/step6.yaml"]
CFG = yaml.safe_load(PLANS[1].read_text(encoding="utf-8"))
OUT, WEIGHTS = ROOT / "data/interim/charts", ROOT / "data/models" / CFG["C1"]["weights"]
DEV = "cuda"
PAINT = torch.tensor([[255, 255, 255], [0, 150, 80], [210, 40, 40]]) / 255
PAINT = (PAINT - torch.tensor([0.485, 0.456, 0.406])) / torch.tensor([0.229, 0.224, 0.225])  # as ImageNet pictures were


def marks():
    return {p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in PLANS}


def new_model(weights):
    m = resnet18(weights=None)
    if weights is not None:
        assert hashlib.sha256(weights.read_bytes()).hexdigest().startswith(weights.stem.split("-")[1]), "wrong weights file"
        m.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    m.fc = nn.Linear(m.fc.in_features, 1)
    return m.to(DEV)


def paint(pictures):
    return PAINT.to(DEV)[pictures.long()].permute(0, 3, 1, 2).contiguous()  # four times faster than without


@torch.inference_mode()
def forecast(m, pictures, batch=64):
    m.eval()
    with torch.autocast(DEV, dtype=torch.float16):
        return torch.cat([m(paint(b)).squeeze(1).float() for b in pictures.split(batch)]).cpu().numpy()


def fit(pictures, y, seed, epochs, weights, check=None):
    """Trains on scaled `y`. With check=(pictures, y) also returns the error on it after every epoch."""
    torch.manual_seed(seed)
    c, m, errors = CFG["C1"], new_model(weights), []
    opt = torch.optim.AdamW(m.parameters(), lr=c["optimiser"]["rate"], weight_decay=c["optimiser"]["weight_decay"])
    scaler, y = torch.amp.GradScaler(), torch.tensor(y, dtype=torch.float32, device=DEV)
    for _ in range(epochs):
        m.train()
        for k in torch.randperm(len(y), device=DEV).split(c["batch"]):
            if len(k) < 2:
                continue
            with torch.autocast(DEV, dtype=torch.float16):
                loss = ((m(paint(pictures[k])).squeeze(1).float() - y[k]) ** 2).mean()
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            opt.zero_grad(set_to_none=True)
        if check:
            errors.append(float(np.mean((forecast(m, check[0]) - check[1]) ** 2)))
    return m, errors


def scale(y, clip):
    """Limits, middle and size from these returns only."""
    low, high = np.quantile(y, clip)
    c = np.clip(y, low, high)
    return lambda v: (np.clip(v, low, high) - c.mean()) / c.std(), lambda f: f * c.std() + c.mean()


def one(pictures, s, cal, year, seed, weights, ask):
    """Chooses the epochs on the last training year, retrains on all of it, forecasts the pictures `ask`."""
    train, early, late = years(s, cal, year, CFG["gap_days"])
    y, on = s["target"].to_numpy(), lambda mask: pictures[torch.as_tensor(np.flatnonzero(mask), device=DEV)]
    to, _ = scale(y[early], CFG["clip"])
    _, errors = fit(on(early), to(y[early]), seed, CFG["C1"]["most_epochs"], weights, (on(late), to(y[late])))
    best = int(np.argmin(errors)) + 1
    to, back = scale(y[train], CFG["clip"])
    m, _ = fit(on(train), to(y[train]), seed, best, weights)
    return {"epochs": best, "errors": errors, "train": back(forecast(m, on(train))), **{k: back(forecast(m, v)) for k, v in ask.items()}}


def main(seconds=1e9):
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_step3 import load
    OUT.mkdir(parents=True, exist_ok=True)
    lock, now = OUT / "plan.json", json.dumps(marks(), sort_keys=True)
    assert WEIGHTS.exists(), "ImageNet weights are not on the laptop"
    if not lock.exists():
        lock.write_text(now, encoding="utf-8")
    elif lock.read_text(encoding="utf-8") != now:
        raise SystemExit("refused: a plan file changed after the first training")
    cfg, e, p, cal = load()
    s, w = samples(p, cal, CFG["hold"])
    on_gpu = lambda w: torch.as_tensor(np.stack([draw(x) for x in w]), device=DEV)
    pictures, results = on_gpu(w), on_gpu(result_windows(e, p))
    del w, p
    t = cfg["training"]
    todo = [(y, k) for y in range(t["first_test_year"], t["last_test_year"] + 1) for k in CFG["C1"]["seeds"]
            if not (OUT / f"{y}_{k}.npz").exists()]
    start, n, least = time.time(), 0, memory()
    for year, seed in todo:
        least = tuple(map(min, least, memory()))
        if time.time() - start > seconds or not enough(torch.cuda.empty_cache):
            break
        r = one(pictures, s, cal, year, seed, WEIGHTS,
                {"days": pictures[torch.as_tensor(np.flatnonzero(s["entry_date"].dt.year == year), device=DEV)],
                 "results": results[torch.as_tensor(np.flatnonzero(e["announced_on"].dt.year == year), device=DEV)]})
        half = OUT / f"{year}_{seed}.part.npz"
        np.savez(half, **r)
        half.replace(OUT / f"{year}_{seed}.npz")
        n += 1
    print(json.dumps({"trained_now": n, "left": len(todo) - n, "seconds": round(time.time() - start), "least_free_gb": [round(x, 1) for x in least],
                      "gpu_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2)}))


if __name__ == "__main__":
    main(*(float(x) for x in sys.argv[1:2]))
