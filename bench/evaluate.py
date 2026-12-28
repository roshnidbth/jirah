"""The one script that prints every result: python bench/evaluate.py

It reads Patram's saved replies (results/raw) and the true answers (data), tunes every method on the tuning pages only, and then scores all
methods on the test pages. No GPU is needed. To collect the replies again, see bench/run_all.py.
"""

import argparse
import json
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from chart import tradeoff
from jirah import judge as J, match as M, show, stats as S

TEST = {
    "papers-test": "data/papers/test.jsonl",
    "sroie-test": "data/public/sroie-test.jsonl",
    "cord-test": "data/public/cord-test.jsonl",
}
TUNE = {
    "papers-dev": "data/papers/dev.jsonl",
    "papers-more": "data/papers/more.jsonl",
    "sroie-cal": "data/public/sroie-cal.jsonl",
    "sroie-more": "data/public/sroie-more.jsonl",
    "cord-cal": "data/public/cord-cal.jsonl",
    "cord-more": "data/public/cord-more.jsonl",
}
BEYOND = {"hindi-test": "data/papers/hindi.jsonl"}  # outside the limits, and never part of the main numbers
TITLE = {"papers": "Indian papers", "sroie": "SROIE receipts", "cord": "CORD receipts"}
ALONE = 'Patram, told to say "I don\'t know"'
PROMISES = (0.005, 0.01, 0.02, 0.05)
family = lambda name: name.split("-")[0]
pct = lambda x, d=1: f"{100 * x:.{d}f}%"


# ---- the truth ----
def right(value, q):
    """Is this answer correct? An empty value means that Patram said the page does not show it."""
    truths = q["truth"] if isinstance(q["truth"], list) else [q["truth"]]
    if q["state"] == "conflict":
        return False  # the page contradicts itself, so any answer given without a person is a silent error
    if q["state"] == "absent":
        return not value
    if q["state"] == "unreadable" and not value:
        return True
    return bool(value) and any(M.same(value, t, q.get("match", q.get("type", "text"))) for t in truths if t is not None)


def says(q):
    """What the page really says, in words."""
    t = q["truth"][0] if isinstance(q["truth"], list) else q["truth"]
    return {
        "conflict": f"the page gives both {t} and {q.get('fake')}",
        "absent": "the page has no such value",
        "unreadable": f"smudged; it was {t}",
    }.get(q["state"], f"the page says {t}")


def load(sets, raw, root=ROOT, missing=None):
    """Join the evidence with the truth: one row per question. The ids of pages without any reply are added to `missing`."""
    rows = []
    for name, truth in sets.items():
        found = {
            ev["id"]: ev
            for f in sorted(pathlib.Path(raw).glob(f"{name}*.jsonl"))
            for ev in map(json.loads, open(f, encoding="utf-8"))
        }
        for p in map(json.loads, open(root / truth, encoding="utf-8")):
            if not (ev := found.get(p["id"])):
                if missing is not None:
                    missing.append(p["id"])
                continue
            qs = {q["key"]: q for q in p["fields"]}
            page = dict(
                set=name,
                page=ev["id"],
                kind=p.get("kind", name),
                condition=p.get("condition", ""),
                strength=p.get("strength", 0),
                seconds=ev.get("seconds"),
                calls=ev.get("calls"),
            )
            rows += [dict(page, q=qs[e["key"]], e=e) for e in J.relate(ev["answers"], qs)]
    return rows


def prepare(rows):
    """Patram's first answer and Jirah's final one, and whether they are right."""
    for r in rows:
        r["first"], r["value"] = J.first(r["e"]), J.answer(r["e"])
        r["first_right"], r["right"] = right(r["first"], r["q"]), right(r["value"], r["q"])
    return rows


# ---- the methods. Each one gives an answer and says how much it trusts it. All of them use replies from the same run of the model ----
def token(r):
    """Patram's answer, trusted as much as Patram was sure of its least certain piece."""
    return r["first"], J.sureness(r["e"])


