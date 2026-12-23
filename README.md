# AlphaLens-IN

**Can we predict how a share moves after an Indian company's quarterly results, and is any profit left after costs?**

AlphaLens-IN is a research project that answers this question with real data, strict testing rules and an interactive Streamlit app.

**The answer: no profitable pattern was found** with these seven companies and this data.

> Research only. It places no real trades, and nothing here is advice to buy or sell.

## About the project

**What it is.** When a company reports its results, its share price may keep moving in the same direction for some weeks. This idea is called *post-earnings drift*. This project tests whether it works for large Indian companies.

**What it does.**

1. Collects quarterly results from official US filings, with the date each one became public.
2. Turns every result into six numbers, such as income growth and the size of the surprise.
3. Lets a model decide which shares to buy, using only what was known on that day.
4. Tests every decision on past prices, with all trading costs included.
5. Shows the results, and the reason for every decision, in a Streamlit app.

**How one trade works.** Buy the company's US-listed share on the first US trading day after its results. Hold it for 20 trading days. Compare the return with holding the India fund EPI over the same days.

**Companies.** Infosys, Wipro, HDFC Bank, ICICI Bank, Dr Reddy's, Tata Motors and Vedanta/Sterlite.

## Results

Returns are per trade, after all costs, compared with EPI.

| Test | Trades | Average return | 95% range |
|---|---|---|---|
| Main model, 2014 to 2025 | 165 of 291 results | -0.53% | -1.64% to +0.62% |
| Buying after every result, 2014 to 2025 | 291 | -0.37% | -1.14% to +0.40% |
| Main model, hidden year (final test) | 3 of 16 results | -1.34% | -17.3% to +14.6% |

- **2014 to 2025:** the average is a loss, but the range includes zero, so it could be luck.
- **Hidden year:** three trades are too few to judge. The rules for this were written before the data was opened.
- **Text, chart pictures and a neural network for price swings** did not help.

## Start the app

You need Python 3.11 or newer. In PowerShell, inside the project folder, run these two lines once:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

Then start the app:

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

It opens in your browser at `http://localhost:8501`. Press Ctrl+C in the same window to stop it.

| Page | What it shows |
|---|---|
| Overview | What the project is, the answer, every strategy, the final test and each year |
| Trades | Every result: bought or not, why, and what happened next |
| Experiments | All 10 experiments, how each one did, and the log |
| PDF checker | Numbers read from scanned pages, and a check for your own PDF |
| Reports | The written report of each step |

The app works without the private data. Only the scanned pages and the check of your own PDF need extra files that are not in this repository. That check also needs an NVIDIA graphics card.

## How it was built

| Step | What was done | Outcome |
|---|---|---|
| 1 | Collected results from US filings | 392 results ready, 16 hidden |
| 2 | Built a backtester that counts every cost | Passed its checks |
| 3 | Simple model on six numbers from the results | No profit |
| 4 | Read numbers from scanned pages (PaddleOCR) | 96.6% right, 98% was needed |
| 5 | Scored the text of filings (FinBERT and Qwen) | Did not help |
| 6 | Looked at price charts (ResNet-18) | Did not help |
| 7 | Forecast the size of price swings (PatchTST) | Did not beat the simple method (HAR) |
| 8 | Final test on the hidden year, opened once | Too few trades to judge |
| 9 | Built the Streamlit app | Done |

**Rules that kept it honest**

- Only information that was public before the trade is used.
- The model learns from the past and is tested on later years.
- Experiments and their pass marks were written down before they were run. All 10 are shown, including the failures.
- The final year was locked away and opened once. The model was not changed afterwards.

**Tools:** Python, pandas, scikit-learn, LightGBM, PyTorch, PaddleOCR, Ollama, Streamlit and Altair.

## Project structure

| Path | What is inside |
|---|---|
| `app.py` | The Streamlit app |
| `src/alphalens/` | The main code: data, costs, backtester, models |
| `scripts/` | The scripts that ran each step |
| `config/` | Settings, costs and the locked final model |
| `reports/` | A report for each step, with all the numbers |
| `tests/` | Automatic checks |
| `PLAN.md` | The plan and its rules |

## Data

| Data | Source | In this repository? |
|---|---|---|
| Company results | US SEC filings | No. `scripts/fetch_sec.py` can download them |
| Share prices | EODHD | No. Private, non-commercial use only |
| Nifty 50 members | List of changes on Wikipedia | Yes, `config/index_members.yaml` |
| Results of the tests | This project | Yes, `reports/` |

**The whole study cannot be rerun from this repository alone**, because the price files may not be shared.

To download the filings, create `config/local.yaml` with one line. The SEC asks automated visitors for a contact email, and git ignores this file:

```yaml
sec_contact_email: your-email@example.com
```

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest --ignore tests/test_charts.py --ignore tests/test_moves.py
```

The two files left out need PyTorch. All package versions are listed in `requirements.lock.txt` and, for the page reader, `requirements-ocr.lock.txt`.

## Limits

- Seven companies and US-listed shares only, not shares traded in India.
- The result does not prove that no pattern exists for other companies, more data or another holding time.
- Slippage, the price lost when trading, is an assumption: 0.10% on each side, or one cent if that is more. Doubled and tripled slippage were tested too.
- The scanned pages were imitations made from clean tables. Real scans may be harder to read.
- The project was not in git before the final test, so there is no outside proof that the lock came first.

## Read more

- [Final report](reports/final/REPORT.md)
- [Plan and rules](PLAN.md)
- [Data sources and their terms](reports/step1a/SOURCES.md)
- [List of experiments](reports/steps4to7/EXPERIMENTS.md)
- [Locked final model](reports/step8/LOCK.md)
