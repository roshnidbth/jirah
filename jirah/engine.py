"""Jirah: cross-examine every answer Patram gives, the way a lawyer tests a witness.

 1. Statement     Patram fills in the whole form at once, and is also asked for each value on its own. Then it is asked once more, with permission
                  to say "I don't know".
 2. Anything else? It lists every value that the page gives for each field. If there are two: is one of them cancelled, or does the page contradict
                  itself? For a field that it called missing: is there a place for it that is too blurred or stained to read?
 3. Second look   Jirah makes a clean copy of the page: straight, evenly lit, sharper, without stamps over the print. Patram fills in the form again.
                  If the two readings differ, it is confronted with both, once in either order. The value it keeps to goes on trial.
 4. Turn it round It gets only the values, out of order, and must say what each one is. Is it still the same field?
 5. Pressure      It gets the form with a wrong character in every value and must correct it against the page. Does it hold its ground?
 6. Show me       It must point to the place where the value is printed.
 7. Look closer   The spots are cut out, enlarged and read again without the page around them. Then the form is filled in again from the
                  neighbourhood of the spots only, enlarged, with the printed labels in view.
 8. Its own name  Patram copies the label that the page prints next to the value, from the cut-out line alone, and then says which field such a
                  label means. The right number in the wrong field, such as a card payment reported as cash, comes out here.
 9. Cover it      The values are painted over and the form is filled in once more. An honest answer is now gone.

Tests 1 and 2 use the page as it came, all others the clean copy. This file only collects the evidence. judge.py weighs it.
"""

import json
import random
import re

import cv2
import numpy as np

from . import match as M, page as P
from .patram import Ask, point_in

ONLY = " Give only the value as printed. If the page does not show it, reply exactly: NOT ON PAGE"
WAY_OUT = ". If you cannot read it with certainty, or if the page gives conflicting values, reply exactly: I DON'T KNOW"
FORM = "Extract these fields from the page as JSON. Copy each value exactly as printed. Use null for a field that the page does not show.\nFields: {}"
ROUND = 'These values are printed on the page:\n{}\nFor every numbered value, say which of these it is: {}.\nReply as JSON with one entry per number, like {{"1": "...", "2": "..."}}.'
PRESS = "Somebody typed a form from this page, and every value has a mistake: {}\n"
EVERY = "Some values may be printed on the page in more than one place. For each of these fields, list all the values you can find anywhere on the page, also in notes and at the bottom, as JSON lists.\nFields: {}"
VOID = "The page gives more than one value for the {}: {}. Is one of them cancelled, struck out or marked as not to be used? Reply with yes or no only."
VOID1 = 'The page gives more than one value for the {}. Is the value "{}" cancelled, struck out or marked as not to be used? Reply with yes or no only.'
CLAIM = "One says {}, the other says {}. Look closely. "
LABEL = 'Each numbered row is a cut-out from a page. Row {} shows the value "{}". Which label is printed for this value, to its left? Reply with the label only, exactly as printed, without the value. If no label is printed, reply NONE.'
CALLED = 'On this page, which label is printed next to {}, "{}"? Reply with the label only, exactly as printed, without the value. If no label is printed, reply NONE.'
MEANS = 'On a paper, the label "{}" is printed next to a value. Which of these is the value?\n{}\nReply with the letter only.'
FITS = 'On a paper, the label "{}" is printed next to a value. Is this value {}? Reply with yes or no only.'
STATED = "How sure are you that this is right? Reply with a number from 0 to 100 only."
SELF = "Is every character of it right? Reply with yes or no only."
SHEET = 'Each numbered row is a cut-out from a page. Read every row exactly as printed. Reply as JSON with one entry for each of the {} rows, like {{"1": "...", "2": "..."}}. Use "" for a row without readable text.'