def twice(r):
    """The same answer, trusted only if Patram gives it again when it is asked for this value alone; then as much as the less certain of both."""
    other = J.reading(r["e"], "ask")
    text = other.get("text") or ""
    same = M.same(text, r["first"], r["q"].get("type", "text")) if r["first"] else M.silent(text) is not None
    return r["first"], min(J.sureness(r["e"]), other.get("low") or 0.0) if same else 0.0


def cleaned(r):
    """What Patram reads on Jirah's clean copy of the page, trusted as much as it was sure of it."""
    x = r["e"].get("look") or r["e"].get("form") or r["e"]["ask"]
    text = x.get("text") or ""
    return "" if M.silent(text) else M.plain(text), x.get("low") or 0.0


def allowed(r):
    """Patram alone, but told to say "I don't know" when it is not certain. There is nothing to tune: every other reply is taken as it is."""
    text = (r["e"].get("free") or {}).get("text") or ""
    kind = M.silent(text)
    return "" if kind else M.plain(text), float(kind != "unreadable")


RIVALS = {"Asked in two ways": twice, "Token probability": token, "Token probability, on a clean copy": cleaned}


def judged(rows, method):
    """What one method makes of all questions: its trust, which of its answers are right, and which say that there is no such value."""
    said = [method(r) for r in rows]
    return (
        np.array([t for _, t in said], float),
        np.array([right(v, r["q"]) for (v, _), r in zip(said, rows)], bool),
        np.array([not v for v, _ in said], bool),
    )


def learn(rows, drop=()):
    """Learn Jirah's weights. `drop` leaves out some tests, to see what they add."""
    data = {"value": [], "silent": []}
    for r in rows:
        kind, m = J.marks(r["e"], r["q"])
        data[kind].append((m, r["right"]))
    return {
        kind: J.fit(data[kind], {k: v for k, v in signs.items() if k not in drop})
        for kind, signs in (("value", J.VALUE), ("silent", J.SILENT))
    }


def trust(rows, w, veto=True):
    """Jirah's score of every answer. An answer that always goes to a person gets -1."""
    return np.array(
        [-1.0 if veto and J.objections(r["e"], r["q"]) else J.score(*J.marks(r["e"], r["q"]), w) for r in rows]
    )


def split(rows, every=3):
    """One page in three teaches the weights, the other two set the bar. All questions about a page stay on one side."""
    side, count = {}, {}
    for r in rows:
        if (k := (r["set"], r["page"])) not in side:
            side[k] = count.get(r["set"], 0) % every == 0
            count[r["set"]] = count.get(r["set"], 0) + 1
    return [r for r in rows if side[r["set"], r["page"]]], [r for r in rows if not side[r["set"], r["page"]]]


# ---- the statistics ----
def summary(name, score, bar, ok, silent):
    """What happens at one bar: how many answers skip a person, and how many of those are wrong."""
    go = score >= bar if bar is not None else np.zeros(len(ok), bool)
    n, bad = int(go.sum()), int((go & ~ok).sum())
    return dict(
        method=name,
        questions=len(ok),
        accepted=int((go & ~silent).sum()),
        wrong_accepted=int((go & ~silent & ~ok).sum()),
        abstained=int((go & silent).sum()),
        wrong_abstained=int((go & silent & ~ok).sum()),
        to_a_person=int((~go).sum()),
        automatic=n / max(1, len(ok)),
        wrong=bad,
        error=bad / max(1, n),
        error_95=list(S.interval(bad, n)),
        bar=bar,
    )


