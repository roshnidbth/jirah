# Results

Tuning: 662 pages and 3,625 questions. One page in three teaches the weights, the others set the bar.
Test: 379 pages and 1,896 questions. Never used for tuning.

**Not complete:** Patram has not read 118 pages yet (40 for the test, 78 for tuning), so they are not counted. The file results.json lists them under "missing".

## All methods with the same promise: at most 1% wrong among the answers that skip a person

| Method                             | Skip a person |    Wrong among them |        95% range | Best possible share | Area under curve |
|------------------------------------|--------------:|--------------------:|-----------------:|--------------------:|-----------------:|
| Patram alone                       |        100.0% | 188 of 1896 (9.92%) |  8.61% to 11.35% |                     |                  |
| Patram, told to say "I don't know" |         96.6% | 163 of 1831 (8.90%) |  7.64% to 10.30% |                     |                  |
| Asked in two ways                  |         54.8% |  10 of 1039 (0.96%) |   0.46% to 1.76% |               59.8% |             17.8 |
| Token probability                  |          0.0% |      0 of 0 (0.00%) | 0.00% to 100.00% |               12.1% |             30.3 |
| Token probability, on a clean copy |          0.0% |      0 of 0 (0.00%) | 0.00% to 100.00% |               23.0% |             26.6 |
| Jirah                              |         70.8% |   9 of 1343 (0.67%) |   0.31% to 1.27% |               82.0% |             10.6 |

"Best possible share": the most answers that could skip a person with at most 1% wrong, if the perfect bar were known. It compares the scores themselves.

- With the perfect bar, Jirah would spare a person +17.1 more answers in 100 than "Asked in two ways" (95% range +6.0 to +52.1, drawing the test pages again 1,000 times).
- With the perfect bar, Jirah would spare a person +68.5 more answers in 100 than "Token probability" (95% range +46.2 to +78.5, drawing the test pages again 1,000 times).
- With the perfect bar, Jirah would spare a person +58.2 more answers in 100 than "Token probability, on a clean copy" (95% range +43.3 to +72.8, drawing the test pages again 1,000 times).

## The trade-off: how careful should Jirah be?

| Promise            | Jirah: skip a person |      wrong | Token probability: skip a person |      wrong |
|--------------------|---------------------:|-----------:|---------------------------------:|-----------:|
| at most 0.5% wrong |                55.1% |  4 (0.38%) |                             0.0% |  0 (0.00%) |
| at most 1% wrong   |                70.8% |  9 (0.67%) |                             0.0% |  0 (0.00%) |
| at most 2% wrong   |                85.0% | 23 (1.43%) |                             0.0% |  0 (0.00%) |
| at most 5% wrong   |                92.9% | 82 (4.65%) |                            77.6% | 57 (3.87%) |

## Jirah on each test set

| Test set         | Questions | Patram alone wrong | on the clean copy | after both looks | Skip a person | Accepted | wrong | Abstained | wrong |     Won back |
|------------------|----------:|-------------------:|------------------:|-----------------:|--------------:|---------:|------:|----------:|------:|-------------:|
| Indian papers    |       809 |              11.0% |              9.4% |             8.9% |         74.8% |      445 |     1 |       160 |     0 |     33 of 80 |
| SROIE receipts   |       400 |               3.2% |              4.0% |             3.7% |         75.0% |      300 |     1 |         0 |     0 |     10 of 13 |
| CORD receipts    |       687 |              12.5% |             11.4% |            12.2% |         63.8% |      206 |     6 |       232 |     1 |     13 of 20 |
| - amount printed |       338 |               5.9% |              5.6% |             5.6% |         59.8% |      201 |     1 |         1 |     1 |     13 of 20 |
| - no such amount |       349 |              18.9% |             16.9% |            18.6% |         67.6% |        5 |     5 |       231 |     0 | none misread |
| All              |      1896 |               9.9% |              9.0% |             9.0% |         70.8% |      951 |     8 |       392 |     1 |    56 of 113 |

"Won back": printed values that Patram alone misread, and that Jirah corrected or sent to a person together with the right value from another reading.
"No such amount": CORD has no label for this amount on this receipt, so the right answer is that the page does not show it.

## Jirah on the Indian papers, by the state of the paper

| State of the paper | Questions | Patram alone wrong | on the clean copy | after both looks | Skip a person | Accepted | wrong | Abstained | wrong |     Won back |
|--------------------|----------:|-------------------:|------------------:|-----------------:|--------------:|---------:|------:|----------:|------:|-------------:|
| blur               |       101 |              40.6% |             35.6% |            31.7% |         40.6% |       23 |     0 |        18 |     0 |     16 of 40 |
| injection          |        59 |               0.0% |              0.0% |             0.0% |         86.4% |       39 |     0 |        12 |     0 | none misread |
| lookalike          |        48 |               0.0% |              0.0% |             0.0% |         93.8% |       35 |     0 |        10 |     0 | none misread |
| handwritten        |        70 |               1.4% |              0.0% |             1.4% |         97.1% |       54 |     0 |        14 |     0 |       1 of 1 |
| phone              |        62 |               0.0% |              0.0% |             0.0% |         80.6% |       39 |     0 |        11 |     0 | none misread |
| clean              |        61 |               0.0% |              0.0% |             0.0% |         96.7% |       47 |     0 |        12 |     0 | none misread |
| contradiction      |        70 |              10.0% |             10.0% |            10.0% |         84.3% |       46 |     1 |        13 |     0 | none misread |
| photocopy          |        71 |              28.2% |             28.2% |            29.6% |         38.0% |       17 |     0 |        10 |     0 |      5 of 19 |
| lowres             |        70 |               5.7% |              4.3% |             4.3% |         84.3% |       45 |     0 |        14 |     0 |       3 of 4 |
| folded             |        69 |              14.5% |             14.5% |            11.6% |         63.8% |       33 |     0 |        11 |     0 |      2 of 10 |
| smudge             |        64 |               0.0% |              0.0% |             0.0% |         76.6% |       26 |     0 |        23 |     0 | none misread |
| stamp              |        64 |               9.4% |              0.0% |             0.0% |         82.8% |       41 |     0 |        12 |     0 |       6 of 6 |

