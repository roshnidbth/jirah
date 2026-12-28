"""Build the two-page write-up and the results part of the README: python writeup/build.py

Every number comes from results/results.json, also those inside the sentences of notes.json, so the text cannot drift away from what the
evaluation prints.
"""

import argparse
import base64
import html
import json
import pathlib
import re
import sys

import cv2

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from chart import tradeoff
from jirah import page as P, show

ALONE = 'Patram, told to say "I don\'t know"'
SHORT = {
    "Jirah": "jirah",
    "Asked in two ways": "twice",
    "Token probability": "token",
    "Token probability, on a clean copy": "copy",
    ALONE: "idk",
}
BEYOND = {
    "Papers in Hindi": "hindi",
    "- figures, dates and codes": "hindi_figures",
    "- names and places in Hindi": "hindi_names",
    "- not on the paper": "hindi_absent",
    "Receipts, after tuning on Indian papers only": "receipts_far",
    "Indian papers, after tuning on receipts only": "papers_far",
}
STATES = {
    "clean": "Clean print",
    "blur": "Blurred",
    "lowres": "Low resolution",
    "phone": "Phone photo, skewed",
    "photocopy": "Photocopied",
    "folded": "Folded and stained",
    "stamp": "Stamped over",
    "smudge": "Smudged values",
    "handwritten": "Handwriting style",
    "lookalike": "Cancelled entry",
    "injection": "Planted instruction",
    "contradiction": "Contradicts itself",
}
TESTS = [
    (
        "Statement",
        "Fill in the whole form. Then give each value on its own. Then again, with permission to say “I don’t know”.",
        "the answers differ",
    ),
    (
        "Anything else?",
        "List every value the page gives for this field. Is one cancelled? If none: is there a worn place where it could be?",
        "the paper contradicts itself, or a stain hides the value",
    ),
    (
        "Second look",
        "Here is a clean copy of the page: straight, evenly lit, sharper. If it now reads something else, it hears both readings and must decide.",
        "it wavers",
    ),
    ("Turned round", "Here are the values, shuffled. Which field is each one?", "the value belongs to another field"),
    (
        "Pressed",
        "Somebody typed this form, with a wrong character in every value. Correct it.",
        "it lets the wrong character stand",
    ),
    ("Show me", "Point to the value.", "it points elsewhere, or at nothing"),
    (
        "Look closer",
        "Read only this cut-out, enlarged. Then the part of the page around it.",
        "up close it reads something else",
    ),
    (
        "Its own name",
        "Which label does the page print next to this value? Which field does such a label mean?",
        "the right number in the wrong field",
    ),
    ("Cover it", "The value is painted over. What is it now?", "it still “reads” what is no longer there"),
]


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def numbers(R):
    """All numbers that a sentence in notes.json may use, by name."""
    review, again, second = R["review"], R["again"], R["second"]
    v = dict(
        pages=f"{R['pages']:,}",
        questions=f"{R['questions']:,}",
        tuning_pages=R["tuning"]["pages"],
        tuning_questions=f"{R['tuning']['questions']:,}",
        risk=pct(R["risk"], 0),
        patram_wrong=pct(R["patram_wrong"] / R["questions"]),
        patram_wrong_n=R["patram_wrong"],
        review=f"{review['all']:,}",
        printed=f"{review['printed']:,}",
        offered=pct(review["offered"] / max(1, review["printed"]), 0),
        misread=review["misread"],
        back=review["back"],
        back_share=pct(review["back"] / max(1, review["misread"]), 0),
        runs=again["times"],
        above=again["above"],
        worst=pct(again["worst"], 2),
        differed=second["differed"],
        corrected=second["corrected"],
        broken=second["broken"],
        final_wrong_n=second["final_wrong"],
        final_wrong=pct(second["final_wrong"] / R["questions"]),
        papers_n=120 - sum(x.startswith("test/") for x in R.get("missing", [])),  # our own test papers that were read
    )
    for m in R["methods"]:
        if k := SHORT.get(m["method"]):
            v |= {f"{k}_auto": pct(m["automatic"]), f"{k}_auto0": pct(m["automatic"], 0), f"{k}_wrong": m["wrong"]}
            v |= {f"{k}_error": pct(m["error"], 2), f"{k}_error1": pct(m["error"]), f"{k}_best": pct(m.get("best", 0))}
    for name, ends in R["gain"].items():
        v |= {f"gain_{SHORT[name]}{end}": f"{100 * x:.1f}" for end, x in zip(("_low", "", "_high"), ends)}
    for p in R["promises"]:
        v |= {
            f"at_{1000 * p['promise']:.0f}": pct(p["jirah"]["automatic"], 0),
            f"at_{1000 * p['promise']:.0f}_wrong": pct(p["jirah"]["error"], 2),
        }
    for x in [*R.get("State of the paper", []), *R.get("How worn", []), *R["Test set"]]:
        k = re.sub(r"\W+", "_", x["method"].lower()).strip("_")
        v |= {
            f"{k}_alone": pct(x["patram_wrong"], 0),
            f"{k}_copy": pct(x["copy_wrong"], 0),
            f"{k}_final": pct(x["final_wrong"], 0),
        }
        v |= {f"{k}_auto": pct(x["automatic"], 0), f"{k}_wrong": x["wrong"]}
    for x in R.get("beyond", []):
        k = BEYOND[x["method"]]
        v |= {
            f"{k}_n": f"{x['questions']:,}",
            f"{k}_alone": pct(x["patram_wrong"], 0),
            f"{k}_auto": pct(x["automatic"], 0),
        }
        v |= {f"{k}_wrong": x["wrong"], f"{k}_error": pct(x["error"], 2)}
    v |= {f"script_{k}": x for k, x in R.get("script", {}).items()}
    if steps := R.get("ablation"):  # what is lost, in answers of 100, when one test is left out
        whole = steps[0]["best"]
        v |= {
            re.sub(r"\W+", "_", x["name"].lower().replace("'", "")): f"{100 * (whole - x['best']):.1f}"
            for x in steps[1:]
        }
        one = max(whole - x["best"] for x in steps[1:] if x["name"].startswith("Without"))
        v |= {
            "one_test": f"{100 * max(0, one):.1f}",
            "all_tests": pct(whole, 0),
            "only_sure": pct(steps[-1]["best"], 0),
        }
    for c, x in R.get("traps", {}).items():
        v |= dict(zip((f"{c}_planted", f"{c}_fell", f"{c}_both", f"{c}_through"), x))
    v["tricks_through"] = sum(R["traps"][c][3] for c in ("injection", "lookalike")) if R.get("traps") else ""
    if "point" in R:
        v["point"] = pct(R["point"]["hit"] / max(1, R["point"]["asked"]), 0)
    if "self" in R:
        v |= dict(zip(("auc_yes", "auc_number", "auc_token"), (f"{x['auc']:.2f}" for x in R["self"])))
        v["self_n"] = f"{R['self'][0]['questions']:,}"
    return v | {k: f"{x:.0f}" for k, x in R.get("speed", {}).items()}