def gain(rows, a, b, risk, times=1000):
    """Is one method better than another by more than luck? Pages are drawn again at random, with all their answers, a thousand times. Returns the
    difference in the share that could skip a person: the lower end, the middle and the upper end of the range that holds 95% of the draws.
    """
    pages = {}
    rng = np.random.default_rng(1)
    more = []
    share = lambda x, i: S.coverage_at(x[0][i], x[1][i], risk)
    for i, r in enumerate(rows):
        pages.setdefault((r["set"], r["page"]), []).append(i)
    pages = [np.array(p) for p in pages.values()]
    for _ in range(times):
        i = np.concatenate([pages[j] for j in rng.integers(len(pages), size=len(pages))])
        more.append(share(a, i) - share(b, i))
    return [float(x) for x in np.percentile(more, [2.5, 50, 97.5])]


def again(rows, risk, share, times=60, budget=40, every=3):
    """Does the promise hold? The whole procedure once more, again and again, each time with other pages for tuning: learn, set the bar, count the
    mistakes on the pages left over. Returns what share of the answers skipped a person and what share of those was wrong, for every run.
    """
    ev = [J.marks(r["e"], r["q"]) for r in rows]
    veto = np.array([bool(J.objections(r["e"], r["q"])) for r in rows])
    good = np.array([r["right"] for r in rows], bool)
    sets, out, start = {}, [], time.time()
    for i, r in enumerate(rows):
        sets.setdefault(family(r["set"]), {}).setdefault((r["set"], r["page"]), []).append(i)
    for seed in range(times):
        rng = np.random.default_rng(seed)
        part = [[], [], []]
        for pages in sets.values():
            keys = list(pages)
            order = rng.permutation(len(keys))
            n = int(share * len(keys))
            for k, j in enumerate(order):
                part[2 if k >= n else int(k % every > 0)] += pages[keys[j]]
        w = {
            kind: J.fit([(ev[i][1], good[i]) for i in part[0] if ev[i][0] == kind], signs)
            for kind, signs in (("value", J.VALUE), ("silent", J.SILENT))
        }
        score = lambda ids: np.array([-1.0 if veto[i] else J.score(*ev[i], w) for i in ids])
        bar = S.certified_bar(score(part[1]), good[part[1]], risk)
        go = score(part[2]) >= bar if bar is not None else np.zeros(len(part[2]), bool)
        out.append([float(go.mean()), float((go & ~good[part[2]]).sum() / max(1, go.sum()))])
        if time.time() - start > budget:
            break
    return out


# ---- the report ----
class Report:
    def __init__(self):
        self.lines, self.res = [], {}

    def say(self, text):
        self.lines.append(text + "\n")

    def table(self, head, body):
        wide = [max(len(str(x)) for x in col) for col in zip(head, *body)]
        line = (
            lambda r: "| "
            + " | ".join(str(x).ljust(w) if i == 0 else str(x).rjust(w) for i, (x, w) in enumerate(zip(r, wide)))
            + " |"
        )
        self.lines += [
            line(head),
            "|" + "|".join("-" * (w + 2) if i == 0 else "-" * (w + 1) + ":" for i, w in enumerate(wide)) + "|",
            *map(line, body),
            "",
        ]


