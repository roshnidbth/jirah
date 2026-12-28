"""Fetch the public benchmarks and put them in the same format as the Indian papers: python bench/public.py --out data/public

Tuning pages come from training or validation splits, never from the pages used for testing. The pages of every set are in a fixed random
order, so any stretch of them is a fair sample.
  sroie   ICDAR 2019 SROIE, scanned receipts (CC BY 4.0): date and total. Its company and address labels contain spelling slips, so they cannot
          decide whether one wrong letter slipped through; names and addresses are tested on the Indian papers instead.
  cord    CORD v2, photographed receipts (CC BY 4.0): seven amounts. Every receipt is asked for all seven, also for those it does not have.
"""

import argparse, io, json, pathlib, random
import requests

HUB = "https://huggingface.co/api/datasets/{}/parquet/{}/{}/{}.parquet"
SROIE = [("date", "date of the receipt", "date"), ("total", "total amount", "money")]
CORD = [
    ("total", "total_price", "total price"),
    ("sub_total", "subtotal_price", "subtotal"),
    ("sub_total", "tax_price", "tax amount"),
    ("sub_total", "service_price", "service charge"),
    ("sub_total", "discount_price", "discount amount"),
    ("total", "cashprice", "cash amount paid by the customer"),
    ("total", "changeprice", "change given back"),
]


def rows(url, columns=None):
    import pyarrow.parquet as pq

    r = requests.get(url, timeout=900)
    r.raise_for_status()
    for batch in pq.ParquetFile(io.BytesIO(r.content)).iter_batches(64, columns=columns):
        yield from batch.to_pylist()


def table(repo, config, split, n, columns=None):
    for i in range(n):
        yield from rows(HUB.format(repo, config, split, i), columns)


def sroie(split):
    for r in table("jsdnrs/ICDAR2019-SROIE", "default", split, 1, ["image", "key", "entities"]):
        yield r["key"], r["image"]["bytes"], [
            dict(key=k, ask=a, type=t, truth=[r["entities"][k]], state="present")
            for k, a, t in SROIE
            if (r["entities"].get(k) or "").strip()
        ]


def cord(split):
    for i, r in enumerate(table("naver-clova-ix/cord-v2", "default", split, 1)):
        g = json.loads(r["ground_truth"])["gt_parse"]
        f = []
        for part, k, ask in CORD:
            v = g.get(part) or {}
            v = v[0] if isinstance(v, list) and len(v) == 1 else v
            v = v.get(k) if isinstance(v, dict) else "several"
            if v is None:
                f.append(dict(key=k, ask=ask, type="rupiah", truth=None, state="absent"))
            elif isinstance(v, str) and any(c.isdigit() for c in v):
                f.append(
                    dict(key=k, ask=ask, type="rupiah", truth=[v], state="present")
                )  # a field with several values has no single right answer
        if any(x["state"] == "present" for x in f):
            yield f"{split}-{i:03d}", r["image"]["bytes"], f


SETS = {  # which pages of which split: from, to
    "sroie-test": (sroie, "test", 0, 200),
    "sroie-cal": (sroie, "train", 0, 100),
    "sroie-more": (sroie, "train", 100, 300),
    "cord-test": (cord, "test", 0, 100),
    "cord-cal": (cord, "validation", 0, 100),
    "cord-more": (cord, "train", 0, 100),
}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", default="data/public")
    a.add_argument("--sets", default=",".join(SETS))
    a.add_argument("--limit", type=int)
    a = a.parse_args()
    root = pathlib.Path(a.out)
    for name in a.sets.split(","):
        fn, split, start, stop = SETS[name]
        (root / name).mkdir(parents=True, exist_ok=True)
        recs = []
        pages = list(fn(split))
        random.Random(2026).shuffle(pages)
        for pid, img, fields in pages[start : start + a.limit if a.limit else stop]:
            ext = "png" if img[:4] == bytes([137, 80, 78, 71]) else "jpg"
            (root / name / f"{pid}.{ext}").write_bytes(img)
            recs.append(
                dict(
                    id=f"{name}/{pid}",
                    image=f"{name}/{pid}.{ext}",
                    kind=name.split("-")[0],
                    condition="as published",
                    fields=fields,
                )
            )
        with open(root / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)
        print(name, len(recs), "pages,", sum(len(r["fields"]) for r in recs), "questions", flush=True)


if __name__ == "__main__":
    main()