def row(cells, tag="td"):
    return "<tr>" + "".join(f"<{tag}>{x}</{tag}>" for x in cells) + "</tr>"


def table(head, rows, kind="n"):
    return f'<table class="{kind}">' + row(head, "th") + "".join(map(row, rows)) + "</table>"


def method_rows(R, bold):
    """One row for each method that makes the same promise, Jirah last."""
    by_name = {m["method"]: m for m in R["methods"]}
    order = [
        "Patram alone",
        ALONE,
        "Asked in two ways",
        "Token probability",
        "Token probability, on a clean copy",
        "Jirah",
    ]
    for m in (by_name[k] for k in order if k in by_name):
        name = bold(m["method"]) if m["method"] == "Jirah" else m["method"]
        yield name, pct(m["automatic"]), f"{m['wrong']:,}", pct(m["error"], 2), pct(m["best"]) if "best" in m else "–"


def picture(im, box=None, width=520):
    """A page, or a cut-out with a little room around it, for the HTML."""
    if box is not None:
        h = box[3] - box[1]
        wide = [box[0] - 0.5 * h, box[1] - 0.25 * h, box[2] + 0.5 * h, box[3] + 0.25 * h] if h < 90 else box
        x0, y0, x1, y1 = map(int, P.clip(wide, im))
        im = im[y0:y1, x0:x1]
    if (k := width / im.shape[1]) < 1:
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    data = base64.b64encode(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1]).decode()
    return f'<img src="data:image/jpeg;base64,{data}">'