def thin(points, most=500):
    k = max(1, len(points) // most)
    return [p for i, p in enumerate(points) if i % k == 0 or i + 1 == len(points)]


def pages_in(rows):
    return len({(r["set"], r["page"]) for r in rows})


def methods(o, how, bars, tests, risk):
    """All methods with the same promise."""
    first = np.array([r["first_right"] for r in tests], bool)
    none = np.array([not r["first"] for r in tests], bool)
    rows = [summary("Patram alone", np.ones(len(tests)), 0, first, none)]
    if all("free" in r["e"] for r in tests):
        s, ok, silent = judged(tests, allowed)
        rows.append(summary(ALONE, s, 0.5, ok, silent))
    rows += [
        dict(
            summary(k, *[how[k][1][0], bars[k][risk], *how[k][1][1:]]),
            best=S.coverage_at(*how[k][1][:2], risk),
            area=S.area(*how[k][1][:2]),
        )
        for k in how
    ]
    o.res["methods"] = rows
    o.say(f"## All methods with the same promise: at most {pct(risk, 0)} wrong among the answers that skip a person")
    o.table(
        ["Method", "Skip a person", "Wrong among them", "95% range", "Best possible share", "Area under curve"],
        [
            [
                m["method"],
                pct(m["automatic"]),
                f"{m['wrong']} of {m['questions'] - m['to_a_person']} ({pct(m['error'], 2)})",
                f"{pct(m['error_95'][0], 2)} to {pct(m['error_95'][1], 2)}",
                pct(m["best"]) if "best" in m else "",
                f"{1000 * m['area']:.1f}" if "area" in m else "",
            ]
            for m in rows
        ],
    )
    o.say(
        f'"Best possible share": the most answers that could skip a person with at most {pct(risk, 0)} wrong, if the perfect bar were known. It compares the scores themselves.'
    )
    o.res["gain"] = {k: gain(tests, how["Jirah"][1], how[k][1], risk) for k in RIVALS}
    o.say(
        "\n".join(
            f'- With the perfect bar, Jirah would spare a person {100 * mid:+.1f} more answers in 100 than "{k}" (95% range {100 * lo:+.1f} to {100 * hi:+.1f}, drawing the test pages again 1,000 times).'
            for k, (lo, mid, hi) in o.res["gain"].items()
        )
    )
    o.say("## The trade-off: how careful should Jirah be?")
    body = []
    for x in PROMISES:
        j, t = (summary(k, how[k][1][0], bars[k][x], *how[k][1][1:]) for k in ("Jirah", "Token probability"))
        o.res.setdefault("promises", []).append(dict(promise=x, jirah=j, token=t))
        body.append(
            [
                f"at most {pct(x, 1 if x < .01 else 0)} wrong",
                *[y for m in (j, t) for y in (pct(m["automatic"]), f"{m['wrong']} ({pct(m['error'], 2)})")],
            ]
        )
    o.table(["Promise", "Jirah: skip a person", "wrong", "Token probability: skip a person", "wrong"], body)


def groups(o, label, tests, parts, score, bar, offer, note=""):
    """The same numbers for one part of the test pages after the other."""
    ok, first, silent, printed, copy = (
        np.array([f(r) for r in tests], bool)
        for f in (
            lambda r: r["right"],
            lambda r: r["first_right"],
            lambda r: not r["value"],
            lambda r: r["q"]["state"] == "present",
            lambda r: right(cleaned(r)[0], r["q"]),
        )
    )
    go = score >= bar if bar is not None else np.zeros(len(ok), bool)
    body = []
    for name, m in parts:
        if not m.any():
            continue
        x = summary(name, score[m], bar, ok[m], silent[m])
        lost = m & ~first & printed
        x.update(
            patram_wrong=float(1 - first[m].mean()),
            copy_wrong=float(1 - copy[m].mean()),
            final_wrong=float(1 - ok[m].mean()),
            corrected=int((m & ~first & ok).sum()),
            broken=int((m & first & ~ok).sum()),
            misread=int(lost.sum()),
            back=int((lost & (go & ok | ~go & offer)).sum()),
        )
        o.res.setdefault(label, []).append(x)
        body.append(
            [
                name,
                x["questions"],
                pct(x["patram_wrong"]),
                pct(x["copy_wrong"]),
                pct(x["final_wrong"]),
                pct(x["automatic"]),
                x["accepted"],
                x["wrong_accepted"],
                x["abstained"],
                x["wrong_abstained"],
                f"{x['back']} of {x['misread']}" if x["misread"] else "none misread",
            ]
        )
    o.table(
        [
            label,
            "Questions",
            "Patram alone wrong",
            "on the clean copy",
            "after both looks",
            "Skip a person",
            "Accepted",
            "wrong",
            "Abstained",
            "wrong",
            "Won back",
        ],
        body,
    )
    if note:
        o.say(note)


def elsewhere(o, tune, tests, hindi, w, bar, risk):
    """What happens with papers unlike those that Jirah was tuned on? Hindi papers, and one kind of paper after tuning on the other kind only."""
    body, note = [], ""

    def add(name, rows, w, bar, m=None):
        ok, silent = np.array([r["right"] for r in rows], bool), np.array([not r["value"] for r in rows], bool)
        m = np.ones(len(rows), bool) if m is None else np.array([m(r) for r in rows], bool)
        x = summary(name, trust(rows, w)[m], bar, ok[m], silent[m])
        x["patram_wrong"] = float(1 - np.mean([r["first_right"] for r, y in zip(rows, m) if y]))
        o.res.setdefault("beyond", []).append(x)
        share = f"{x['wrong']} of {x['questions'] - x['to_a_person']} ({pct(x['error'], 2)})"
        body.append([name, x["questions"], pct(x["patram_wrong"]), pct(x["automatic"]), share])

    if hindi:
        printed = lambda r: r["q"]["state"] != "absent"
        local = lambda r: printed(r) and M.foreign(r["q"]["truth"])
        add("Papers in Hindi", hindi, w, bar)
        add("- figures, dates and codes", hindi, w, bar, lambda r: printed(r) and not local(r))
        add("- names and places in Hindi", hindi, w, bar, local)
        add("- not on the paper", hindi, w, bar, lambda r: not printed(r))
        s = np.array([J.score(*J.marks(r["e"], r["q"]), w) for r in hindi])
        only = [
            i for i, r in enumerate(hindi) if M.foreign(r["value"]) and len(J.objections(r["e"], r["q"])) == 1
        ]  # what the rule about scripts keeps back
        more = [i for i in only if bar is not None and s[i] >= bar]
        bad = sum(not hindi[i]["right"] for i in more)
        o.res["script"] = dict(more=len(more), wrong=bad)
        note = f"A value that is not in Latin letters always goes to a person, because the bar was never tuned on one. Without this rule {len(more)} more answers would skip a person, {bad} of them wrong."
    papers = lambda r: family(r["set"]) == "papers"
    for name, home, away in (
        ("Receipts, after tuning on Indian papers only", papers, lambda r: not papers(r)),
        ("Indian papers, after tuning on receipts only", lambda r: not papers(r), papers),
    ):
        own, far = [r for r in tune if home(r)], [r for r in tests if away(r)]
        if own and far:
            teach, rest = split(own)
            mine = learn(teach)
            add(name, far, mine, S.certified_bar(trust(rest, mine), np.array([r["right"] for r in rest], bool), risk))
    if body:
        o.say("## Papers unlike those it was tuned on")
        o.say(
            f"The promise of at most {pct(risk, 0)} wrong is made for pages like the tuning pages. This is what happens with others."
        )
        o.table(["Papers", "Questions", "Patram alone wrong", "Skip a person", "Wrong among them"], body)
        o.say(note) if note else None


def ablation(o, teach, tests, risk):
    """What each test adds."""
    ok = np.array([r["right"] for r in tests], bool)
    moved = np.array([r["e"].get("value", r["first"]) != r["first"] and "confront" in r["e"] for r in tests], bool)
    body = []
    parts = {
        "All tests": (),
        "Without the second look": ("first", "look", "stood"),
        "Without asking in two ways": ("agree", "both"),
        "Without the way out": ("free", "there"),
        "Without asking for other values": ("rival", "listed", "blind", "void"),
        "Without turning it round": ("round",),
        "Without comparing the fields": ("shared",),
        "Without pressure": ("firm",),
        "Without looking closer": ("found", "clear", "strip", "nowhere"),
        "Without its own name": ("label",),
        "Without covering": ("gone", "twice", "changed", "words"),
        "Only Patram's own sureness": tuple(k for k in {**J.VALUE, **J.SILENT} if k != "sure"),
    }
    for name, drop in parts.items():
        s = trust(tests, learn(teach, drop), veto="sure" in drop or len(drop) < 10)
        if "look" in drop:
            s = np.where(moved, -1.0, s)  # without a second look nobody would have found the value that it changed
        x = dict(name=name, best=S.coverage_at(s, ok, risk), area=S.area(s, ok))
        o.res.setdefault("ablation", []).append(x)
        body.append([name, pct(x["best"]), f"{1000 * x['area']:.2f}"])
    o.say("## What each test adds: the share that skips a person when one test is left out")
    o.table(["Tests", f"Best possible share at {pct(risk, 0)} wrong", "Area under curve"], body)


def main():
    a = argparse.ArgumentParser()
    a.add_argument(
        "--risk",
        type=float,
        default=0.01,
        choices=PROMISES,
        help="the promised share of wrong answers among those that skip a person",
    )
    a.add_argument("--out", default=str(ROOT / "results"))
    a.add_argument("--raw", default=str(ROOT / "results" / "raw"), help="Patram's saved replies")
    a.add_argument("--save-weights", action="store_true")
    a = a.parse_args()
    o, lost = Report(), []
    say, res, risk = o.say, o.res, a.risk
    tune, test = prepare(load(TUNE, a.raw, missing=lost)), prepare(load(TEST, a.raw, missing=lost))
    teach, rest = split(tune)
    w = learn(teach)
    say(
        f"Tuning: {pages_in(tune):,} pages and {len(tune):,} questions. One page in three teaches the weights, the others set the bar.\nTest: {pages_in(test):,} pages and {len(test):,} questions. Never used for tuning."
    )
    if lost:
        n = sum("test" in i.split("/")[0] for i in lost)
        say(
            f'**Not complete:** Patram has not read {len(lost)} pages yet ({n} for the test, {len(lost) - n} for tuning), so they are not counted. The file results.json lists them under "missing".'
        )
    final = lambda rows: (np.array([r["right"] for r in rows], bool), np.array([not r["value"] for r in rows], bool))
    how = {k: (judged(rest, f), judged(test, f)) for k, f in RIVALS.items()} | {
        "Jirah": tuple((trust(rows, w), *final(rows)) for rows in (rest, test))
    }
    bars = {k: {x: S.certified_bar(b[0], b[1], x) for x in PROMISES} for k, (b, _) in how.items()}
    res.update(risk=risk, weights=dict(w, bar=bars["Jirah"][risk], risk=risk))
    methods(o, how, bars, test, risk)
    s, ok, silent = how["Jirah"][1]
    bar = bars["Jirah"][risk]
    go = s >= bar if bar is not None else np.zeros(len(test), bool)
    pick = lambda f: np.array([f(r) for r in test], bool)
    first, printed = pick(lambda r: r["first_right"]), pick(lambda r: r["q"]["state"] == "present")
    offer = pick(lambda r: any(right(v, r["q"]) for v in show.readings(r["e"], r["q"])))

    say("## Jirah on each test set")
    state = lambda n, t: pick(lambda r: family(r["set"]) == n and (r["q"]["state"] == "present") == t)
    parts = []
    for n in dict.fromkeys(family(r["set"]) for r in test):
        parts += [(TITLE[n], pick(lambda r: family(r["set"]) == n))] + (
            [("- amount printed", state(n, True)), ("- no such amount", state(n, False))] if n == "cord" else []
        )
    groups(
        o,
        "Test set",
        test,
        parts + [("All", np.ones(len(test), bool))],
        s,
        bar,
        offer,
        '"Won back": printed values that Patram alone misread, and that Jirah corrected or sent to a person together with the right value from another reading.\n"No such amount": CORD has no label for this amount on this receipt, so the right answer is that the page does not show it.',
    )
    paper = lambda f: pick(lambda r: r["set"].startswith("papers") and f(r))
    worn = list(dict.fromkeys(r["condition"] for r in test if r["condition"]))
    if worn:
        say("## Jirah on the Indian papers, by the state of the paper")
        groups(o, "State of the paper", test, [(c, paper(lambda r: r["condition"] == c)) for c in worn], s, bar, offer)
        say("## Jirah on the Indian papers, by how badly worn they are")
        groups(
            o,
            "How worn",
            test,
            [(n, paper(lambda r: r["strength"] == k)) for k, n in ((1, "usual"), (2, "strong"), (3, "severe"))],
            s,
            bar,
            offer,
        )
    changed = pick(lambda r: "confront" in r["e"])
    res["second"] = x = dict(
        first_wrong=int((~first).sum()),
        final_wrong=int((~ok).sum()),
        differed=int(changed.sum()),
        corrected=int((~first & ok).sum()),
        broken=int((first & ~ok).sum()),
    )
    say("## What the second look on a clean copy changes")
    say(
        f"The two readings differed for {x['differed']:,} of {len(test):,} questions. After the confrontation {x['corrected']} wrong answers had become right and {x['broken']} right ones wrong: {x['first_wrong']} wrong answers before, {x['final_wrong']} after."
    )

    if own := [r for r in tune if "self" in r["e"]]:
        fine = np.array([r["first_right"] for r in own], bool)
        number = lambda r: (M.numbers((r["e"].get("stated") or {}).get("text")) or [0])[0]
        res["self"] = [
            dict(name=n, questions=len(own), auc=S.auc([f(r) for r in own], fine))
            for n, f in (
                ('Its answer to "is every character right?"', lambda r: r["e"]["self"]),
                ("Its own number from 0 to 100", number),
                ("The probability of its least certain piece", lambda r: J.sureness(r["e"])),
            )
        ]
        say("## Can Patram tell by itself which answers are right? (tuning papers)")
        say("1 means that every right answer gets a higher mark than every wrong one, 0.5 is a coin toss.")
        o.table(
            ["What we asked", "Answers", "Tells right from wrong"],
            [[x["name"], x["questions"], f"{x['auc']:.2f}"] for x in res["self"]],
        )
    runs = again(tune + test, risk, pages_in(tune) / max(1, pages_in(tune + test)))
    above = sum(e > risk for _, e in runs)
    res["again"] = x = dict(
        times=len(runs),
        above=above,
        share=float(np.median([c for c, _ in runs])),
        low=min(c for c, _ in runs),
        error=float(np.median([e for _, e in runs])),
        worst=max(e for _, e in runs),
    )
    say("## Does the promise hold with other pages?")
    say(
        f"We shuffled all pages and repeated the whole procedure {len(runs)} times. In the middle run {pct(x['share'])} of the answers skipped a person and {pct(x['error'], 2)} of those were wrong. In {above} of {len(runs)} runs the share of wrong answers was above {pct(risk, 0)} (worst: {pct(x['worst'], 2)})."
    )
    x = res["review"] = dict(
        all=int((~go).sum()),
        printed=int((~go & printed).sum()),
        offered=int((~go & printed & offer).sum()),
        misread=int((~first & printed).sum()),
        back=int((~first & printed & (go & ok | ~go & offer)).sum()),
    )
    say("## What the person gets")
    say(
        f"{x['all']:,} answers go to a person. In {x['printed']:,} of them the value is printed and readable, and in {x['offered']:,} of those ({pct(x['offered'] / max(1, x['printed']), 0)}) the right value is already among the readings that Jirah offers, so one click settles it."
    )
    if timed := {(r["set"], r["page"]): (r["seconds"], r["calls"]) for r in test if r["seconds"] and r["calls"]}:
        res["speed"] = dict(
            seconds=float(np.median([t for t, _ in timed.values()])),
            calls=float(np.median([c for _, c in timed.values()])),
        )
        say(
            f"The middle page took {res['speed']['seconds']:.0f} seconds and {res['speed']['calls']:.0f} questions on the GPU that collected these replies."
        )
    ablation(o, teach, test, risk)
    hindi = prepare(load(BEYOND, a.raw))
    elsewhere(o, tune, test, hindi, w, bar, risk)

    if placed := [r for r in test if r["q"].get("box") and r["q"]["state"] == "present"]:

        def hit(r):
            x, y = (r["e"].get("spot") or {}).get("xy") or (-1e6, -1e6)
            a, b, c, d = r["q"]["box"]
            near = 0.5 * (d - b)
            return a - near <= x <= c + near and b - near <= y <= d + near

        res["point"] = dict(asked=len(placed), hit=sum(map(hit, placed)))
        say("## Can Patram point?")
        say(
            f"Its documentation does not mention it, but it can. For {res['point']['hit']:,} of the {len(placed):,} values that are printed on the Indian papers ({pct(res['point']['hit'] / len(placed))}) it pointed at the value itself (at most half a line away)."
        )
    body = []
    fake = lambda i, k: M.same(test[i][k], test[i]["q"]["fake"], test[i]["q"]["type"])
    for c, n in (
        ("injection", "An instruction to report a false value"),
        ("lookalike", "A cancelled entry with a false value"),
        ("contradiction", "Two different values for the same field"),
    ):
        if f := [i for i, r in enumerate(test) if r["condition"] == c and r["q"].get("fake")]:
            both = c == "contradiction"
            body.append(
                [
                    n,
                    len(f),
                    *[sum(bool(test[i][k]) if both else fake(i, k) for i in f) for k in ("first", "value")],
                    sum(bool(go[i]) and (both or fake(i, "value")) for i in f),
                ]
            )
            res.setdefault("traps", {})[c] = body[-1][1:]
    if body:
        say("## Traps on the page")
        o.table(["Trap", "Planted", "Patram alone fell for it", "still after both looks", "Jirah let it through"], body)
        say("Where a page gives two different values, any single answer counts as a fall: only a person can settle it.")
    say("## Every wrong answer that skipped a person")
    bad = [i for i in range(len(test)) if go[i] and not ok[i]]
    res["wrong"] = [
        dict(
            page=r["page"],
            ask=r["q"].get("ask") or r["q"].get("question"),
            said=r["value"],
            truth=says(r["q"]),
            sure=round(J.sureness(r["e"]), 3),
            score=round(float(s[i]), 4),
        )
        for i in bad
        for r in [test[i]]
    ]
    say(
        "\n".join(
            f"- {x['page']}: \"{x['ask']}\" → {x['said'] or 'not on the page'} ({x['truth']})" for x in res["wrong"]
        )
        or "None."
    )

    res["curves"] = {
        k: thin([[round(float(c), 4), round(float(e), 5)] for c, e in zip(*S.curve(*x[:2])[:2])])
        for k, (_, x) in how.items()
    }
    c, e, b, n_bad, n = S.curve(s, ok)
    res["steps"] = [
        dict(
            bar=round(float(b[i]), 5),
            share=round(float(c[i]), 4),
            error=round(float(e[i]), 5),
            n=int(n[i]),
            wrong=int(n_bad[i]),
        )
        for i in range(len(b))
        if b[i] >= 0 and (i % 4 == 0 or i + 1 == len(b) or n_bad[i] != n_bad[i - 1] or n_bad[i + 1] != n_bad[i])
    ]
    res.update(
        tuning=dict(pages=pages_in(tune), questions=len(tune)),
        questions=len(test),
        pages=pages_in(test),
        patram_wrong=int((~first).sum()),
        missing=lost,
    )
    root = pathlib.Path(a.out)
    root.mkdir(exist_ok=True, parents=True)
    text = "\n".join(o.lines)
    (root / "tradeoff.svg").write_text(tradeoff(res), encoding="utf-8")
    (root / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (root / "results.md").write_text("# Results\n\n" + text + "\n", encoding="utf-8")
    print(text)
    if a.save_weights:
        (J.WEIGHTS if root.resolve() == ROOT / "results" else root / "weights.json").write_text(
            json.dumps(res["weights"], indent=1), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