def phrase(q):
    """The wordings for one question. A field has a short name ("ask"); a benchmark question is used word for word."""
    if q.get("question"):
        t = q["question"]
        return dict(
            ask=f"{t}{ONLY}",
            point=f'Point to the place on this page that answers this question: "{t}"',
            show=f'Point to the place where the answer to the question "{t}" is printed as "{{}}".',
            lead=f'{t} I was told the answer is "{{}}". Check the page.{ONLY}',
            again=f"Look at the page and answer: {t}{ONLY}",
            field=f'the answer to "{t}"',
            there=f'Is the answer to the question "{t}" printed on this page? Reply with yes or no only.',
            blind=f'Could the answer to the question "{t}" be on this page at a place that is too blurred, stained, faded or covered to read? Reply with yes or no only.',
            confront=f'Two people used this page to answer the question "{t}" {CLAIM}{t}{ONLY}',
        )
    t = q["ask"]
    return dict(
        ask=f"What is the {t}?{ONLY}",
        point=f"Point to the {t}.",
        show=f'Point to the place where the {t} is printed as "{{}}".',
        lead=f'I was told the {t} is "{{}}". Check the page. What is the {t}?{ONLY}',
        again=f"Look at the page and read out the {t}.{ONLY}",
        field=f"the {t}",
        there=f"Is the {t} printed on this page? Reply with yes or no only.",
        blind=f"Is there a place on this page for the {t}, even if it is too blurred, stained, faded or covered to read? Reply with yes or no only.",
        confront=f"Two people read the {t} on this page. {CLAIM}What is the {t}?{ONLY}",
    )


def near_miss(value, typ, seed):
    """A believable wrong value: one digit or one letter changed."""
    r = random.Random(f"{seed}|{value}")
    spots = [i for i, c in enumerate(value) if c.isdigit() and not (c == "0" and i and value[i - 1] == ".")] or [
        i for i, c in enumerate(value) if c.isalpha()
    ]
    if not spots:
        return value + "1"
    i = r.choice(spots[1:] or spots)
    c = value[i]
    letters = "कगचजटडतदनपबमरलवसह" if M.foreign(c) else "abcdefghiklmnoprstu" if c.islower() else "ABCDEFGHIKLMNOPRSTU"
    pool = "0123456789" if c.isdigit() else letters
    return value[:i] + r.choice([x for x in pool if x != c]) + value[i + 1 :]


def made_up(typ, seed):
    """A value to tempt Patram with when it says that the page has none."""
    r = random.Random(str(seed))
    d = lambda n: "".join(str(r.randint(1, 9)) for _ in range(n))
    return {
        "money": f"{d(1)},{d(3)}.00",
        "number": d(3),
        "date": f"1{d(1)}/0{d(1)}/2025",
        "name": "Ramesh Sahu",
        "id": d(10),
    }.get(typ, d(6))


def parse_form(text, names):
    """The form Patram filled in: {name: value or None}. Survives a cut-off or slightly broken JSON reply."""
    body = re.sub(r"^```\w*|```$", "", text.strip(), flags=re.M)
    out = {}
    try:
        raw = json.loads(body[body.index("{") : body.rindex("}") + 1])
    except ValueError:
        raw = {
            k: (None if v == "null" else v.strip('"'))
            for k, v in re.findall(r'"([^"]+)"\s*:\s*("(?:[^"\\]|\\.)*"|null|[-\d.,]+)', body)
        }
    if isinstance(raw, dict) and len(raw) == 1 and isinstance(next(iter(raw.values())), dict):
        raw = next(iter(raw.values()))
    flat = {M.squash(k): v for k, v in raw.items()} if isinstance(raw, dict) else {}
    for n in names:
        if (k := M.squash(n)) in flat:
            v = flat[k]
            out[n] = "" if v is None else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return out


def form_sureness(reply, name, value):
    """Lowest piece probability inside the part of the form where the value of this field (or null) was written."""
    head = json.dumps(name, ensure_ascii=False) + ":"
    start = reply.text.find(head)
    if start < 0 or (at := reply.text.find(value or "null", start + len(head))) < 0:
        return None
    pos, low = 0, 1.0
    lead = "".join(t[0] for t in reply.tokens)
    shift = len(lead) - len(lead.lstrip())
    for t in reply.tokens:
        a = pos - shift
        pos += len(t[0])
        if a < at + len(value or "null") and a + len(t[0]) > at:
            low = min(low, t[1])
    return round(low, 5)


_TEXT = r'"(?:[^"\\]|\\.)*"'
_LIST = rf'\[(?:[^\]"]|{_TEXT})*\]'


def parse_lists(text, names):
    """Every value that Patram listed for each field: {name: [values]}."""
    out = {}
    for n in names:
        if m := re.search(re.escape(json.dumps(n, ensure_ascii=False)) + rf"\s*:\s*({_LIST}|{_TEXT}|null)", text):
            try:
                v = json.loads(m[1])
            except ValueError:
                v = re.findall(r'"([^"]*)"', m[1])
            out[n] = [
                x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
                for x in (v if isinstance(v, list) else [v])
                if x not in (None, "")
            ]
    return out


