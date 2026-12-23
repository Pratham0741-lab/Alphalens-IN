# Step 1b: dataset

**Status: built.** 392 results with prices are ready for Steps 2-7. 16 more are stored apart for the final test. One gate item is met only through secondary sources: index membership (see the gate table).

## Final counts

| | Results |
|---|---|
| Usable results | 399 |
| Lost: Tata Motors after it left the US exchange (Dec 2022 to Sep 2023) | 4 |
| Left out: the 20-day holding period touches the hidden period (Oct 2025) | 3 |
| **Ready to use** | **392** |
| Hidden, stored apart, only counted | 16 |

| Year | Expected | Ready | Missing |
|---|---|---|---|
| 2010 | 25 | 24 | 1 |
| 2011 | 28 | 27 | 1 |
| 2012 | 27 | 27 | 0 |
| 2013 | 23 | 23 | 0 |
| 2014 | 28 | 27 | 1 |
| 2015 | 28 | 28 | 0 |
| 2016 | 25 | 25 | 0 |
| 2017 | 26 | 26 | 0 |
| 2018 | 28 | 28 | 0 |
| 2019 | 28 | 28 | 0 |
| 2020 | 27 | 26 | 1 |
| 2021 | 24 | 24 | 0 |
| 2022 | 24 | 24 | 0 |
| 2023 | 24 | 20 | 4 |
| 2024 | 24 | 18 | 6 |
| 2025 | 23 | 17 | 6 |
| **Total** | **412** | **392** | **20** |

By company: Infosys 64, HDFC Bank 63, ICICI Bank 63, Wipro 60, Dr Reddy's 59, Tata Motors 50, Vedanta 22, Sterlite 11.

# Part 1: results

## What was built

Every quarterly result found in the companies' own SEC filings, with the numbers as first reported and the date they became public. All 3,683 filings needed for the visible period downloaded without a failure.

| | Company-quarters |
|---|---|
| Found | 429 |
| Left out: not in the Nifty 50 that day | 23 |
| Left out: no announcement date in the filing | 7 |
| **Usable** | **399** |

| Company | Usable | Period |
|---|---|---|
| Infosys | 64 | 2010-2025 |
| HDFC Bank | 64 | 2010-2025 |
| ICICI Bank | 64 | 2010-2025 |
| Wipro | 60 | 2010-2025 |
| Dr Reddy's | 60 | 2010-2025 |
| Tata Motors | 54 | 2010-2023 |
| Vedanta | 22 | to 2020 |
| Sterlite (became Vedanta) | 11 | to 2013 |

**Hidden period:** 25 company-quarters, 16 usable. Kept in `data/holdout`; only the counts were looked at. Sixteen events are too few to prove or disprove a profit on their own.

## Missing results by year, before prices

"Expected" means the company was in the Nifty 50 about when that quarter's results came out.

| Year | Expected | Usable | Missing |
|---|---|---|---|
| 2010 | 25 | 24 | 1 |
| 2011 | 28 | 27 | 1 |
| 2012 | 27 | 27 | 0 |
| 2013 | 23 | 23 | 0 |
| 2014 | 28 | 27 | 1 |
| 2015 | 28 | 28 | 0 |
| 2016 | 25 | 25 | 0 |
| 2017 | 26 | 26 | 0 |
| 2018 | 28 | 28 | 0 |
| 2019 | 28 | 28 | 0 |
| 2020 | 27 | 26 | 1 |
| 2021 | 24 | 24 | 0 |
| 2022 | 24 | 24 | 0 |
| 2023 | 24 | 24 | 0 |
| 2024 | 24 | 18 | 6 |
| 2025 | 23 | 20 | 3 |
| **Total** | **412** | **399** | **13** |

Missing: Tata Motors Mar 2010, Mar 2011, and Dec 2023 to Jun 2025 (it stopped filing with the SEC); Dr Reddy's Sep 2014; Vedanta Jun 2020; Wipro Dec 2023 and Mar 2024.

## Checks

| Check | Result |
|---|---|
| 50 random events compared with the filing text (fresh sample on the final data) | No wrong date or profit found |
| Net profit against the "last year" column printed a year later | 330 of 353 within 0.5%, 15 more within 10%, 8 further off |
| Net profit against the next quarter's "previous quarter" column | 274 of 280 within 0.5% |
| Profit before tax against the same later column | 330 of 353 within 0.5% |
| Profit before tax against the next quarter's "previous quarter" column | 276 of 280 within 0.5% |
| Profit before tax minus tax equals net profit, within 1% | 317 of 344 |
| Nifty 50 membership against dated member lists | 214 of 216 agree |
| Automated tests | 50 pass |

