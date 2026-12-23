# Step 6: do chart pictures help?

**Result: no.** The image model did not beat a simple model given the same prices as numbers, and did not beat buying after every result. None of the three made money compared with the India fund (EPI). Charts do not go forward to the final model.

## Results

All 291 results from 2014 to 2025. Returns are per trade, after costs, compared with holding EPI over the same days.

| Model | Trades | Return vs EPI | 95% range | At 2x slippage | At 3x slippage |
|---|---|---|---|---|---|
| C1: ResNet-18 on chart pictures | 145 | -0.50% | -1.57 to +0.57 | -0.73% | -0.96% |
| C2: decision trees on the same prices | 130 | -0.48% | -1.63 to +0.63 | -0.71% | -0.93% |
| Buying after every result | 291 | -0.37% | -1.14 to +0.40 | -0.60% | -0.83% |

To win, C1 had to be above zero over the whole 99% range in both comparisons, at 1x slippage:

| Comparison | Difference per trade | 95% range | 99% range | Win? |
|---|---|---|---|---|
| C1 minus C2 | -0.02 points | -1.19 to +1.11 | -1.59 to +1.47 | No |
| C1 minus buying after every result | -0.13 points | -1.03 to +0.77 | -1.31 to +1.07 | No |
| C2 minus buying after every result (for information) | -0.11 points | -0.96 to +0.73 | -1.20 to +1.02 | No |

| Model | Sharpe | Worst fall | Win rate | Yearly turnover |
|---|---|---|---|---|
| C1 | -0.02 | -19% | 52% | 1.23x |
| C2 | -0.10 | -17% | 47% | 1.15x |
| Buying after every result | 0.07 | -26% | 49% | 2.45x |

## Why it failed

- **It learned the past by heart.** On its own training pictures the forecasts matched the outcomes almost perfectly (link of 0.92 to 0.95, where 1 is perfect). On new results the link was -0.02, which is none.
- **On the last training year, used only to choose how long to train, it mostly did worse than guessing the average.** Only 7 of 36 runs did better, by 8% at most.
- **Starting points mattered a lot.** The same model started from three random seeds agreed only partly with itself (link of 0.30 to 0.67). A real pattern would be found each time.

| Link between forecast and outcome | On the 291 results | On every 5th day, 3,809 pictures |
|---|---|---|
| C1 pictures | -0.02 (-0.13 to +0.11) | +0.05 (-0.00 to +0.09) |
| C2 numbers | -0.04 (-0.15 to +0.07) | -0.03 (-0.07 to -0.00) |

The +0.05 on ordinary days is tiny, its range touches zero, and it was not the test we agreed on. It does not change the result.

## How it was done

- Each picture shows 60 days of candles and volume, ending at the last close before the trade. No names, dates or price labels.
- Training pictures: every 5th day of the seven shares, 1,624 for the first test year and 5,254 for the last.
- For each test year the model saw only trades that had ended at least 20 trading days before that year.
- 12 years x 3 seeds = 36 trained models; the three seeds are averaged and count as one experiment.
- Settings were fixed in `config/step6.yaml` before any training, and nothing was changed after the result.

## What to keep in mind

- **A small effect could be missed.** The test could only confirm an improvement of roughly 1.5 points per trade or more.
- **Seven companies are few for an image model.** Published work on chart pictures uses thousands of shares. This shows charts do not help here, not that they never help.
- **Each picture is stretched to fill its frame**, so it does not show how large the moves were in percent. The numbers model had the same limit, to keep the comparison fair.
- **The starting weights come from photos**, not charts.

## Checks

- The picture never contains the trade day or later: checked by deleting later prices for 40 results.
- On invented prices with a planted pattern the image model found it (link +0.28). In eight invented markets of pure luck the average link was -0.02, with an error of 0.02.
- The returns match Step 3 for every trade, and the main differences were recomputed with separate code.
- The hidden period was not touched. All 164 tests pass.

## Computer use

| Item | Used | Limit |
|---|---|---|
| GPU memory | 2.9 GB | 6 GB |
| RAM, training program | about 2 GB | 16 GB |
| Time to train all 36 | about 45 minutes, with waiting | |

- Training paused when other programs filled the memory. The program was made smaller and now waits for room; the approved settings stayed the same.
- For under a minute two copies ran by mistake. The second was stopped and finished nothing.
- The starting weights are PyTorch's `resnet18-f37072fd.pth` (47 MB). download.pytorch.org passed the request on to its own mirror, download-r2.pytorch.org. The fingerprint matches.

**Experiments used: 9 of 10.** All runs are in `reports/experiments.jsonl`, all numbers in `reports/step6/results.json`.
