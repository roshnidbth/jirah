"""Weigh the evidence and give each answer a status: accept, review or abstain.

Two small weighted sums do the weighing: one for "here is the value", one for "the page does not show it". Before they see any example, every
test counts the same, an answer that fails all tests is wrong and one that passes them all is right. Then the weights are learned on tuning
pages. No weight may point the wrong way: passing a test can never lower the score. A few findings always send an answer to a person.
"""

import json
import math
import pathlib

import numpy as np

from . import match as M, rules as R, stats as S

VALUE = dict(
    sure=1,
    both=1,
    first=1,
    look=1,
    stood=1,
    agree=1,
    free=1,
    there=1,
    round=1,
    firm=1,
    found=1,
    clear=1,
    strip=1,
    label=1,
    gone=1,
    twice=1,
    words=1,
    rival=-1,
    void=1,
    changed=-1,
    shared=-1,
    unclear=-1,
)
SILENT = dict(
    sure=1,
    both=1,
    first=1,
    look=1,
    stood=1,
    agree=1,
    free=1,
    firm=1,
    strip=1,
    nowhere=1,
    there=-1,
    blind=-1,
    listed=-1,
    unclear=-1,
)
PASS = dict(
    look="reads the same on a clean copy of the page",
    stood="keeps to this answer when it is confronted with both readings",
    agree="gives the same answer when asked in another way",
    free="keeps to this answer when it may say that it does not know",
    round="knows which field it is when it only sees the value",
    firm="corrects a wrong value back to this one",
    found="this value is printed at the spot it points to",
    strip="reads the same when it only sees that part of the page, enlarged",
    label="",
    gone="the value is gone when that spot is covered",
    twice="the value is printed in a second place too",
    words="agrees with the amount in words",
    void="the other value on the page is marked as cancelled",
    nowhere="points to nothing on the page",
)
FAIL = dict(
    first="read something else on the page as it came",
    look="reads something else on a clean copy of the page",
    stood="wavers when it is confronted with both readings",
    agree="gives another answer when asked in another way",
    free="does not keep to this answer when it may say that it does not know",
    round="takes this value for another field when it only sees the value",
    firm="does not correct a wrong value back to this one",
    found="this value could not be read at the spot it points to",
    strip="reads something else when it only sees that part of the page, enlarged",
    gone="still gives this answer when that spot is covered",
    rival="the page gives another value for this too",
    label="",
    listed="lists a value for it when asked for every value on the page",
    blind="there may be a place for it that is too worn to read",
    changed="gives another value when that spot is covered",
    shared="another field of this page has the same value",
    unclear="marks the print as hard to read",
    nowhere="says it is not on the page, but points to a place",
    there="is not sure whether the page prints it at all",
)
WEIGHTS = pathlib.Path(__file__).with_name("weights.json")
READ = dict(
    first="form", look="look", agree="ask", free="free", firm="lead", strip="strip"
)  # the reading behind a test
WORST = dict(
    sure=-0.2,
    both=-0.8,
    clear=-0.6,
    void=-1.0,
    stood=-0.9,
    label=-0.9,
    there=-0.9,
    **{k: -0.9 for k in READ},
)  # what a failed test looks like, where that is not simply 0


def logit(p):
    p = min(max(p or 0.0, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p)) / 4.6


def reading(e, k):
    """The reply behind a test. A question without a form was asked twice in words."""
    return e.get(k if "form" in e else dict(form="ask", ask="again").get(k, k)) or {}


def first(e):
    """What Patram alone says: the value in the form it filled in. If it left the field empty, the answer it gave when asked for this value alone."""
    f, a = ((e.get(k) or {}).get("text") or "" for k in ("form", "ask"))
    return M.plain(f) if not M.silent(f) else "" if M.silent(a) else M.plain(a)


def answer(e):
    """The value on trial: the first answer, or another reading that Patram kept to after a second look."""
    return e.get("value", first(e))


def sureness(e):
    """How sure Patram was of the least certain piece of its first answer."""
    f, a = e.get("form") or {}, e["ask"]
    return (
        f["low"] or 0.01
        if not M.silent(f.get("text") or "") or (M.silent(a["text"]) and f.get("low"))
        else min(a["low"], a.get("end", 1.0))
    )


