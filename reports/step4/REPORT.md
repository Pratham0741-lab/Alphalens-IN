# Step 4: can the numbers be read from scanned pages?

**Result: the test was not passed.** 96.6% of the numbers were right; the bar was 98%. The second half of the test, holding back every number that fails a check, was passed.

Steps 5 to 7 do not use this reader. The dataset (392 results) is unchanged.

## The test

70 results tables from our SEC filings, 10 per company, picked at random and turned into scanned-looking pages: tilted, blurred, grainy, unevenly lit, saved as images only. 124 pages, 530 numbers.

| | Numbers | Share |
|---|---|---|
| Right | 512 of 530 | **96.6%** (needed 98%) |
| Accepted for use | 492 of 530 | 92.8% |
| Wrong among those accepted | 2 of 492 | 0.4% |
| Wrong or missing, and held back | 16 | |
| Right, but held back to be safe | 22 | |

| Company | Right | Company | Right |
|---|---|---|---|
| HDFC Bank | 80 of 80 | Tata Motors | 78 of 80 |
| ICICI Bank | 80 of 80 | Dr Reddy's | 72 of 80 |
| Vedanta (with Sterlite) | 60 of 60 | Infosys | 64 of 72 |
| Wipro | 78 of 78 | | |

## Every mistake

No digit was misread in any of these. All 18 come from 3 of the 70 tables, where the reader misunderstood the layout.

| Table | Numbers | What happened | Used? |
|---|---|---|---|
| Infosys, Dec 2014 | 8 missing | Column dates stood so close that four were read as one word, so the table was refused | No |
| Dr Reddy's, Mar 2012 | 8 missing | The quarter's name was also in the title, so both columns got the same date and the table was refused | No |
| Tata Motors, Mar 2012 | 2 wrong | The sales label was cut short, so it took sales after excise duty instead of before | **Yes** |

The Tata case shows a limit of the checks. Both sales figures are really printed and both fit the sums, so adding up cannot tell which one was asked for.

## How numbers are checked

A number is used only if both readings of the page agree, it is printed in a normal way (commas and decimals in the right places), and a sum on the page confirms it exactly: income minus expenses gives profit before tax, and that minus tax gives net profit.

To test this, one wrong digit at a time was planted, the same in both readings. In the test pages 395 planted mistakes changed a number the reader gave, and **all 395 were caught**. Another 97 did not change what it gave, for example when the number is printed twice.

## How it was kept fair

- The reader was built on 42 other tables (320 numbers, all right in the end). None of them is in the test.
- It was frozen before any test page was scored, and the test was scored once (`frozen.json`, `test_runs.jsonl`). An earlier freeze was replaced, also before scoring, because planted mistakes on practice pages showed the sum check was too forgiving.
- The three causes above look easy to fix. That was **not** done, because the score on the same pages would no longer mean anything.

## What to keep in mind

- **These are imitation scans** of clean tables. Real scans can have stamps, folds, handwriting or worse print. Expect lower scores there.
- **The practice tables come from the same seven companies.** Other companies' layouts would probably do worse.
- **The mistakes come in whole tables.** With only 3 failing tables out of 70, the true rate could easily be a few points better or worse.
- **The answers come from the filing's own text, found with the same rules for line names** that the reader uses. A line both misname in the same way would not show up as a mistake.
- **The answer key needed one repair**, before scoring: in 5 Wipro tables (4 in the test) a note number had been taken for an amount. The dataset had these right. After the repair, 520 of the 530 answers match the dataset; the other 10 are Wipro numbers where the dataset used a different table for the same quarter.

## Cost

Reading the 124 pages twice took 171 seconds on the laptop's graphics chip and used at most 4.3 GB of its memory (limit: 6 GB). Nothing was sent anywhere. 125 automated tests pass. The hidden period was not touched, and no trading experiment was run, so the count stays at 4.
