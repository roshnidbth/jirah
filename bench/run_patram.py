"""Collect the raw evidence: every question of a set goes through Jirah's cross-examination, and every reply is saved word for word.

  python bench/run_patram.py data/papers/dev.jsonl --out results/raw/dev.jsonl --local bharatgenai/Patram1.5-7B --int8
  python bench/run_patram.py data/papers/dev.jsonl --out results/raw/dev.jsonl --url http://localhost:8000/v1

It can be stopped and started again: finished pages are skipped. A page that fails is reported, tried again at the next start and never left out quietly.
"""

import argparse, json, pathlib, sys, time, traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from jirah.engine import Jirah


def collect(patram, label, src, out, limit=None, part="0/1", log=print, stop=lambda: False):
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["id"] for l in open(out, encoding="utf-8")} if out.exists() else set()
    i, n = map(int, part.split("/"))
    pages = [json.loads(l) for l in open(src, encoding="utf-8")][:limit][i::n]
    todo = [p for p in pages if p["id"] not in done]
    jirah = Jirah(patram, extra=src.stem == "dev")
    t0 = time.time()
    bad = []
    log(f"{len(todo)} pages to do, {len(done)} done before")
    with open(out, "a", encoding="utf-8", newline="\n") as f:
        for k, p in enumerate(todo, 1):
            if stop():
                break
            t = time.time()
            c = patram.calls
            try:
                ev = jirah.examine(
                    (src.parent / p["image"]).read_bytes(),
                    [{x: q[x] for x in ("key", "ask", "question", "type") if x in q} for q in p["fields"]],
                    p["id"],
                )
            except Exception:
                bad.append(p["id"])
                log(f"{k}/{len(todo)} {p['id']}: FAILED\n{traceback.format_exc()}")
                continue
            ev.update(seconds=round(time.time() - t, 1), calls=patram.calls - c, patram=label)
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            f.flush()
            log(
                f"{k}/{len(todo)} {p['id']}: {len(p['fields'])} questions, {ev['calls']} calls, {ev['seconds']} s, {(time.time() - t0) / k:.0f} s per page"
            )
    if bad:
        log(f"{len(bad)} pages failed: {', '.join(bad)}")
    return bad


def main():
    a = argparse.ArgumentParser()
    a.add_argument("set")
    a.add_argument("--out", required=True)
    a.add_argument("--url")
    a.add_argument("--local")
    a.add_argument("--int8", action="store_true")
    a.add_argument("--limit", type=int)
    a.add_argument("--part", default="0/1", help="i/n: do every n-th page, starting at i")
    a = a.parse_args()
    if a.local:
        from jirah.local import LocalPatram

        patram = LocalPatram(a.local, int8=a.int8)
        label = f"in process, {'8-bit weights' if a.int8 else str(patram.dtype).split('.')[-1]}"
    else:
        from jirah.patram import Patram

        patram = Patram(a.url or "http://localhost:8000/v1")
        label = "server"
    collect(patram, label, a.set, a.out, a.limit, a.part, lambda s: print(s, flush=True))


if __name__ == "__main__":
    main()