def relate(answers, questions):
    """What only shows when all answers of a page are compared: does a value belong to another field? Adds the findings to the evidence."""
    qs = [questions[e["key"]] for e in answers]
    vals = [answer(e) for e in answers]
    asks = [M.squash(q.get("ask") or "") for q in qs]
    names = [q.get("ask") or q.get("question") or "" for q in qs]
    whole = lambda v: math.floor(n[0]) if (n := M.numbers(v)) else None
    for i, (e, q) in enumerate(zip(answers, qs)):
        if "words" in e:
            w = M.from_words(e["words"]["text"])
            e["words"]["stray"] = (
                w is not None
                and w != whole(vals[i])
                and w in [whole(v) for j, v in enumerate(vals) if j != i and qs[j].get("type") in ("money", "number")]
            )  # it slipped into the next line of a table
        typ = q.get("type", "text")
        for x in (e.get("label"), e.get("called")):
            if x and "fits" in x:
                # does the label have a word of this field's name, and of no other name more?
                part = [M.shared(M.label(x["text"], vals[i], typ), n) for n in names]
                x["named"] = part[i] == max(part) > 0
        if "round" in e:
            j = asks.index(k) if (k := M.squash(e["round"]["text"])) in asks else None
            e["round"]["ok"] = j == i or (j is not None and M.same(vals[j], vals[i], typ))
        e["shared"] = [
            o.get("ask") or o.get("question")
            for j, o in enumerate(qs)
            if j != i and vals[i] and M.same(vals[j], vals[i], typ)
        ]
    return answers


def others(e, q):
    """Values that the page gives for this field besides the answer. The same misreading as in the first answer, which the second look has already
    corrected, is not another value."""
    typ = q.get("type", "text")
    v = answer(e)
    all_ = [x for x in e.get("every") or [] if M.key(x, typ)]
    once = v and len({M.key(x, typ) for x in all_}) == 1
    return [x for x in all_ if not M.same(x, v, typ) and not (once and M.same(x, first(e), typ))]


def void(e, q):
    """Is one of two values cancelled? `this` is the answer and `that` the other one, whichever of them Patram gave first."""
    x = e.get("void") or {}
    return (
        dict(x, other=x["own"], this=x["that"], that=x["this"])
        if "own" in x and M.same(x["other"], answer(e), q.get("type", "text"))
        else x
    )


def torn(e, q):
    """Does the page give two different values for this field, without marking one of them as cancelled?"""
    x = void(e, q)
    return len({M.key(v, q.get("type", "text")) for v in e.get("every") or []} - {""}) > 1 and not (
        x.get("any", 0) > 0.5 and x["that"] > x["this"]
    )


def evidence(e, q):
    """Turn the replies into marks. 1 is a passed test and 0 a failed one; None means that this test could not be run."""
    typ = q.get("type", "text")
    v = answer(e)
    said = lambda k: reading(e, k).get("text")
    quiet = lambda k: M.silent(said(k) or "") is not None
    good = lambda t: M.same(t, v, typ) if v else M.silent(t or "") is not None
    spot = e.get("spot") or {}
    own = sureness(e) if M.same(first(e), v, typ) or not (first(e) or v) else 0.0
    second = reading(e, "ask")
    m = dict(
        sure=logit(
            max(0.01, own, *[x["low"] or 0 for x in (e.get("look"), *e.get("confront", ())) if x and good(x["text"])])
        ),
        both=logit(max(0.02, min(own, (second.get("low") or 0) if good(second.get("text")) else 0))),
        unclear=float(any(M.unclear(said(k)) for k in ("ask", "form"))),
        stood=float(all(good(x["text"]) for x in e["confront"])) if "confront" in e else None,
        **{k: float(good(said(r))) if reading(e, r) else None for k, r in READ.items()},
    )
    if "there" in e:
        m["there"] = float((e["there"] > 0.5) == bool(v)) if v else float(e["there"] > 0.5)
    if not v:
        return "silent", dict(
            m,
            nowhere=float(not spot.get("ink")),
            blind=e.get("blind"),
            listed=None if e.get("every") is None else float(bool(others(e, q))),
        )
    here = bool(spot.get("found"))
    hid = "cover" in e
    again = hid and good(said("cover"))
    x = void(e, q)
    w = M.from_words(said("words") or "") if "words" in e and not quiet("words") else None
    n = M.numbers(v)
    m.update(
        round=float(e["round"].get("ok", False)) if "round" in e else None,
        found=float(here),
        clear=logit((spot.get("read") or {}).get("low")) if here else logit(0.05),
        gone=float(hid and quiet("cover")),
        twice=float(again and bool((e.get("second") or {}).get("found"))),
        changed=float(hid and not again and not quiet("cover")),
        shared=float(bool(e.get("shared"))),
        rival=None if e.get("every") is None else float(bool(others(e, q))),
        words=float(w is not None and bool(n) and abs(w - math.floor(n[0])) < 1),
    )
    m["label"] = None if (fit := label(e, q)[0]) is None else float(fit > 0)
    m["void"] = 0.0 if not m["rival"] or not x else x["any"] if x["that"] > x["this"] else -x["any"]
    return "value", m  # one of the two values is cancelled: is it the other one or this one?


