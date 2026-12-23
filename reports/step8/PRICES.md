# Step 8: prices for the hidden year

**Written before the hidden results were opened. See [the final report](../final/REPORT.md) for the outcome.** The prices are ready, and the final test reports no open problems.

| Check | Result |
|---|---|
| Shares | HDFC Bank, ICICI Bank, Infosys, Dr Reddy's, Wipro, and the India fund EPI |
| Days | 285 trading days each, 3 Nov 2025 to 21 Dec 2026, the same days for all |
| Last possible sale | 15 Dec 2026, covered |
| Against the old price file | The 10 days in both files are identical |
| Highs and lows, zero volume, repeated days | No errors |
| Splits | None |
| Wipro +18.5% on 28 May 2026 | Not a split; the jump is in a second source too |

## Dividends

The provider's price file had three mistakes. All dates and amounts were checked against the companies' SEC filings, or for EPI against two other sources.

| Share | The provider had | Used instead |
|---|---|---|
| Infosys | $0.235 on 9 Oct 2026 | $0.275 on 3 Nov 2026 (Rs 26) |
| Dr Reddy's | Two payments in July 2026 | One, $0.083 on 9 Jul 2026 (Rs 8) |
| EPI | $1.197 on 7 Dec 2026 | $1.212 on 9 Dec 2026 |

Five more dividends were right: Infosys 10 Jun, Wipro 27 Jan and 27 Jul, HDFC Bank 18 Jun, ICICI Bank 3 Aug 2026.

Small doubt: Dr Reddy's US ex-date is taken from the first entry of the provider. If it were another day in July, a trade could change by at most 0.7 points.

The corrections are in `config/us_prices_final.yaml`. Fingerprint of the price table: `0183a3b0daf876bc95f6d4684d37260ffb74a7792f64b515c51883c755ad4e61`

## What was seen on the way

Checking dividends meant searching the companies' filings from the hidden year. A few lines about Wipro's business and results came up with them. The model and pass mark were already locked and were not touched, so this cannot change the test.