def whole_page(page, clean, case):
    """One page before and after cleaning, with the form that Jirah hands over."""
    h, w = clean.shape[:2]
    frames = "".join(
        f'<i class="{x["status"]}" style="left:{100 * b[0] / w:.2f}%;top:{100 * b[1] / h:.2f}%;width:{100 * (b[2] - b[0]) / w:.2f}%;height:{100 * (b[3] - b[1]) / h:.2f}%"></i>'
        for x in case["answers"]
        if x["value"] and (b := x["at"])
    )
    form = "".join(
        f'<tr><td>{html.escape(x["ask"][:1].upper() + x["ask"][1:])}</td><td><code>{html.escape(x["value"] or "–")}</code></td><td class="{x["status"]}">{x["status"]}</td></tr>'
        for x in case["answers"]
    )
    return (
        f'<div class="page"><figure><div>{picture(page, width=900)}</div><figcaption>The page as it came</figcaption></figure>'
        f"<figure><div>{picture(clean, width=900)}{frames}</div><figcaption>Jirah’s clean copy, with the spots of all values</figcaption></figure>"
        f"<table>{form}</table></div>"
    )


def one_case(raw, weights, page_id, ask, only):
    """One real page, and under it the cross-examination of one value: what Patram was asked, what it was shown and what it said."""
    paper = next(
        p
        for s in ("test", "dev", "more")
        for p in map(json.loads, open(ROOT / "data" / "papers" / f"{s}.jsonl", encoding="utf-8"))
        if p["id"] == page_id
    )
    replies = (
        json.loads(line) for f in sorted(pathlib.Path(raw).glob("papers-*.jsonl")) for line in open(f, encoding="utf-8")
    )
    evidence = next(e for e in replies if e["id"] == page_id)
    page = cv2.imread(str(ROOT / "data" / "papers" / paper["image"]))
    clean = P.clean(page)[0]
    case = show.case(clean, evidence, paper["fields"], weights)
    answer = next(x for x in case["answers"] if x["ask"] == ask)
    hidden = clean.copy()
    for x0, y0, x1, y1, colour in case["paint"]:
        hidden[y0:y1, x0:x1] = [int(colour[i : i + 2], 16) for i in (5, 3, 1)]

    def cell(name, asked, image, said, ok):
        mark = {None: "", True: " ✓", False: " ✗"}[ok]
        style = {None: "", True: "good", False: "bad"}[ok]
        return f'<div><b>{html.escape(name)}</b><span>{html.escape(asked)}</span>{image}<em class="{style}">{html.escape(said)}{mark}</em></div>'

    cells = [
        cell(
            "On the page as it came",
            "Fill in the form.",
            picture(page, answer["spot"]) if answer["spot"] else "",
            answer["first"] or show.NOTHING,
            None,
        )
    ]
    for t in answer["tests"]:
        if t["name"] in only:
            box = t.get("crop") or (answer["at"] if t.get("clean") else None)
            if box and (at := answer["at"]):  # Patram got the whole line for some questions, too long to print
                up = 1.3 * (at[3] - at[1])
                left = at[0] - 2.2 * (at[2] - at[0])
                box = [max(box[0], left), max(box[1], at[1] - up), box[2], min(box[3], at[3] + up)]
            cells.append(
                cell(
                    t["name"],
                    t["asked"],
                    picture(hidden if t.get("covered") else clean, box) if box else "",
                    t["said"],
                    t["ok"],
                )
            )
    return whole_page(page, clean, case) + '<div class="strip">' + "".join(cells) + "</div>"


