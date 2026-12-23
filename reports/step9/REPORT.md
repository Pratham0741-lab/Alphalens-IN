# Step 9: the app

**Result: done.** It is a Streamlit app, opens with one command and shows the same numbers as the reports.

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

It opens at `http://localhost:8501`. A first version without Streamlit was replaced on 23 December 2026.

## What it shows

| Page | Content |
|---|---|
| Overview | What the project is, the answer, every strategy with its 95% range at three slippage levels, the final test, year by year, limits |
| Trades | All 307 tested results (291 from 2014 to 2025, 16 from the hidden year): the decision, how much each of the six inputs moved the forecast, and what happened |
| Experiments | All 10, with what each was compared with, its range and its outcome, and all 29 logged runs |
| PDF checker | The 70 test tables next to the numbers read, and a check for your own PDF |
| Reports | The written reports |

No new experiment was run, and nothing in the locked model was changed.

## Checks

- The tests compare the app's numbers with the printed reports of Steps 3 to 7 and the final report.
- For every one of the 307 results, the six pushes add up to the saved forecast.
- All 14 locked files still have the fingerprints written in the lock.
- One test PDF was uploaded in the app. All 8 numbers were the same as in Step 4.

## What changed in the project

- **Streamlit needs an older pyarrow**, the package that reads the data files: 26.0.1 instead of the 27.0.0 used in the study. Every number the app shows came out identical.
- **Dash characters in the page reader** (`scans.py`, `results.py`) and in `text.py` are now written by their code names. The old and new reader gave the same output on all 112 saved pages. The new fingerprint is noted in `reports/step4/frozen.json`.
- **One-time scripts were removed:** the hardware benchmarks of Step 0, and trial runs and hand checks whose results are already in the reports.

## Limits

- **The PDF reader missed its bar** (96.6% right, 98% needed), was built for seven companies and was tested on imitation scans. Compare its numbers with the page.
- Checking a PDF needs an NVIDIA graphics card and about 3 GB of free memory. It takes about 30 seconds, longer when another program uses the card.
- Scanned pages, and collecting the numbers afresh, need the private `data/` folder. Without it the app uses the saved copy in `reports/dashboard/data.json`.
- The app is set to open only on this computer.