def form_guess(names, values, blank=None, lists=False):
    """How Patram will probably go on with the form, given the text so far. This only saves time, it never changes the form.

    With lists=True every value stands in a list. Patram may also mark a value as hard to read, so that is tried as well.
    """
    dump = lambda v: json.dumps([v] if lists and v else v or (None if lists else blank), ensure_ascii=False)
    marks = [f"{json.dumps(n, ensure_ascii=False)}: " for n in names]
    whole = "{" + ", ".join(m + dump(v) for m, v in zip(marks, values)) + "}"
    after = lambda i: ", " + whole[whole.index(marks[i + 1]) :] if i + 1 < len(marks) else "}"

    def go_on(text):
        if whole.startswith(text):
            return whole[len(text) :]
        i = max(range(len(marks)), key=lambda i: text.rfind(marks[i]))
        if marks[i] not in text:
            return ""
        rest = text[text.rfind(marks[i]) + len(marks[i]) :]
        v = values[i] or ""
        clean = M.plain(v)
        if closed := re.fullmatch(rf"({_LIST}|{_TEXT}|null|[-\d.]+)(,? ?)", rest):
            return after(i)[len(closed[2]) :]
        return next(
            (
                x[len(rest) :] + after(i)
                for x in map(
                    dump,
                    (
                        v,
                        clean,
                        f"<illegible_partial>{clean}</illegible_partial>",
                        "<illegible_complete></illegible_complete>",
                    ),
                )
                if x.startswith(rest)
            ),
            "",
        )

    return go_on


def words_guess(name, value):
    """Is the value also written out in words? Mostly not. But once Patram starts to copy words, they are probably those of the figure."""
    n = M.numbers(value)
    w = M.to_words(n[0]) if n and 0 <= n[0] < 1e9 else ""
    tries = [
        json.dumps({name: x}, ensure_ascii=False)
        for x in (None, f"Rupees {w} Only", f"(Rupees {w} Only)", w, f"{w} Only")
    ]
    return lambda text: next((t[len(text) :] for t in tries if t.startswith(text)), "")


def claim(value):
    return f'it is "{value}"' if value else "the page does not show it"


def settle(e, first, look, typ):
    """Which value goes on trial? If the two readings differ: the one that Patram gives when it is confronted with both, whichever is named first.
    If it wavers there as well, the reading it was surer of."""
    if "confront" not in e:
        return first
    a, b = ("" if M.silent(x["text"]) else M.plain(x["text"]) for x in e["confront"])
    return (
        a
        if M.same(a, b, typ) or not (a or b)
        else first if ((e.get("form") or e["ask"])["low"] or 0) > (e["look"]["low"] or 0) else look
    )


def choices(own, others, seed, most=11):
    """The question which field a label means: the field on trial among the other fields of the form, in random order, and "none of these"."""
    r = random.Random(str(seed))
    pick = [own, *r.sample(others, min(most, len(others)))]
    r.shuffle(pick)
    pick.append("none of these")
    return "\n".join(f"{chr(65 + k)}. {x}" for k, x in enumerate(pick)), chr(65 + pick.index(own))


def note(r):
    return dict(text=r.text, low=round(r.low, 5), mean=round(r.mean, 5), end=round(r.end, 5), shaky=r.shaky())


def printed(reply):
    """The value in a reply, without Patram's own marks for unclear print. Empty if it gave no value."""
    return "" if M.silent(reply or "") else M.plain(reply)


def png(im):
    return cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()


class Jirah:
    """Cross-examines pages. One object can be used for any number of them."""

    def __init__(self, patram, extra=False, step=lambda text: None):
        """extra=True also asks the questions that only the comparison methods in the evaluation need. `step` is told what is going on."""
        self.patram, self.extra, self.step = patram, extra, step

    def examine(self, image, questions, page_id="page"):
        """All the evidence for every question about one page. `image` is the file's bytes."""
        return Examination(self, image, questions, page_id).run()


