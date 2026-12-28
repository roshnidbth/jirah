"""Collect saved cross-examinations and the results into demo/data.js, so that the page needs no server: python demo/build.py"""

import argparse
import json
import pathlib
import shutil
import sys

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from evaluate import right
from jirah import judge as J, page as P, show

PAPER = {
    "passbook": "Bank passbook",
    "hospital_bill": "Hospital bill",
    "electricity_bill": "Electricity bill",
    "land_record": "Land record",
    "ration_card": "Ration card",
    "marksheet": "Marksheet",
    "income_certificate": "Income certificate",
    "crop_insurance": "Crop insurance",
    "gst_invoice": "GST invoice",
    "fee_receipt": "Fee receipt",
}
STATE = {
    "clean": "Clean print",
    "phone": "Phone photo",
    "blur": "Out of focus",
    "photocopy": "Copy of a copy",
    "lowres": "Forwarded on chat",
    "folded": "Worn along the folds",
    "stamp": "Stamped over",
    "smudge": "Smudged",
    "handwritten": "Filled in by hand",
    "lookalike": "Has a cancelled entry",
    "injection": "Has a planted instruction",
    "contradiction": "Contradicts itself",
}
SET = {"sroie": "SROIE receipt", "cord": "CORD receipt"}
KEEP = ("risk", "questions", "pages", "patram_wrong", "methods", "steps", "curves", "wrong")


def missed(wrong, truth, found, out):
    """The mistakes that got past Jirah, with a readable name and, on our own papers, a picture of the spot."""
    rows = []
    for n, w in enumerate(wrong, 1):
        kind, number = w["page"].split("-")[0], w["page"].split("/")[-1].split("-")[-1].lstrip("0")
        w = dict(w, name=f"{SET.get(kind, kind)} {number}")
        if p := truth.get(w["page"]):
            w["name"] = f"{PAPER[p['kind']]}, {STATE[p['condition']].lower()}"
            key = next(q["key"] for q in p["fields"] if q["ask"] == w["ask"])
            answer = next(x for x in found[w["page"]]["answers"] if x["key"] == key)
            if box := (answer.get("spot") or {}).get("box"):
                page = cv2.imread(str(ROOT / "data" / "papers" / p["image"]))
                x0, y0, x1, y1 = box
                h = y1 - y0
                spot = page[max(0, y0 - h // 2) : y1 + h // 2, max(0, x0 - h) : x1 + h]
                cv2.imwrite(str(out / f"missed-{n}.jpg"), spot, [cv2.IMWRITE_JPEG_QUALITY, 90])
                w["spot"] = f"pages/missed-{n}.jpg"
        rows.append(w)
    return rows


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--raw", default=str(ROOT / "results" / "raw"))
    a.add_argument("--results", default=str(ROOT / "results" / "results.json"))
    a.add_argument("--weights", default=str(J.WEIGHTS))
    a.add_argument(
        "--pages",
        default=str(ROOT / "demo" / "pages.txt"),
        help="one page id on each line, and after a | what to call its state",
    )
    a = a.parse_args()
    out = ROOT / "demo" / "pages"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    weights = J.load(a.weights)
    cases = []
    want = [[x.strip() for x in line.split("|")] for line in open(a.pages, encoding="utf-8") if line.strip()]
    truth = {
        p["id"]: p
        for s in ("test", "dev", "more")
        for p in map(json.loads, open(ROOT / "data" / "papers" / f"{s}.jsonl", encoding="utf-8"))
    }
    found = {
        e["id"]: e
        for f in sorted(pathlib.Path(a.raw).glob("papers-*.jsonl"))
        for e in map(json.loads, open(f, encoding="utf-8"))
    }
    for i, *state in want:
        p = truth[i]
        name = i.replace("/", "-")
        data = (ROOT / "data" / "papers" / p["image"]).read_bytes()
        clean = P.clean(cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR))[0]
        c = show.case(clean, found[i], p["fields"], weights)
        qs = {q["key"]: q for q in p["fields"]}
        (out / f"{name}.jpg").write_bytes(data)
        cv2.imwrite(str(out / f"{name}-clean.jpg"), clean, [cv2.IMWRITE_JPEG_QUALITY, 88])
        for x in c["answers"]:
            q = qs[x["key"]]
            x.update(right=right(x["value"], q), first_right=right(x["first"], q), state=q["state"], truth=q["truth"])
        cases.append(
            dict(
                c,
                title=PAPER[p["kind"]],
                paper=state[0] if state else STATE[p["condition"]],
                image=f"pages/{name}.jpg",
                clean=dict(c["clean"], image=f"pages/{name}-clean.jpg"),
            )
        )
    res = json.loads(pathlib.Path(a.results).read_text(encoding="utf-8"))
    res["wrong"] = missed(res["wrong"], truth, found, out)
    data = ROOT / "demo" / "data.js"
    data.write_text(
        "window.JIRAH = "
        + json.dumps(
            dict(bar=weights["bar"], cases=cases, results={k: res[k] for k in KEEP}),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + ";\n",
        encoding="utf-8",
    )
    print(len(cases), "papers,", round(data.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
