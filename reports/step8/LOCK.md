# Step 8a: the final model is locked

**Written before the hidden results were opened. They were opened on 23 Dec 2026: see [the final report](../final/REPORT.md).** This page says in simple words what [the lock file](../../config/final_model_lock.yaml) fixes. If the two ever differ, the lock file counts.

Fingerprint: `16189ee4a16f996176645e36881f57f2b247f0b7aa6ee322ea31795519cea848`

## What is locked

| Item | Value |
|---|---|
| Model | The Step 3 model on six results numbers. Text, charts and PatchTST did not win, so nothing is added |
| Trained on | 390 visible results, 2010 to 2025. The last training trade was sold on 21 Aug 2025 |
| Buy rule | Buy when the forecast is above the middle training forecast. It would have bought half of the visible results |
| Trade | US-listed share, first US open on a later day than the results, held 20 trading days |
| Hidden results | 16, announced 15 Nov 2025 to 14 Nov 2026 |
| Compared with | The India fund EPI, dividends included |

The six weights are written out as plain numbers, so the model cannot drift. They are tiny: the forecasts for all visible results lie between -0.39% and +0.37%. The training found hardly anything to hold on to.

## The pass mark

The bought trades must beat EPI after costs, at normal and at doubled slippage. The whole 95% range must be above zero, **measured in two ways**: by redrawing whole quarters, as in Step 3, and trade by trade with Student's t.

**Why two ways.** The Step 3 way was made for hundreds of trades. With 16 results it would pass 9% of the time by luck. Both together pass 2% of the time. This was worked out on visible results only.

With fewer than 5 trades, or trades in fewer than 3 quarters, the verdict is "too few trades to judge".

## What the test can and cannot show

About 9 of the 16 results are likely to be bought. That is very few.

| True edge per trade | Chance of a pass |
|---|---|
| None | 2% |
| 1 point | 7% |
| 2 points | 14% |
| 4 points | 34% |
| 6 points | 60% |
| 8 points | 81% |

- **A fail is expected**, because the same model lost 0.53% a trade against EPI on the visible years.
- **A fail would not prove there is no edge.** A real edge of 1 or 2 points would be missed most of the time.
- **A pass would not prove a profit.** It would be one good year after 12 years without one.

## Safety

- The hidden data opens only with the exact fingerprint above, and only once.
- An older test tried to open the hidden data to see it refused. With a lock in place, running the tests would have opened it for real. This was fixed before the lock was written.
- The test refuses to start if any locked code, setting or visible result has changed.
- The whole test was rehearsed on 11 visible years, each treated as if it were hidden. All returns match Step 3.
- All 173 tests pass.

## Next, only after approval

1. Get prices for five shares and EPI, November 2025 to December 2026. Check splits and dividends against company documents and write down every correction.
2. Open the hidden results once and report the verdict unchanged.
