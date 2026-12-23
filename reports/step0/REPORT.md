# Step 0 results (22 Dec 2026)

**Passed.** Every model ran under 7.5 GB VRAM and 16 GB RAM, one at a time. All 13 hidden-period tests pass.

| Model | Setting | Peak VRAM | Peak RAM | Speed | Check |
|---|---|---|---|---|---|
| FinBERT | batch 32, FP16 | 0.80 GB | 1.7 GB | 302 text chunks/s | 3/3 sentences correct |
| ResNet-18 training | batch 64 x 2, mixed precision | 1.56 GB | 1.7 GB | 1,332 images/s | loss fell 0.221 to 0.000 |
| PatchTST training | batch 64 x 2, mixed precision | 0.43 GB | 1.7 GB | 2,457 windows/s | loss fell 0.474 to 0.013 |
| Qwen3 8B, 4-bit | 4,096 context | 5.38 GB | 1.1 GB | 55 tokens/s | 3/3 facts, quotes exact |
| Qwen3 8B, 4-bit | 8,192 context | 5.94 GB | 1.1 GB | 50 tokens/s | 3/3 facts, quotes exact |
| Qwen3 4B, 4-bit | 8,192 context | 3.75 GB | 1.0 GB | 68 tokens/s | 3/3 facts, quotes exact |
| PaddleOCR | GPU | 0.74 GB | 1.7 GB | 3.6 pages/s | 24/24 numbers |
| PaddleOCR | CPU | 0 | 1.6 GB | 0.07 pages/s | 24/24 numbers |

VRAM is the rise in whole-card use during the run. About 0.25 GB more was in use before each start.

## Limits of these tests
- All inputs were invented. They show that the models run, not that they are accurate on real filings.
- The Qwen test had three plainly worded facts in repetitive filler. The OCR test was one clean page with mild tilt and noise.
- Training speed excludes loading real data, so real runs will be slower.

## Fixes
- Paddle 3.4 does not find the CUDA libraries pip installs on Windows. `scripts/step4/ocr_pages.py` adds their folders.
- Paddle 3.4 crashes on CPU with oneDNN on, so it is off. CPU OCR is therefore very slow.

## Versions
PyTorch 2.14.1+cu130 (supports sm_120, the RTX 50 series), PaddlePaddle 3.4.0, PaddleOCR 3.8.0, Ollama 0.40.11, driver 617.42.
FinBERT revision `0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031`. Qwen digests: 8B `500a1f067a9f`, 4B `359d7dd4bcda`.
Full lists: `requirements.lock.txt`, `requirements-ocr.lock.txt`.