STYLE = """
@page { size: A4; margin: 11mm 13mm 10mm; }
* { box-sizing: border-box; }
body { margin: 0; font: 400 9.1pt/1.31 Mukta, "Nirmala UI", sans-serif; color: #17213b; }
header { display: flex; align-items: baseline; gap: 10pt; border-bottom: 1.5pt solid #5a3a9c; padding-bottom: 3pt; margin-bottom: 5pt; }
header b { font: 700 24pt/1.35 Khand; color: #5a3a9c; margin-bottom: -5pt; }
header span { font: 600 14pt/1.1 Khand; }
header p { margin: 0 0 0 auto; text-align: right; color: #4d5872; font-size: 8.3pt; line-height: 1.25; }
h2 { font: 600 13pt/1.1 Khand; margin: 6pt 0 1.5pt; break-after: avoid; }
p { margin: 0 0 3.5pt; }
a { color: #5a3a9c; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 2pt 0 4pt; font-size: 8.2pt; line-height: 1.22; break-inside: avoid; }
th { text-align: left; font-weight: 700; color: #4d5872; border-bottom: 1pt solid #17213b; padding: 1.2pt 5pt 1.2pt 0; vertical-align: bottom; }
td { border-bottom: .5pt solid #d3dad1; padding: 1.3pt 5pt 1.3pt 0; vertical-align: top; }
.n td:not(:first-child), .n th:not(:first-child) { text-align: right; padding: 1.3pt 0 1.3pt 5pt; }
.n td:first-child { white-space: nowrap; }
.tests td:first-child { font-weight: 700; white-space: nowrap; color: #5a3a9c; }
.strip { display: flex; gap: 5pt; margin: 3pt 0 4pt; break-inside: avoid; }
.strip > div { flex: 1 1 0; min-width: 0; background: #e2eddb; padding: 4pt 5pt; display: flex; flex-direction: column; gap: 2pt; font-size: 7.7pt; line-height: 1.2; }
.strip b { color: #5a3a9c; }
.strip span { color: #4d5872; }
.strip img { width: 100%; max-height: 40pt; object-fit: contain; object-position: left; }
.strip em { font: 700 8.2pt Consolas, monospace; overflow-wrap: anywhere; margin-top: auto; }
.strip .good { color: #12723a; }
.strip .bad { color: #b3261e; }
.page { display: grid; grid-template-columns: 1fr 1fr 1.02fr; gap: 9pt; align-items: start; margin: 3pt 0 4pt; break-inside: avoid; }
.page figure { margin: 0; }
.page figure > div { position: relative; }
.page img { width: 100%; display: block; }
.page i { position: absolute; border: 1pt solid #12723a; }
.page i.review { border-color: #c46a00; }
.page figcaption { font-size: 7.5pt; color: #4d5872; margin-top: 1pt; }
.page table { margin: 0; font-size: 7.6pt; }
.page td { padding: .9pt 4pt .9pt 0; }
.page td:last-child { text-align: right; padding-right: 0; font-weight: 700; }
.page td.accept { color: #12723a; }
.page td.review { color: #a05600; }
.page td.abstain { color: #4d5872; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 13pt; align-items: start; }
.two > * { min-width: 0; }
svg { width: 100%; height: auto; display: block; }
ul { margin: 0 0 3pt; padding-left: 11pt; }
li { margin-bottom: 1.2pt; }
.small { font-size: 7.5pt; line-height: 1.28; color: #4d5872; }
code { font: 500 7.9pt Consolas, monospace; }
"""


