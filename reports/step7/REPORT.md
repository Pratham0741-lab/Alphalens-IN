# Step 7: can PatchTST forecast the size of moves better than HAR?

**Result: no.** PatchTST's average error was slightly higher than that of HAR, the simple standard method. It does not replace HAR.

## Results

Both models forecast how large daily moves will be over the next 20 trading days. They were compared on 1,105 forecasts from 2014 to 2025: every 20th trading day, for seven shares and the India fund (EPI). The error is QLIKE: 0 is perfect, lower is better.

| Method | Average error |
|---|---|
| **HAR** (last 1, 5 and 22 days) | **0.274** |
| PatchTST (last 252 days) | 0.284 |
| Expecting the last 22 days again (for information) | 0.366 |

| Comparison | Difference | 95% range | 99% range | Win? |
|---|---|---|---|---|
| HAR error minus PatchTST error | -0.010 | -0.057 to +0.023 | -0.072 to +0.030 | No |

To win, PatchTST needed the whole 99% range above zero. The range covers zero, so PatchTST is not shown to be worse either; the two are too close to call.

## Where PatchTST gained and lost

- **Usually a little better, sometimes much worse.** It was closer on 56% of forecasts and had the lower error in 9 of 12 years. The bad years were 2020, 2022 and 2024.
- **Two dates in early 2020 cost the most:** 19 February and 18 March, around the start of the Covid crash. The next was 4 June 2024, the day of India's election count. It expected far too little movement.
- **Without 18 March 2020 PatchTST would have been slightly ahead.** We cannot drop that date: sudden jumps are exactly when a forecast of risk matters, and choosing dates after seeing the result is not allowed.

| Year | HAR | PatchTST | | Year | HAR | PatchTST |
|---|---|---|---|---|---|---|
| 2014 | 0.187 | **0.173** | | 2020 | **0.712** | 0.944 |
| 2015 | 0.286 | **0.265** | | 2021 | 0.266 | **0.200** |
| 2016 | 0.242 | **0.216** | | 2022 | **0.146** | 0.160 |
| 2017 | 0.229 | **0.179** | | 2023 | 0.250 | **0.237** |
| 2018 | 0.193 | **0.170** | | 2024 | **0.219** | 0.338 |
| 2019 | 0.241 | **0.220** | | 2025 | 0.269 | **0.252** |

| Share | HAR | PatchTST | | Share | HAR | PatchTST |
|---|---|---|---|---|---|---|
| HDFC Bank | **0.242** | 0.289 | | Tata Motors | 0.268 | **0.237** |
| ICICI Bank | **0.228** | 0.258 | | Vedanta | 0.353 | **0.282** |
| Infosys | 0.277 | **0.274** | | Wipro | **0.239** | 0.264 |
| Dr Reddy's | 0.249 | **0.241** | | EPI | **0.361** | 0.415 |

The tables by year and share only describe what happened. They are not tests, and no share or year may be picked from them.

## What this means for the final model

No experiment in Steps 5 to 7 won. By the approved rule, **the Step 3 model on results numbers goes to the hidden test alone**, with equal trade sizes. That model showed no profit on the visible years: -0.53% per trade against EPI, with a 95% range of -1.64 to +0.62.

Moves can be forecast in size: HAR's error is a quarter lower than expecting the last 22 days again. That says how rough the ride will be, not which way the price goes.

## How it was done

- Both models were trained on the same days, once per test year, using only days whose 20-day outcome had ended at least 20 trading days before that year: 7,736 for the first year, 28,640 for the last.
- Both were fitted directly on the error they are judged by.
- 12 years x 3 random starts = 36 PatchTST models, averaged and counted as one experiment.
- Settings were fixed in `config/step7.yaml` before any training on real prices, and nothing was changed after the result.

## What to keep in mind

- **The result leans on a few dates.** With so few market shocks in 12 years, no test here can say much about how PatchTST handles the next one.
- **Eight series are few for PatchTST.** More shares or finer prices might help it.
- **The shares move together**, so 1,105 forecasts hold far less information than the number suggests. That is why whole quarters are redrawn together.

## Checks

- On invented prices PatchTST beat HAR when an old pattern was planted (0.188 against 0.206), lost when moves drifted slowly, and got no help when there was nothing to find.
- The target, every HAR forecast and the final range were recomputed with separate code and agree.
- The hidden period was not touched. All 168 tests pass.

## Computer use

| Item | Used | Limit |
|---|---|---|
| GPU memory | 0.3 GB per model | 6 GB |
| Memory, training program | about 1.4 GB | 16 GB |
| Time | about 30 minutes, much of it waiting for memory | |

- The memory rule was lowered from 4 GB to 2 GB of free room, because this model is small.
- For some minutes two copies ran at once by mistake: the first was thought to have stopped. Both used the same settings and seeds, and all 36 files were checked before the comparison.

**Experiments used: 10 of 10.** All runs are in `reports/experiments.jsonl`, all numbers in `reports/step7/results.json`.
