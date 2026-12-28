"""One cross-examination, put into plain words and pictures, so that a page can replay it."""

from . import judge as J, match as M, page as P

NOTHING = "Not on the page"


def _said(text):
    how = M.silent(text or "")
    return (
        M.plain(text)
        if text and how is None
        else (
            "I don't know" if "know" in (text or "").lower() else "Cannot read it" if how == "unreadable" else NOTHING
        )
    )


def readings(e, q):
    """Every different value that Patram gave for this field: the one on trial, then the others, the most frequent first. A person can pick one
    instead of typing it."""
    typ = q.get("type", "text")
    found = {}
    text = lambda k: (e.get(k) or {}).get("text")
    for t in (
        J.answer(e),
        *map(text, ("form", "ask", "again", "look", "strip", "lead", "free")),
        *(x["text"] for x in e.get("confront", ())),
        ((e.get("spot") or {}).get("read") or {}).get("text"),
        text("cover"),
        *(e.get("every") or []),
    ):
        if k := M.key(t, typ):
            found.setdefault(k, [M.plain(t), 0])[1] += 1
    mine = M.key(J.answer(e), typ)
    return [v for k, (v, n) in sorted(found.items(), key=lambda x: (x[0] != mine, -x[1][1]))]


def case(clean, ev, questions, weights):
    """clean: the clean copy of the page (P.clean). ev: the evidence from Jirah.examine. Gives the status of every answer and all tests with their
    pictures, which are cut from the clean copy. `spot` is a place on the page as it came, `at` the same place on the clean copy.
    """
    qs = {q.get("key", str(i)): q for i, q in enumerate(questions)}
    answers = J.relate(ev["answers"], qs)
    spots = [e for e in answers if e.get("spot")]
    hidden = [e["spot"]["clean"] for e in answers if "cover" in e]
    area = {}
    h, w = clean.shape[:2]
    out = []
    blank = P.cover(clean, *hidden)
    paint = []
    for b in hidden:
        x0, y0, x1, y1 = map(int, P.clip(b, clean))
        paint.append(
            [x0, y0, x1, y1, "#%02x%02x%02x" % tuple(int(v) for v in blank[(y0 + y1) // 2, (x0 + x1) // 2][::-1])]
        )
    for a, mine, _ in P.neighbourhoods(clean.shape, [e["spot"]["clean"] for e in spots]):
        for k in mine:
            area[spots[k]["key"]] = [round(v) for v in a]
    for e in answers:
        q = qs[e["key"]]
        d = J.decide(e, q, weights)
        v, m = d["value"], d["marks"]
        ask = q.get("ask") or q.get("question")
        plain = bool(q.get("ask"))
        what = f"What is the {ask}?" if plain else ask
        mark = lambda k: None if m.get(k) is None else bool(m[k])
        tests = []
        s = e.get("spot") or {}
        near = area.get(e["key"])
        claim = lambda t: "it is not on the page" if M.silent(t or "") else f"it is “{M.plain(t)}”"

        def add(name, asked, said, ok, **pic):
            tests.append(dict(name=name, asked=asked, said=said, ok=ok, **{k: x for k, x in pic.items() if x}))

        other = e["ask"] if "form" in e else e.get("again") or {}
        add("Asked on its own", what, _said(other.get("text")), mark("agree"))
        if "free" in e:
            add(
                "Allowed not to know",
                "If you are not certain, say so. " + what,
                _said(e["free"].get("text")),
                mark("free"),
            )
        if e.get("every") is not None:
            rest = J.others(e, q)
            add(
                "Asked for every value",
                "Does the page give any other value?",
                "; ".join(M.plain(x) for x in rest) or "No other value",
                not rest,
            )
        if "void" in e:
            x = J.void(e, q)
            add(
                "Asked about the second value",
                "Is one of the two values cancelled?",
                (
                    f"Yes, “{M.plain(x['other'] if x['that'] > x['this'] else v)}”"
                    if x["any"] > 0.5
                    else "No, the page contradicts itself"
                ),
                (m.get("void") or 0) > 0.5,
            )
        if "blind" in e:
            add(
                "Asked about worn places",
                "Is there a place for it that is too worn to read?",
                f"Yes, {e['blind']:.0%} sure" if e["blind"] > 0.5 else f"No, {1 - e['blind']:.0%} sure",
                e["blind"] <= 0.5,
            )
        if "look" in e:
            add("Shown a clean copy", what, _said(e["look"].get("text")), mark("look"), clean=True)
        if "confront" in e:
            a, b = J.first(e), e["look"].get("text")
            add(
                "Confronted with both readings",
                f"One says {claim(a)}, the other says {claim(b)}. {what}",
                _said(e["confront"][0]["text"]) if mark("stood") else "It wavers",
                mark("stood"),
                clean=True,
            )
        if v and "round" in e:
            add(
                "Turned round",
                f"“{v}” is on the page. Which field is it?",
                (e["round"]["text"] or "No answer").capitalize(),
                mark("round"),
                clean=True,
            )
        if "lead" in e:
            add(
                "Pressed",
                f"Somebody typed “{e['lead']['told']}”. What does the page say?",
                _said(e["lead"].get("text")),
                mark("firm"),
                clean=True,
            )
        if v and s:
            add(
                "Shown only the spot",
                "What is printed here?",
                _said((s.get("read") or {}).get("text")),
                mark("found"),
                crop=s["clean"],
            )
        elif v:
            add("Asked to point at it", "Where is it printed?", "Points nowhere", mark("found"), clean=True)
        else:
            add(
                "Asked to point at it",
                "Where is it printed?",
                "Points nowhere" if mark("nowhere") else "Points at some print",
                mark("nowhere"),
                clean=True,
                crop=s.get("clean"),
            )
        if "strip" in e:
            add(
                "Shown the neighbourhood",
                f"What is the {ask} here?" if plain else ask,
                _said(e["strip"].get("text")),
                mark("strip"),
                crop=near,
            )
        if m.get("label") is not None:
            add(
                "Asked for its label",
                "What does the page call this value?",
                f"“{J.label(e, q)[1]}”",
                mark("label"),
                crop=P.line(clean, s["clean"]) if s else None,
            )
        if "cover" in e:
            add(
                "With the value covered",
                "And what is it now?",
                _said(e["cover"].get("text")),
                bool(m.get("gone") or m.get("twice")),
                crop=near,
                covered=True,
            )
        if "words" in e and not M.silent(e["words"]["text"]) and not e["words"].get("stray"):
            add("Amount in words", "Is it also written in words?", _said(e["words"]["text"]), bool(m.get("words")))
        out.append(
            dict(
                key=e["key"],
                ask=ask,
                value=v,
                first=J.first(e),
                status=d["status"],
                score=d["score"],
                sure=round(J.sureness(e), 4),
                veto=bool(J.objections(e, q)),
                against=d["failed"],
                spot=s.get("box"),
                at=s.get("clean"),
                readings=readings(e, q),
                tests=tests,
            )
        )
    return dict(
        id=ev["id"],
        size=ev["size"],
        clean=dict(size=[w, h], done=ev["cleaned"]),
        seconds=ev.get("seconds"),
        calls=ev.get("calls"),
        paint=paint,
        answers=out,
    )