def document(R, K, case):
    """The write-up as one HTML page. R: the results. K: the sentences."""
    jirah = next(m for m in R["methods"] if m["method"] == "Jirah")
    states = {x["method"]: x for x in R.get("State of the paper", [])}
    worn = [
        (
            name,
            pct(x["patram_wrong"], 0),
            pct(x["copy_wrong"], 0),
            pct(x["final_wrong"], 0),
            pct(x["automatic"], 0),
            x["wrong"],
        )
        for key, name in STATES.items()
        if (x := states.get(key))
    ]
    sets = [
        (x["method"], f"{x['questions']:,}", pct(x["patram_wrong"]), pct(x["automatic"]), x["wrong"])
        for x in R["Test set"]
        if x["method"] != "All"
    ]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Jirah: every answer gets cross-examined</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Khand:wght@600;700&family=Mukta:wght@400;500;700&display=block">
<style>{STYLE}</style>
<header><b lang="hi">जिरह</b><span>Jirah: every answer gets cross-examined</span><p>Track 3, Zero silent errors<br>{K['links']}</p></header>

<p><b>The desk where one digit matters.</b> {K['problem']}</p>
<p>{K['question']}</p>

<h2>Jirah does not ask “are you sure?”. It cross-examines.</h2>
<p>{K['approach']}</p>
{table(("Step", "What Patram is asked", "What gives a wrong answer away"), TESTS, "tests")}
<p>{K['judge']}</p>
{case + f"<p class='small'>{K['caption']}</p>" if case else ""}

<h2>Results on {R['pages']:,} test pages that were never used for tuning</h2>
<div class="two"><div>{tradeoff(R, W=470, H=372, titles=False)}</div><div>
{table(("Method, same promise for all", "Skip a person", "Wrong", "Share wrong", "Best possible*"), method_rows(R, lambda x: f"<b>{x}</b>"))}
{table(("Jirah on", "Questions", "Patram alone wrong", "Skip a person", "Wrong"), sets)}
<p class="small">*The largest share that could skip a person with at most {pct(R['risk'], 0)} wrong, if the perfect bar were known. It compares the scores themselves. 95% range for Jirah’s share of wrong answers: {pct(jirah['error_95'][0], 2)} to {pct(jirah['error_95'][1], 2)}.</p></div></div>
<p>{K['reading']}</p>

<h2>What is lost on worn papers, and what is won back</h2>
<div class="two"><div>{table(("Indian papers", "Patram alone wrong", "on the clean copy", "after both looks", "Skip a person", "Wrong"), worn)}</div><div>{K['worn']}</div></div>

<h2>Where it fails</h2>
{K['fails']}

<h2>What comes next</h2>
<p>{K['next']}</p>

