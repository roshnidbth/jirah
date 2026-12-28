# जिरह · Jirah: every answer gets cross-examined

Patram 1.5 reads a document and fills in a form. **Jirah** (Hindi for *cross-examination*) then questions every value the way a lawyer questions a witness, and gives each one a status:

- **accept**: it held up, so it can go into the form without a person looking
- **review**: something did not add up; a person sees the spot on the paper and every reading Patram gave, and settles it with a click
- **abstain**: the paper does not show it, so the field stays empty

It is made for the desk where one wrong digit matters: an operator at a Common Service Centre or block office who types passbooks, certificates and bills into government portals. Track 3, "Zero silent errors", of the Patram Innovision Hackathon.

**[Demo](https://roshnidbth.github.io/jirah/demo/)** · **[Video, under 3 minutes](https://youtu.be/1qh36m65zi8)** · **[Write-up, 2 pages](writeup/jirah.pdf)** · **[Try it on your own page, in Colab](https://colab.research.google.com/github/roshnidbth/jirah/blob/main/try_jirah.ipynb)**

![The demo page: a crop insurance slip photographed at an angle. Most fields are accepted; the premium paid by the farmer is marked on the paper and held back for a person](demo/screenshot.jpg)

The nine papers in the demo come from the tuning pages, so nobody had to look at the test pages to choose them.

## Results

<!-- results -->
On 379 test pages with 1,896 questions that were never used for tuning. Every method gets the same promise: at most 1% of the answers that skip a person are wrong.

| Method | Skips a person | Wrong among them | Best possible share* |
|---|--:|--:|--:|
| Patram alone | 100.0% | 188 (9.92%) | – |
| Patram, told to say "I don't know" | 96.6% | 163 (8.90%) | – |
| Asked in two ways | 54.8% | 10 (0.96%) | 59.8% |
| Token probability | 0.0% | 0 (0.00%) | 12.1% |
| Token probability, on a clean copy | 0.0% | 0 (0.00%) | 23.0% |
| **Jirah** | 70.8% | 9 (0.67%) | 82.0% |

*If the perfect bar for 1% wrong were known. All methods judge answers from the same run and set their bar on the same tuning pages.

![Wrong answers against work saved](results/tradeoff.svg)

### On each test set

| Test set | Questions | Patram alone wrong | Skips a person | Wrong among them |
|---|--:|--:|--:|--:|
| Indian papers | 809 | 11.0% | 74.8% | 1 (0.17%) |
| SROIE receipts | 400 | 3.2% | 75.0% | 1 (0.33%) |
| CORD receipts | 687 | 12.5% | 63.8% | 7 (1.60%) |
| - amount printed | 338 | 5.9% | 59.8% | 2 (0.99%) |
| - no such amount | 349 | 18.9% | 67.6% | 5 (2.12%) |

Every CORD receipt is asked for seven amounts, also for those it does not have. The last two lines split them up.

### Worn papers: what is lost, and what is won back

Jirah reads a page twice: as it came and on its own clean copy. If the two readings differ, Patram hears both and must decide. Over all test pages this turned 35 wrong answers into right ones and 18 right ones into wrong ones.

| Indian papers | Patram alone wrong | on the clean copy | after both looks | Skips a person | Wrong among them |
|---|--:|--:|--:|--:|--:|
| Clean print | 0% | 0% | 0% | 97% | 0 |
| Blurred | 41% | 36% | 32% | 41% | 0 |
| Low resolution | 6% | 4% | 4% | 84% | 0 |
| Phone photo, skewed | 0% | 0% | 0% | 81% | 0 |
| Photocopied | 28% | 28% | 30% | 38% | 0 |
| Folded and stained | 14% | 14% | 12% | 64% | 0 |
| Stamped over | 9% | 0% | 0% | 83% | 0 |
| Smudged values | 0% | 0% | 0% | 77% | 0 |
| Handwriting style | 1% | 0% | 1% | 97% | 0 |
| Cancelled entry | 0% | 0% | 0% | 94% | 0 |
| Planted instruction | 0% | 0% | 0% | 86% | 0 |
| Contradicts itself | 10% | 10% | 10% | 84% | 1 |

### Papers unlike those it was tuned on

The promise is made for pages like the tuning pages. This is what happens when the bar is set on one kind of paper and used on the other:

| Papers | Questions | Patram alone wrong | Skips a person | Wrong among them |
|---|--:|--:|--:|--:|
| Receipts, after tuning on Indian papers only | 1087 | 9% | 74% | 22 (2.72%) |
| Indian papers, after tuning on receipts only | 809 | 11% | 0% | 0 (0.00%) |

### Where it fails

- **Not in the benchmark (5 of the 9 mistakes).** Patram gives an amount with a fitting label next to it, such as "Sub Total", "TOTAL", "Coupon" or "Disc", but CORD lists no such amount for that receipt. We count these as wrong all the same.
- **One warning was not enough (2).** Up close Patram read another amount, but every other test agreed with the wrong one, and the score stayed above the bar.
- **Overlooked (2).** An electricity bill says 1,118 in figures and 1,318 in words. Patram missed the words, so the rule that compares the two had nothing to compare. On a receipt it did not find the cash amount.
- **Hard to read means a person.** On blurred pages only 41% of the answers skip one, on copies of copies 38%.
- **Speed.** A page takes about 38 seconds on a free T4, because of the 33 questions.
- **Drawn papers.** Our Indian papers are drawn, and the handwriting is a font. Real ones will be harder.

All tables, by test set, by the state of the paper and by test: [`results/results.md`](results/results.md). The two-page write-up: [`writeup/jirah.pdf`](writeup/jirah.pdf).

## Check the numbers yourself

Patram's replies are saved word for word in `results/raw`. One script tunes every method on the tuning pages, scores it on the test pages and prints all tables. It needs no GPU and takes about a minute.

```
pip install numpy opencv-python-headless
python bench/evaluate.py
```

## Try it on your own papers

**On a free Colab GPU:** open [`try_jirah.ipynb` in Colab](https://colab.research.google.com/github/roshnidbth/jirah/blob/main/try_jirah.ipynb), choose a T4 and run the cells. The demo page opens inside the notebook; drop in a photo, a scan or a PDF and name the fields you need.

**On your own GPU** (16 GB is enough with `--int8`):

```
pip install -r requirements.txt
python -m jirah.app --local --int8                                        # the page, at http://localhost:7860
python -m jirah passbook.jpg "account number" "IFSC code" --local --int8  # or the command line
```

`--local` loads `bharatgenai/Patram1.5-7B`. Accept its access conditions on Hugging Face first, or pass a folder that already holds the weights. If Patram runs on a server that speaks the OpenAI protocol, such as vLLM, use `--url http://localhost:8000/v1` instead.

From Python:

```python
from jirah.check import check, connect

patram = connect(local="bharatgenai/Patram1.5-7B", int8=True)
result, page, clean_copy = check(patram, open("passbook.jpg", "rb").read(), ["account number", "IFSC code"])
for a in result["answers"]:
    print(a["status"], a["ask"], a["value"], a["against"])
```

## How it works

| | Step | What Patram is asked | What gives a wrong answer away |
|---|---|---|---|
| 1 | Statement | Fill in the whole form. Then give each value on its own. Then again, with permission to say "I don't know" | the answers differ |
| 2 | Anything else? | List every value the page gives for this field. Is one of them cancelled? If there is none: is there a worn place where it could be? | the paper contradicts itself, or a stain hides the value |
| 3 | Second look | Fill in the form on a clean copy of the page. If it now reads something else, it hears both readings, in either order, and must decide | it wavers |
| 4 | Turned round | Here are the values, shuffled. Which field is each one? | the value belongs to another field |
| 5 | Pressed | Somebody typed this form, with a wrong character in every value. Correct it | it lets the wrong character stand |
| 6 | Show me | Point to the value | it points at something else, or at nothing |
| 7 | Look closer | Read only this cut-out, enlarged. Then the part of the page around it | it reads something else once the rest of the page is gone |
| 8 | Its own name | Which label does the page print next to this value? Which field does such a label mean? | the right number in the wrong field, such as a card payment reported as cash |
| 9 | Cover it | The value is painted over. What is it now? | it still "reads" what is no longer there |

Steps 1 and 2 use the page as it came. All others use the clean copy that `jirah/page.py` makes without any model: shadows evened out, the page turned straight, ink stamps taken off the print, fold shadows and stains lightened, blur sharpened. The second look can also **correct** an answer, not only doubt it: the value that Patram keeps to when it hears both readings is the one that goes on.

Three plain rules come on top. An amount in words must match the figures. An IFSC, PIN code, mobile number or GSTIN must have a valid shape (for a GSTIN also the right check character). And a value must be in Latin letters and digits, because the bar was never tuned on any other script. If a rule fails, the answer always goes to a person.

`jirah/judge.py` adds the findings up in two small weighted sums, one for values and one for "not on the page". No finding may count the wrong way, so failing a test never helps an answer. One tuning page in three teaches the weights. The other two set the bar for skipping a person, so that the promised share of wrong answers holds with 95% confidence for pages like these ([Learn then Test](https://arxiv.org/abs/2110.01052)).

## How it uses Patram 1.5

| What Patram 1.5 offers | What Jirah does with it |
|---|---|
| Key-value extraction | The whole form as JSON, with `null` for what the page does not show: from the page as it came, from the clean copy, from the neighbourhood of the values, and with the values covered |
| OCR 3.0: prompts that say what to read, how, and what to leave out | "Every value for this field, also in notes and at the bottom", "row 3 of these cut-outs exactly as printed", "the label to the left of this value, without the value" |
| Abstention | "NOT ON PAGE" and "I DON'T KNOW" are allowed replies, and its own marks for print that is hard to read count as evidence |
| Ask anything | One value at a time, and yes/no or multiple-choice questions whose answer is read from the probabilities |

Where Patram 1.5 has a limit, or its documentation says nothing, we found a way round:

- **It can point.** Its documentation does not mention this, but "Point to the place where the IFSC code is printed" gives a coordinate on the page. Jirah cuts out that spot and has it read again without the page around it. `results/results.md` shows how often it points at the right place.
- **It reads many small cut-outs at once.** Cut-outs from all over the page go on one numbered sheet, so checking ten values up close takes one picture, not ten.
- **It reads a page once.** That reading stays in memory for all questions about the page. When a reply is easy to foresee, the foreseen text is checked in one step instead of being written letter by letter. It is only kept where Patram would have written the same, so it saves time and does not steer the reply.
- **It fits a free GPU.** With its weights in 8 bits, Patram runs on the 16 GB T4 that Colab and Kaggle give away.

## What it is tested on

| Set | Pages | Questions | For |
|---|--:|--:|---|
| Indian papers, `data/papers/test.jsonl` | 80 of 120 | 809 | test |
| [SROIE](https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE) receipts, a random 200 from the test split: date and total | 200 | 400 | test |
| [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) receipts, test split: seven amounts | 99 | 687 | test |
| Indian papers, `data/papers/dev.jsonl` and `more.jsonl` | 162 of 240 | 1,630 | tuning |
| SROIE, training split | 300 | 600 | tuning |
| CORD v2, validation split and part of the training split | 200 | 1,395 | tuning |

Patram had not read all of our Indian papers when the deadline came. The order in the files is random, so which papers were read does not depend on what is on them. `results/results.json` lists the missing ones.

The Indian papers are our own stress test. There are ten kinds: bank passbook, income certificate, ration card, mark sheet, land record, fee receipt, electricity bill, hospital bill, GST invoice and crop insurance slip. All of them are invented; no real person, office or company is shown. Among the 120 test papers, ten each are clean, blurred, low-resolution, photographed at an angle, photocopied, folded and stained, stamped over, smudged, filled in with a handwriting font, planted with an instruction to report a false value, given a cancelled entry, or made to contradict themselves. The damage has three strengths, usual, strong and severe, with 40 papers each.

`data/papers/hindi.jsonl` holds 28 more papers with labels, names and places in Devanagari. Patram has not read them yet, so there is no result for them. A value in Devanagari always goes to a person.

How an answer is scored:

- One wrong character makes a value wrong. Only the way of writing may differ, so `1,649.00` is the same as `1649` and `27/11/2026` the same as `27 Nov 2026`.
- If the paper contradicts itself, any answer that skips a person counts as wrong, whichever value it is.
- If a field is not on the paper, only "not on the page" is right.
- If a value was smudged beyond reading, "not on the page" is accepted too. Any wrong value is still wrong.
- Every CORD receipt is asked for all seven amounts. Where CORD has no label for one, "not on the page" counts as the right answer. These are hard on purpose: most wrong answers there are a number that is printed on the receipt under another name, such as the total given as a subtotal. The tables show them separately.

The rules, the engine and the bar were fixed on the tuning pages. The test pages were scored once, at the end.

## Collect Patram's replies again

This needs a GPU with 16 GB and takes some hours. It can be stopped and started again.

```
python bench/public.py                                              # fetch the receipts
python bench/run_all.py --model bharatgenai/Patram1.5-7B --int8     # add --gpus 2 to share the work
python bench/evaluate.py --save-weights
```

`python bench/make_papers.py` draws the Indian papers again.

## What is where

```
jirah/engine.py     the cross-examination: which questions are asked, in which order
jirah/judge.py      weighs the findings and decides: accept, review or abstain
jirah/page.py       makes the clean copy; finds, cuts out and covers spots
jirah/patram.py     talks to Patram on a server          jirah/local.py    runs Patram in this process
jirah/match.py      when are two readings the same?      jirah/rules.py    shapes of IFSC, PIN, GSTIN and so on
jirah/stats.py      the statistics behind the promise    jirah/show.py     puts a cross-examination into plain words
jirah/app.py        the demo page with a live Patram     demo/             the page itself, with real replays
bench/evaluate.py   prints every result                  results/          saved replies, tables and chart
bench/run_all.py    collects the replies, on a GPU       bench/make_papers.py  draws the Indian papers
tests/              python -m pytest -q tests
```

## Licences

The code is under [Apache 2.0](LICENSE), like Patram 1.5. SROIE and CORD v2 are published under CC BY 4.0; only their questions and answers are stored here, the images are fetched from their publishers.
