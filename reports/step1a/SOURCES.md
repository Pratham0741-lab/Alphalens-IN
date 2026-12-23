# Step 1a: data sources and terms (22 Dec 2026)

No project data was downloaded. This is a plain reading of published terms, not legal advice.

## Not usable for automated collection

| Source | What its terms say | Link |
|---|---|---|
| NSE | Bans automated collection, and use of its data for "virtual trading or simulation" | https://www.nseindia.in/static/nse-terms-of-use |
| BSE | Bans automated collection without written consent. One section allows personal or educational downloads, another bans copying or aggregating | https://beta.bseindia.com/static/about/website_policy.html |
| Nifty Indices (total return data, index lists) | Bans automated collection without written consent, and copying or aggregating | https://www.niftyindices.com/terms-of-use |
| Yahoo Finance / yfinance | Bans automated collection without permission | https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html |
| AMFI (fund values) | Personal use only; bans storing a significant portion | https://www.amfiindia.com/terms-of-use |

`nsepython` and third-party scrapers read the same exchange sites, so they do not solve this.

## Usable

| Source | Gives | History | Terms | Gaps |
|---|---|---|---|---|
| Upstox API | Daily prices; quarterly income statements; corporate actions | Daily prices from Jan 2000 | Private storage, backtesting and ML research allowed. No sharing or showing to others | Needs an Upstox account. No announcement times in the documented income statement. Untested: depth of quarterly history, restated or original numbers, delisted stocks, price adjustment |
| US SEC (EDGAR) | Results filings with exact acceptance times | Infosys 1999+, Wipro and ICICI Bank 2000+, Dr Reddy's 2001+, HDFC Bank 2002+. Tata Motors 2002 to Jan 2024, Vedanta 2007 to Nov 2022 | Public information, may be copied. Automated access allowed up to 10 requests/s | Only these 7 checked. Document downloads were refused without a contact email. Lag behind the Indian release not measured |
| Nifty 50 weights dataset | Nifty 50 members by date, including removed ones | Jan 2008 to Sep 2025 (last update seen) | CC BY-NC-SA 4.0 | Nifty 50 only. Built by an individual from Nifty Indices reports |
| MiMIC | Call transcripts, slides, result dates | Jan 2019 to Nov 2024, 133 companies, 1,042 events | CC BY-NC-SA 4.0 | Dates without times. Companies picked from Nov 2024 index lists, so it has survivorship bias. Collected from Screener.in |

Links: https://upstox.com/developer/api-documentation/api-usage-policy/ , https://www.sec.gov/about/privacy-information , https://huggingface.co/datasets/AMP4010/Historical_Nifty_50_Constituent_Weights_20Y , https://huggingface.co/datasets/sohomghosh/MiMIC_Multi-Modal_Indian_Earnings_Calls_Dataset

A dataset's licence covers what its author can license. It may not settle the original site's rights.

## Considered and left out
- IEEE DataPort Indian transcripts (2015-2025): page says a subscription is required.
- Kaggle and Hugging Face price files: licence labels are set by uploaders, and some cite NSE or Yahoo as the source. Upstox is cleaner.
- Company websites: terms differ by company. Infosys and TCS grant limited access rights. Not checked for all.

## Not found with clear permission
- Past Nifty 200 member lists.
- Total return indices. By the agreed rule, compare price returns with price returns.
- Exact announcement times for companies beyond the SEC group.