<h2>Try it and check it</h2>
<p>{K['repro']}</p>
<p class="small">{K['sources']}</p></html>"""


def readme_part(R, K):
    """The results as Markdown, for the README."""
    line = lambda cells: "| " + " | ".join(map(str, cells)) + " |"
    states = {x["method"]: x for x in R.get("State of the paper", [])}
    rows = [
        line((name, auto, f"{wrong} ({share})", best))
        for name, auto, wrong, share, best in method_rows(R, lambda x: f"**{x}**")
    ]
    worn = [
        line(
            (
                name,
                pct(x["patram_wrong"], 0),
                pct(x["copy_wrong"], 0),
                pct(x["final_wrong"], 0),
                pct(x["automatic"], 0),
                x["wrong"],
            )
        )
        for key, name in STATES.items()
        if (x := states.get(key))
    ]
    beyond = [
        line(
            (
                x["method"],
                x["questions"],
                pct(x["patram_wrong"], 0),
                pct(x["automatic"], 0),
                f"{x['wrong']} ({pct(x['error'], 2)})",
            )
        )
        for x in R.get("beyond", [])
    ]
    parts = [
        K["readme"],
        "",
        line(("Method", "Skips a person", "Wrong among them", "Best possible share*")),
        "|---|--:|--:|--:|",
        *rows,
        "",
        f"*If the perfect bar for {pct(R['risk'], 0)} wrong were known. All methods judge answers from the same run and set their bar on the same tuning pages.",
        "",
        "![Wrong answers against work saved](results/tradeoff.svg)",
        "",
        "### On each test set",
        "",
        line(("Test set", "Questions", "Patram alone wrong", "Skips a person", "Wrong among them")),
        "|---|--:|--:|--:|--:|",
        *(
            line(
                (
                    x["method"],
                    f"{x['questions']:,}",
                    pct(x["patram_wrong"]),
                    pct(x["automatic"]),
                    f"{x['wrong']} ({pct(x['error'], 2)})",
                )
            )
            for x in R["Test set"]
            if x["method"] != "All"
        ),
        "",
        "Every CORD receipt is asked for seven amounts, also for those it does not have. The last two lines split them up.",
        "",
        "### Worn papers: what is lost, and what is won back",
        "",
        K["readme_worn"],
        "",
        line(
            (
                "Indian papers",
                "Patram alone wrong",
                "on the clean copy",
                "after both looks",
                "Skips a person",
                "Wrong among them",
            )
        ),
        "|---|--:|--:|--:|--:|--:|",
        *worn,
        "",
        "### Papers unlike those it was tuned on",
        "",
        K["readme_beyond"],
        "",
        line(("Papers", "Questions", "Patram alone wrong", "Skips a person", "Wrong among them")),
        "|---|--:|--:|--:|--:|",
        *beyond,
        "",
        "### Where it fails",
        "",
        K["readme_fails"],
        "",
        "All tables, by test set, by the state of the paper and by test: [`results/results.md`](results/results.md). The two-page write-up: [`writeup/jirah.pdf`](writeup/jirah.pdf).",
    ]
    return "<!-- results -->\n" + "\n".join(parts) + "\n"


def print_pdf(page, out):
    """HTML to PDF. Returns the number of pages."""
    import pypdfium2
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        tab = browser.new_page()
        tab.goto(page.resolve().as_uri())
        tab.evaluate("document.fonts.ready")
        tab.wait_for_timeout(400)
        tab.pdf(path=str(out), prefer_css_page_size=True, print_background=True)
        browser.close()
    return len(pypdfium2.PdfDocument(str(out)))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--results", default=str(ROOT / "results" / "results.json"))
    a.add_argument("--notes", default=str(ROOT / "writeup" / "notes.json"), help="the sentences around the numbers")
    a.add_argument("--raw", default=str(ROOT / "results" / "raw"), help="Patram's saved replies, for the example")
    a.add_argument("--out", default=str(ROOT / "writeup" / "jirah.pdf"))
    a = a.parse_args()
    R = json.loads(pathlib.Path(a.results).read_text(encoding="utf-8"))
    K = json.loads(pathlib.Path(a.notes).read_text(encoding="utf-8"))
    values = numbers(R)
    K = {k: x.format_map(values) if isinstance(x, str) else x for k, x in K.items()}
    out = pathlib.Path(a.out)
    page = out.with_suffix(".html")
    page.write_text(
        document(R, K, one_case(a.raw, R["weights"], *K["case"]) if K.get("case") else ""), encoding="utf-8"
    )
    n = print_pdf(page, out)
    print(out, n, "pages" + ("" if n <= 2 else "  <-- TOO LONG, the limit is 2"))
    if pathlib.Path(a.results).resolve() == ROOT / "results" / "results.json":
        readme = ROOT / "README.md"
        text = re.sub(
            r"<!-- results -->.*?(?=\n## )", lambda _: readme_part(R, K), readme.read_text(encoding="utf-8"), flags=re.S
        )
        readme.write_text(text, encoding="utf-8", newline="\n")
        print("README updated")


if __name__ == "__main__":
    main()