def label(e, q):
    """The printed label that fits this field best, and how well: from -1 (it stands for something else) to 1, or None if Patram saw no label.

    A label that has a word of this field's name fits. For any other label, Patram has said what it means.
    """
    seen = [x for k in ("label", "called") if "fits" in (x := e.get(k) or {})]
    fit = lambda x: 1.0 if x.get("named") else x["means"] + x["fits"] - 1
    best = max(seen, key=fit, default=None)
    return (fit(best), M.label(best["text"], answer(e), q.get("type", "text"))) if best else (None, "")


def marks(e, q):
    """The same findings as numbers for the sums. A reading that agrees counts as much as Patram was sure of it, and so does one that disagrees."""
    typ = q.get("type", "text")
    v = answer(e)
    kind, m = evidence(e, q)
    weigh = lambda x, ok: (x.get("low") or 0.0) * (1 if ok else -1)
    good = lambda t: M.same(t, v, typ) if v else M.silent(t or "") is not None
    return kind, dict(
        m,
        **{k: None if m[k] is None else weigh(reading(e, r), m[k]) for k, r in READ.items()},
        **(dict(label=label(e, q)[0]) if v else {}),
        there=2 * e["there"] - 1 if "there" in e else None,
        stood=(
            1.0 if "confront" not in e else sum(weigh(x, good(x["text"])) for x in e["confront"]) / len(e["confront"])
        ),
    )


def corrected(e, q):
    """Does Patram clearly read another value when it sees only this part of the page, straight and enlarged, with the label in view?"""
    s, v = e.get("strip") or {}, answer(e)
    t = s.get("text") or ""
    return bool(v and t) and not M.silent(t) and not M.same(t, v, q.get("type", "text")) and (s.get("low") or 0) >= 0.8


def objections(e, q):
    """Findings that always send the answer to a person, whatever the score."""
    typ = q.get("type", "text")
    v = answer(e)
    out = []
    if v and R.shape(q.get("ask"), v, typ) is False:
        out.append("this is not a valid value for this kind of field")
    if M.foreign(v):
        out.append("this is not in Latin letters, and Jirah was never tuned on such values")
    if v and torn(e, q):
        out.append("the page gives two different values for this")
    if corrected(e, q):
        out.append(f'clearly reads "{M.plain(e["strip"]["text"])}" when it only sees that part of the page, enlarged')
    if (
        v
        and "words" in e
        and not M.silent(e["words"]["text"])
        and not e["words"].get("stray")
        and (e["words"]["low"] or 0) >= 0.5
    ):  # below that, Patram makes words up on worn paper
        w = M.from_words(e["words"]["text"])
        n = M.numbers(v)
        if w is not None and n and abs(w - math.floor(n[0])) >= 1:
            out.append(f'the page also says "{e["words"]["text"]}" in words')
    return out


def score(kind, marks, weights):
    w = weights[kind]
    z = w["bias"] + sum(w["w"][k] * (w["missing"][k] if marks[k] is None else marks[k]) for k in w["w"])
    return 1 / (1 + math.exp(-z))