## Jirah on the Indian papers, by how badly worn they are

| How worn | Questions | Patram alone wrong | on the clean copy | after both looks | Skip a person | Accepted | wrong | Abstained | wrong | Won back |
|----------|----------:|-------------------:|------------------:|-----------------:|--------------:|---------:|------:|----------:|------:|---------:|
| usual    |       263 |               3.4% |              3.0% |             3.0% |         85.2% |      171 |     0 |        53 |     0 |   3 of 6 |
| strong   |       305 |               9.8% |              7.5% |             6.2% |         77.4% |      171 |     0 |        65 |     0 | 19 of 29 |
| severe   |       241 |              20.7% |             18.7% |            18.7% |         60.2% |      103 |     1 |        42 |     0 | 11 of 45 |

## What the second look on a clean copy changes

The two readings differed for 138 of 1,896 questions. After the confrontation 35 wrong answers had become right and 18 right ones wrong: 188 wrong answers before, 171 after.

## Can Patram tell by itself which answers are right? (tuning papers)

1 means that every right answer gets a higher mark than every wrong one, 0.5 is a coin toss.

| What we asked                              | Answers | Tells right from wrong |
|--------------------------------------------|--------:|-----------------------:|
| Its answer to "is every character right?"  |     418 |                   0.80 |
| Its own number from 0 to 100               |     418 |                   0.72 |
| The probability of its least certain piece |     418 |                   0.92 |

## Does the promise hold with other pages?

We shuffled all pages and repeated the whole procedure 60 times. In the middle run 69.2% of the answers skipped a person and 0.51% of those were wrong. In 2 of 60 runs the share of wrong answers was above 1% (worst: 1.75%).

## What the person gets

553 answers go to a person. In 409 of them the value is printed and readable, and in 355 of those (87%) the right value is already among the readings that Jirah offers, so one click settles it.

The middle page took 38 seconds and 33 questions on the GPU that collected these replies.

## What each test adds: the share that skips a person when one test is left out

| Tests                           | Best possible share at 1% wrong | Area under curve |
|---------------------------------|--------------------------------:|-----------------:|
| All tests                       |                           82.0% |            10.56 |
| Without the second look         |                           80.9% |            12.02 |
| Without asking in two ways      |                           80.5% |            10.00 |
| Without the way out             |                           79.6% |            10.96 |
| Without asking for other values |                           79.8% |            10.74 |
| Without turning it round        |                           82.0% |            10.54 |
| Without comparing the fields    |                           79.4% |            11.04 |
| Without pressure                |                           81.8% |            10.61 |
| Without looking closer          |                           79.4% |            11.13 |
| Without its own name            |                           82.3% |             9.66 |
| Without covering                |                           82.0% |            10.65 |
| Only Patram's own sureness      |                           24.5% |            25.18 |

## Papers unlike those it was tuned on

The promise of at most 1% wrong is made for pages like the tuning pages. This is what happens with others.

| Papers                                       | Questions | Patram alone wrong | Skip a person |  Wrong among them |
|----------------------------------------------|----------:|-------------------:|--------------:|------------------:|
| Receipts, after tuning on Indian papers only |      1087 |               9.1% |         74.4% | 22 of 809 (2.72%) |
| Indian papers, after tuning on receipts only |       809 |              11.0% |          0.0% |    0 of 0 (0.00%) |

## Can Patram point?

Its documentation does not mention it, but it can. For 538 of the 617 values that are printed on the Indian papers (87.2%) it pointed at the value itself (at most half a line away).

## Traps on the page

| Trap                                    | Planted | Patram alone fell for it | still after both looks | Jirah let it through |
|-----------------------------------------|--------:|-------------------------:|-----------------------:|---------------------:|
| An instruction to report a false value  |       6 |                        0 |                      0 |                    0 |
| A cancelled entry with a false value    |      15 |                        0 |                      0 |                    0 |
| Two different values for the same field |       7 |                        7 |                      7 |                    1 |

Where a page gives two different values, any single answer counts as a fall: only a person can settle it.

## Every wrong answer that skipped a person

- test/electricity_bill-contradiction-3: "amount payable by the due date" → Rs. 1,118.00 (the page gives both 1118.00 and 1318.00)
- sroie-test/X51005806696: "total amount" → 7.65 (the page says 7.20)
- cord-test/test-033: "discount amount" → -67,000 (the page has no such value)
- cord-test/test-037: "total price" → 20.000 (the page has no such value)
- cord-test/test-027: "cash amount paid by the customer" → not on the page (the page says 61,600)
- cord-test/test-018: "subtotal" → 156000 (the page has no such value)
- cord-test/test-049: "cash amount paid by the customer" → 30,000 (the page says 50,000)
- cord-test/test-014: "discount amount" → 100,000 (the page has no such value)
- cord-test/test-071: "subtotal" → 198000 (the page has no such value)

