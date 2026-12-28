"""python -m jirah page.jpg "account number" "IFSC code" --local --int8"""

import argparse, json, pathlib, time

from .check import check, connect, options


def main():
    p = options(
        argparse.ArgumentParser(prog="jirah", description="Cross-examine every answer Patram gives about a page.")
    )
    p.add_argument("page")
    p.add_argument("fields", nargs="+", help="names of the fields to fill in")
    p.add_argument("--json", action="store_true", help="print everything, including the questioning")
    a = p.parse_args()
    patram = connect(a.url, a.model, a.local, a.int8)
    t = time.time()
    c, *_ = check(patram, pathlib.Path(a.page).read_bytes(), a.fields)
    if a.json:
        print(json.dumps(c, indent=1, ensure_ascii=False))
        return
    wide = max(len(x["ask"]) for x in c["answers"])
    for x in c["answers"]:
        print(
            f"{x['status']:8} {x['ask']:{wide}}  {x['value'] or '(not on the page)'}"
            + (f"   <- {'; '.join(x['against'][:2])}" if x["status"] == "review" and x["against"] else "")
        )
    print(f"{time.time() - t:.0f} seconds")


if __name__ == "__main__":
    main()