def solve(X, y, sign, start, ridge, rounds=60):
    """Logistic regression with Newton's method. A weight never crosses zero to the wrong side; `ridge` pulls it towards `start`."""
    pen = np.append(np.full(X.shape[1] - 1, float(ridge)), 1e-6)
    w = start.copy()
    cost = lambda w: float(np.logaddexp(0, -(2 * y - 1) * (X @ w)).sum() + 0.5 * (pen * (w - start) ** 2).sum())
    now = cost(w)
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + pen * (w - start)
        free = ~(
            (sign != 0) & (w * sign <= 0) & (g * sign >= 0)
        )  # a weight at zero that is pushed the wrong way stays there
        if np.abs(g[free]).max(initial=0) < 1e-6:
            break
        A = X[:, free]
        d = np.zeros_like(w)
        d[free] = -np.linalg.solve((A * (p * (1 - p))[:, None]).T @ A + np.diag(pen[free] + 1e-9), g[free])
        t = 1.0
        while t > 1e-8 and cost(new := np.where((w + t * d) * sign < 0, 0, w + t * d)) > now:
            t /= 2
        then = cost(new)
        done = now - then < 1e-10 * (1 + abs(now))
        w, now = (new, then) if then <= now else (w, now)
        if done:
            break
    return w


def fit(rows, signs, ridge=1.0, start=0.5):
    """Learn one weighted sum. rows: [(marks, right?)]. With few examples the weights stay near `start`, where every test counts the same. Two
    made-up examples are added, twice each: an answer that fails every test is wrong, and one that passes them all is right.
    """
    names = list(signs)
    missing = {k: float(np.mean([m[k] for m, _ in rows if m[k] is not None] or [0.5])) for k in names}
    X = np.array([[missing[k] if m[k] is None else m[k] for k in names] + [1.0] for m, _ in rows])
    y = np.array([float(r) for _, r in rows])
    sign = np.array([signs[k] for k in names] + [0.0])
    ends = np.array(
        [[WORST.get(k, 0) if signs[k] > 0 else 1 for k in names] + [1.0], [float(signs[k] > 0) for k in names] + [1.0]]
        * 2
    )
    w = solve(np.vstack([X, ends]), np.append(y, [0, 1] * 2), sign, start * sign, ridge)
    return dict(
        w={k: round(float(x), 4) for k, x in zip(names, w)},
        bias=round(float(w[-1]), 4),
        missing={k: round(x, 4) for k, x in missing.items()},
    )


def load(path=WEIGHTS):
    return json.loads(pathlib.Path(path).read_text())


def failed(k, m, e):
    """Did the answer fail this test? The sums above use the numbers; this is only for the reasons shown to a person."""
    x = m[k]
    if x is None or k not in FAIL:
        return False
    if k == "rival":
        return x == 1 and m["void"] <= 0.5
    if k == "blind" or k == "there" and "nowhere" in m:
        return x > 0.5
    if k == "gone":
        return x == 0 and "cover" in e and not m["twice"] and not m["changed"]
    return (
        x == 1 if k in ("changed", "shared", "unclear", "listed") else x == 0
    )  # `first` is told only when a second look changed the answer


def why(k, e, q, good):
    """A passed or failed test in plain words."""
    if k == "label":
        t = label(e, q)[1]
        return (
            f"the page calls it “{t}”, which fits this field"
            if good
            else f"the page calls it “{t}”, which is something else"
        )
    if k == "there" and not answer(e):
        return "says that the page does print such a value"
    return (PASS if good else FAIL)[k]


def decide(e, q, weights):
    """Status, value, score and the reasons in plain words."""
    kind, m = evidence(e, q)
    s = score(*marks(e, q), weights)
    no = objections(e, q)
    v = answer(e)
    ok = not no and s >= weights["bar"]
    return dict(
        status=("accept" if v else "abstain") if ok else "review",
        value=v,
        score=round(s, 4),
        passed=[
            why(k, e, q, True)
            for k, x in m.items()
            if k in PASS and x is not None and (x > 0.5 if k == "void" else x == 1)
        ],
        failed=no
        + [
            why(k, e, q, False)
            for k in m
            if failed(k, m, e) and not (k == "rival" and torn(e, q)) and not (k == "strip" and corrected(e, q))
        ],
        marks=m,
    )