- **Net profit note:** Large gaps are mostly restated figures (Tata Motors' 2016-17 accounting change) or two accounting standards (Dr Reddy's). The first reported number is the one stored.
- **Tax check:** the misses seen are mainly Tata Motors, whose net profit includes its share of joint ventures.
- **Membership:** the two disagreements are lists stamped 1-3 days after a change. Neither affects an event.
- **Who did the hand check:** Claude read the events against the filings. Nobody else has checked them.

## Limits

1. **Small and narrow.** Seven large companies, not the Nifty 200. Results cannot be taken as true for Indian shares in general.
2. **Selection bias.** Companies listed in the US are bigger and more closely followed than most, so price drift may be weaker.
3. **Announcement times.** Every event is treated as public after market close that day, so the test enters at the next day's US open. The first US reaction is usually missed.
4. **Membership source.** Dates come from Wikipedia's cited list, checked against a free file. NSE's own download is not allowed, so "matches official records" is **not met** directly.
5. **Previous quarter.** 117 events do not print it. It can be taken from the earlier event where one exists.
6. **Different bases.** Banks use standalone numbers, others consolidated. Two events have an unknown basis (Infosys Jun 2011, Tata Motors Dec 2009). Three Dr Reddy's quarters (Mar, Jun, Sep 2015) have no income figure.
7. **October 2025.** Three of the five events hold into the hidden period and are left out.

# Part 2: prices

The project now uses the companies' **US-listed shares, in dollars** (approved 22 Dec 2026). No source that was found allows NSE prices to be downloaded without an account.

- **Source:** EODHD through Firecrawl, daily, 2 Jan 2009 to 14 Nov 2025. 110 credits used in total, including the failed test and the Nifty 50 file.
- **Quality:** no missing days, duplicates or impossible prices in any of the eight series.
- **Sterlite is included.** An earlier version of this report said it was lost. Its history sits under Vedanta's code.
- **Comparison fund:** EPI, a US-listed India fund, with its dividends.
- **Trade:** buy at the first US open on a later day than the results, sell at the open 20 sessions later. Dividends and splits in between are counted.

## Price checks

| Check | Result |
|---|---|
| Prices against the highs and lows in the companies' annual reports, 2009-2018 | 317 of 327 periods within 1% |
| Returns recalculated a second way, from the provider's adjusted price | 382 of 392 within 0.2 points. Nine of the rest hold a corrected dividend, one differs by how dividends are reinvested |
| 50 random trades printed and read (days, prices, dividends, 20 sessions held) | No error found |
| Automated tests | 58 pass |

- **The 10 periods that differ:** Tata Motors 5, cause not established; Infosys 3, low prices printed against the wrong year in one report; Wipro 2, the low for fiscal 2011, cause not established.
- **Wipro before April 2013** is stored about 11% below the reported price, by a constant factor. This fits the 2013 split-off of its consumer business and does not change returns. The comparison above allows for it.
- **After 2018** the annual reports stopped printing these ranges, so later prices have only the internal checks.
- Exchange-rate tables picked up by mistake were left out of the comparison by hand.

## Dividends corrected

The provider's adjusted price held 21 wrong dividend entries: repeats, or amounts several times too large. All are listed with the reason in `config/us_prices.yaml`. Nine results were affected, by up to 7 percentage points:

- Infosys Sep 2014: 6.7%, not 13.7%
- Wipro Dec 2022: 2.3%, not 7.4%

Small gaps remain, at most about 0.2% of the price: a few very small dividends are missing, and some amounts are after bank fees or tax. One Dr Reddy's payment (June 2011, $0.64, bonus debentures) is kept but its date is uncertain.

## Step 1b gate

| Requirement | Status |
|---|---|
| 50 random events pass a hand check | Met. Read by Claude, nobody else |
| Member lists match official records | **Partly.** Secondary sources only, because NSE forbids downloading |
| Missing data reported by year | Met |
| Returns adjusted for splits, bonuses, dividends | Met |
| Hidden period stored separately | Met. Hidden prices have not been downloaded |

## What this dataset can and cannot show

- It tests seven large Indian companies through their US shares, not trading on NSE.
- 392 results across seven companies is small. Results on nearby dates move together, so the real amount of evidence is less than 392.
- The final hidden test has 16 results. It can expose a failure, but cannot prove a profit.
- No sector comparison is possible yet: no matching US-listed fund for each Indian sector was found.

Price data is for private use only and must stay out of any public repository. It sits in `data/`, which git ignores.

## Sources rejected

| Source | Reason |
|---|---|
| NSE, BSE, Yahoo | Terms forbid automated downloading |
| EODHD for NSE shares | Not covered through Firecrawl; its own free plan has 1 year |
| Twelve Data, Tiingo free plans | Do not list Indian shares |
| Alpha Vantage free plan | Last 100 days only |
| Upstox | Needs an account (declined) |
| Kaggle files | The right to share exchange data is doubtful |