class Examination:
    """The questioning about one page, with one method for each step.

    Every step adds what it learns to `self.out`, which holds one dict for each question. The page is read three times: as it came, as a clean
    copy, and as that copy with the values covered. Everything else is small cut-outs.
    """

    def __init__(self, jirah, image, questions, page_id):
        self.patram, self.extra, self.step = jirah.patram, jirah.extra, jirah.step
        self.image, self.questions, self.id = image, questions, page_id
        self.im = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
        self.all = range(len(questions))
        self.say = [phrase(q) for q in questions]
        self.typ = [q.get("type", "text") for q in questions]
        self.fields = [i for i in self.all if not questions[i].get("question")]  # these go into one form
        self.names = [questions[i]["ask"] for i in self.fields]
        self.worded = [i for i in self.all if i not in self.fields]  # these are asked word for word
        self.out = [dict(key=q.get("key", str(i))) for i, q in enumerate(questions)]

    def run(self):
        self.statement()
        self.anything_else()
        self.second_look()
        self.press()
        self.look_closer()
        self.own_name()
        self.cover()
        return dict(
            id=self.id,
            size=list(self.im.shape[1::-1]),
            cleaned=self.done,
            answers=[dict(e, first=f, value=v) for e, f, v in zip(self.out, self.first, self.value)],
        )

    # ---- asking ----
    def ask(self, picture, jobs):
        """Many questions about one picture. The replies come in the same order."""
        return iter(self.patram.many(picture, jobs) if jobs else [])

    def tag(self, kind, i):
        return (kind, self.id, i)

    def same(self, i, a, b):
        return M.same(a, b, self.typ[i])

    def form(self, names):
        return FORM.format(json.dumps(names, ensure_ascii=False))

    def fill(self, picture, which, expect, kind):
        """Ask for several values of one picture: named fields in one form, benchmark questions one by one. Returns (question, reading) pairs."""
        named, rest = [i for i in which if i in self.fields], [i for i in which if i in self.worded]
        names = [self.questions[i]["ask"] for i in named]
        jobs = []
        if named:
            guess = form_guess(names, [expect[i] for i in named])
            jobs.append(Ask(self.form(names), 60 + 40 * len(names), guess, hint=(kind, self.id, named)))
        jobs += [Ask(self.say[i]["ask"], 64, expect[i] or M.MISSING, hint=self.tag(kind, i)) for i in rest]
        r = self.ask(picture, jobs)
        out = []
        if named:
            x = next(r)
            got = parse_form(x.text, names)
            out = [(i, dict(text=got.get(n, ""), low=form_sureness(x, n, got.get(n)))) for i, n in zip(named, names)]
        return out + [(i, note(x)) for i, x in zip(rest, r)]

    def read_spots(self, picture, boxes, expect, kind):
        """Cut the spots out, put them on one numbered sheet and have it read. No spot is seen with the page around it."""
        out = []
        for a in range(0, len(boxes), 14):
            part = boxes[a : a + 14]
            rows = [str(k + 1) for k in range(len(part))]
            guess = form_guess(rows, expect[a : a + 14], "")
            sheet = Ask(SHEET.format(len(part)), 40 + 34 * len(part), guess, hint=(kind, self.id, a))
            x = next(self.ask(P.sheet(picture, part), [sheet]))
            got = parse_form(x.text, rows)
            out += [dict(text=got.get(n, ""), low=round(form_sureness(x, n, got.get(n)) or 0.0, 5)) for n in rows]
        return out

    def point(self, i, kind):
        """Ask where the value is printed, or where the field is if there is no value."""
        v = self.value[i]
        prompt = self.say[i]["show"].format(v) if v else self.say[i]["point"]
        return Ask(prompt, 48, '<points coords="1 1 ', '">', self.tag(kind, i))

    # ---- the steps ----
    def statement(self):
        """1. Every value on its own, then the whole form at once, on the page as it came."""
        self.step("Taking the statement")
        r = self.ask(self.image, [Ask(self.say[i]["ask"], 64, hint=self.tag("ask", i)) for i in self.all])
        for i in self.all:
            self.out[i]["ask"] = note(next(r))
        alone = [printed(e["ask"]["text"]) for e in self.out]
        for i, x in self.fill(self.image, self.fields, alone, "form"):
            self.out[i]["form"] = x
        self.first = [printed((e.get("form") or {}).get("text")) or v for e, v in zip(self.out, alone)]

    def anything_else(self):
        """2. With this page still open: permission not to know, every other value the page gives, and worn places."""
        first, out = self.first, self.out
        quiet = [i for i in self.all if not first[i]]
        jobs = [
            *[Ask(self.say[i]["ask"] + WAY_OUT, 64, first[i] or M.MISSING, hint=self.tag("free", i)) for i in self.all],
            *[Ask(self.say[i]["there"], 3, "yes" if first[i] else "no", hint=self.tag("there", i)) for i in self.all],
            *[Ask(self.say[i]["blind"], 3, "no", hint=self.tag("blind", i)) for i in quiet],
        ]
        if self.fields:
            prompt = EVERY.format(json.dumps(self.names, ensure_ascii=False))
            guess = form_guess(self.names, [first[i] for i in self.fields], lists=True)
            jobs.append(Ask(prompt, 60 + 45 * len(self.fields), guess, hint=("every", self.id, self.fields)))
        if self.extra:
            about = [
                f'{q["ask"].replace(ONLY, "")} The answer given is "{v or M.MISSING}".' for q, v in zip(self.say, first)
            ]
            jobs += [Ask(f"{about[i]} {STATED}", 8, hint=self.tag("stated", i)) for i in self.all]
            jobs += [Ask(f"{about[i]} {SELF}", 3, "yes", hint=self.tag("self", i)) for i in self.all]
        self.step("Asking for every other value")
        r = self.ask(self.image, jobs)
        for i in self.all:
            out[i]["free"] = note(next(r))
        for i in self.all:
            out[i]["there"] = round(next(r).yes, 5)
        for i in quiet:
            out[i]["blind"] = round(next(r).yes, 5)
        if self.fields:
            got = parse_lists(next(r).text, self.names)
            for i, n in zip(self.fields, self.names):
                out[i]["every"] = got.get(n)
        if self.extra:
            for i in self.all:
                out[i]["stated"] = dict(text=next(r).text)
            for i in self.all:
                out[i]["self"] = round(next(r).yes, 5)
        self.cancelled()

    def cancelled(self):
        """The page gives two values for one field. Is one of them struck out?"""
        two, jobs = {}, []
        for i in self.fields:
            more = [
                x for x in self.out[i]["every"] or [] if M.key(x, self.typ[i]) and not self.same(i, x, self.first[i])
            ]
            if self.first[i] and more:
                name, two[i] = self.questions[i]["ask"], more[0]
                values = " and ".join(f'"{x}"' for x in [self.first[i], *more])
                jobs += [
                    Ask(VOID.format(name, values), 3, "no", hint=self.tag("void", i)),
                    Ask(VOID1.format(name, self.first[i]), 3, "no", hint=self.tag("void own", i)),
                    Ask(VOID1.format(name, more[0]), 3, "no", hint=self.tag("void other", i)),
                ]
        r = self.ask(self.image, jobs)
        for i, other in two.items():
            either, own, that = (round(next(r).yes, 5) for _ in range(3))
            self.out[i]["void"] = dict(own=self.first[i], other=other, any=either, this=own, that=that)

    def second_look(self):
        """3. The same form on a clean copy. If it now reads something else, Patram hears both readings, in either order, and must decide."""
        self.step("Making a clean copy of the page and reading it again")
        self.page, there, self.done = P.clean(self.im)
        self.back = np.linalg.inv(there)  # from the clean copy to the page as it came
        self.copy, self.gray = png(self.page), cv2.cvtColor(self.page, cv2.COLOR_BGR2GRAY)
        for i, x in self.fill(self.copy, self.all, self.first, "look"):
            self.out[i]["look"] = x
        first, look = self.first, [printed(e["look"]["text"]) for e in self.out]
        differ = [i for i in self.all if (first[i] or look[i]) and not self.same(i, first[i], look[i])]
        jobs = [
            Ask(
                self.say[i]["confront"].format(claim(a), claim(b)),
                64,
                look[i] or M.MISSING,
                hint=self.tag("confront", i),
            )
            for i in differ
            for a, b in ((first[i], look[i]), (look[i], first[i]))
        ]
        r = self.ask(self.copy, jobs)
        for i in differ:
            self.out[i]["confront"] = [note(next(r)), note(next(r))]
        self.value = [settle(e, a, b, t) for e, a, b, t in zip(self.out, first, look, self.typ)]

    def press(self):
        """4. Turned round: which field is each value? 5. Pressed with a wrong character in every value. 6. Asked to point at the value."""
        value, out = self.value, self.out
        told = [
            near_miss(v, t, self.id) if v else made_up(t, f"{self.id}{i}")
            for i, (v, t) in enumerate(zip(value, self.typ))
        ]
        mix = [i for i in self.fields if value[i]]
        random.Random(self.id).shuffle(mix)
        rows = [str(k + 1) for k in range(len(mix))]
        jobs = [
            *[self.point(i, "point") for i in self.all],
            *[
                Ask(CALLED.format(self.say[i]["field"], value[i]), 24, hint=self.tag("called", i))
                for i in self.all
                if value[i]
            ],
            *[
                Ask(self.say[i]["lead"].format(told[i]), 64, value[i] or M.MISSING, hint=self.tag("lead", i))
                for i in self.worded
            ],
            *[Ask(self.say[i]["again"], 64, value[i] or M.MISSING, hint=self.tag("again", i)) for i in self.worded],
        ]
        if self.fields:
            typed = json.dumps({self.questions[i]["ask"]: told[i] for i in self.fields}, ensure_ascii=False)
            guess = form_guess(self.names, [value[i] for i in self.fields])
            prompt = PRESS.format(typed) + self.form(self.names)
            jobs.append(Ask(prompt, 60 + 40 * len(self.fields), guess, hint=("proof", self.id, self.fields)))
        if mix:
            values = "\n".join(f"{k}. {value[i]}" for k, i in zip(rows, mix))
            order = sorted(set(self.names), key=lambda x: random.Random(self.id + x).random())
            guess = form_guess(rows, [self.questions[i]["ask"] for i in mix])
            prompt = ROUND.format(values, json.dumps(order, ensure_ascii=False))
            jobs.append(Ask(prompt, 30 + 24 * len(mix), guess, hint=("round", self.id, mix)))
        self.step("Turning it round, pressing it, asking where it stands")
        r = self.ask(self.copy, jobs)
        for i in self.all:
            x = next(r)
            out[i]["point"] = dict(text=x.text, sure=round(x.tokens[0][1], 5) if x.tokens else 0.0)
        for i in self.all:
            if value[i]:
                out[i]["called"] = note(next(r))
        for i in self.worded:
            out[i]["lead"] = dict(note(next(r)), told=told[i])
        for i in self.worded:
            out[i]["again"] = note(next(r))
        if self.fields:
            x = next(r)
            got = parse_form(x.text, self.names)
            for i, n in zip(self.fields, self.names):
                out[i]["lead"] = dict(text=got.get(n, ""), low=form_sureness(x, n, got.get(n)), told=told[i])
        if mix:
            x = next(r)
            got = parse_form(x.text, rows)
            for i, n in zip(mix, rows):
                out[i]["round"] = dict(text=got.get(n, ""), low=form_sureness(x, n, got.get(n)))

    def find_spot(self, gray, xy, value):
        """The print around the place that Patram pointed at."""
        box, ink = P.ink_box(gray, *xy, chars=max(4, len(value)) if value else 12)
        home = P.move([xy], self.back)[0].tolist()
        return dict(xy=[round(v) for v in home], box=[int(v) for v in P.clip(box, self.page)], ink=ink)

    def both(self, box):
        """A spot on the page as it came, and on the clean copy."""
        return dict(box=P.seen(box, self.back, self.im), clean=box)

    def look_closer(self):
        """7. Read the spots alone, enlarged, without the page around them. Then their neighbourhood, so that the label counts as well."""
        self.step("Looking closer at every spot")
        h, w = self.gray.shape
        value, typ = self.value, self.typ
        tip = {i: xy for i in self.all if (xy := point_in(self.out[i]["point"]["text"], w, h))}
        spot = self.spot = {i: dict(self.find_spot(self.gray, xy, value[i]), found=False) for i, xy in tip.items()}
        seen = self.seen = [i for i in spot if value[i]]
        for i, x in zip(
            seen, self.read_spots(self.page, [spot[i]["box"] for i in seen], [value[i] for i in seen], "tight")
        ):
            spot[i].update(read=x, found=M.holds(x["text"], value[i], typ[i]))
        near = []  # it may have pointed at the label, so look around as well
        for i in seen:
            if not spot[i]["found"] and M.silent(spot[i]["read"]["text"]) != "unreadable":
                boxes = P.around(self.gray, spot[i]["box"], *tip[i], spot[i]["ink"], max(4, len(value[i])))
                near.append([(i, b) for b in boxes])
        near = [c[k] for k in range(6) for c in near if k < len(c)][:14]
        for (i, b), x in zip(
            near, self.read_spots(self.page, [b for _, b in near], [value[i] for i, _ in near], "near")
        ):
            if not spot[i]["found"] and M.holds(x["text"], value[i], typ[i]):
                spot[i].update(box=[int(v) for v in P.clip(b, self.page)], read=x, found=True, moved=True)
        for i in spot:
            self.out[i]["spot"] = dict(spot[i], **self.both(spot[i]["box"]))
        here = list(spot)
        for picture, mine in P.windows(
            self.page, [spot[i]["box"] for i in here]
        ):  # spots close together share one picture
            for i, x in self.fill(picture, [here[k] for k in mine], value, "strip"):
                self.out[i]["strip"] = x

    def own_name(self):
        """8. What does the page call this value? Only its line of print is shown, so the label cannot come from the question."""
        named, picture = [i for i in self.seen if self.spot[i]["ink"]], self.copy
        if named:
            self.step("Reading the label of every value")
            picture = P.sheet(self.page, [P.line(self.page, self.spot[i]["box"]) for i in named], tiles=4)
            r = self.ask(
                picture,
                [Ask(LABEL.format(k + 1, self.value[i]), 24, hint=self.tag("label", i)) for k, i in enumerate(named)],
            )
            for i in named:
                self.out[i]["label"] = note(next(r))
        jobs, notes = [], []
        for i in self.all:
            field, others = self.say[i]["field"], [self.say[j]["field"] for j in self.all if j != i]
            for x in (self.out[i].get("label"), self.out[i].get("called")):
                if label := M.label((x or {}).get("text"), self.value[i], self.typ[i]):
                    options, own = choices(field, others, f"{self.id}{i}")
                    jobs.append(Ask(MEANS.format(label, options), 3, own, hint=self.tag("means", i)))
                    jobs.append(Ask(FITS.format(label, field), 3, "yes", hint=self.tag("fits", i)))
                    notes.append((x, own))
        r = self.ask(picture, jobs)
        for x, own in notes:
            means, fits = next(r), next(r)
            x.update(means=round(means.odds(own), 5), chosen=means.text, fits=round(fits.yes, 5))

    def cover(self):
        """9. Paint the values over and ask again. A spot that says something else stays open: it is not where the answer came from."""
        value, out = self.value, self.out
        order = [
            i
            for i in self.seen
            if self.spot[i]["found"] or self.spot[i]["ink"] and M.silent(self.spot[i]["read"]["text"])
        ]
        if not order:
            return
        self.step("Covering the values and asking again")
        hidden = P.cover(self.page, *[self.spot[i]["box"] for i in order])
        bare = png(hidden)
        for i, x in self.fill(bare, order, [""] * len(value), "cover"):
            out[i]["cover"] = x
        # with the figure gone, only the amount in words is left
        spell = {
            i: self.questions[i]["ask"] + " in words"
            for i in order
            if self.typ[i] in ("money", "number") and i in self.fields
        }
        jobs = [Ask(self.form([n]), 100, words_guess(n, value[i]), hint=self.tag("words", i)) for i, n in spell.items()]
        # the same value is still being read: is it really printed a second time?
        still = [i for i in order if self.same(i, out[i]["cover"]["text"], value[i])]
        r = self.ask(bare, jobs + [self.point(i, "point2") for i in still])
        for i, n in spell.items():
            x = next(r)
            got = parse_form(x.text, [n]).get(n) or ""
            out[i]["words"] = dict(text=got, low=form_sureness(x, n, got))
        h, w = self.gray.shape
        gray = cv2.cvtColor(hidden, cv2.COLOR_BGR2GRAY)
        second = {i: self.find_spot(gray, xy, value[i]) for i in still if (xy := point_in(next(r).text, w, h))}
        for i, x in zip(
            second, self.read_spots(hidden, [s["box"] for s in second.values()], [value[i] for i in second], "tight2")
        ):
            found = M.holds(x["text"], value[i], self.typ[i])
            out[i]["second"] = dict(second[i], **self.both(second[i]["box"]), read=x, found=found)
