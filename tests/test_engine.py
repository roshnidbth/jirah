"""The whole cross-examination with a pretend Patram: it checks the wiring, not how well Patram reads."""

import json, random, re
import cv2, numpy as np, pytest
from jirah import judge as J, page as P, show
from jirah.check import check
from jirah.engine import Jirah, form_guess, near_miss, parse_form, parse_lists, words_guess
from jirah.patram import Reply

VALUES = {
    "account number": ("77273094224362", 420, 200),
    "IFSC code": ("NVGB0979565", 420, 270),
    "name of the account holder": ("JYOTSNA ORAON", 420, 340),
}
WEIGHTS = dict(
    value=dict(w={k: 1.0 * s for k, s in J.VALUE.items()}, bias=-7.0, missing={k: 0.9 for k in J.VALUE}),
    silent=dict(w={k: 1.0 * s for k, s in J.SILENT.items()}, bias=-2.0, missing={k: 0.9 for k in J.SILENT}),
    bar=0.9,
)


class Pretend:
    """Knows what is printed. `lie` makes it insist on a wrong value for one field for as long as it sees the whole page, `slip` only on the page as it
    came, and `wild` everywhere. `more`: other values that the page gives. `waver`: when it is confronted, it repeats whatever it heard last. `labels`: what the page prints next to a value, if not the name of the field.
    """

    def __init__(
        self,
        lie=None,
        slip=None,
        wild=None,
        more=None,
        cancelled=False,
        unsure=(),
        words=None,
        waver=False,
        labels=None,
    ):
        self.lie, self.slip, self.wild, self.more, self.cancelled, self.unsure, self.words, self.waver, self.labels = (
            lie or {},
            slip or {},
            wild or {},
            more or {},
            cancelled,
            unsure,
            words or {},
            waver,
            labels or {},
        )

    def many(self, image, asks):
        return [self.one(q) for q in asks]

    def one(self, q):
        kind = q.hint[0]
        say = lambda t: Reply(t, [[t, 0.97, "", 0.01]])
        value = lambda n, page=True: (
            self.wild[n]
            if n in self.wild
            else (
                None
                if n not in VALUES
                else (
                    self.slip[n]
                    if n in self.slip and kind in ("form", "ask", "free", "every")
                    else self.lie[n] if page and n in self.lie else VALUES[n][0]
                )
            )
        )
        if kind in ("tight", "near", "tight2"):
            rows = json.loads(q.guess(""))
            truth = {self.lie.get(n, ""): v[0] for n, v in VALUES.items()}
            return say(json.dumps({k: truth.get(v, v) for k, v in rows.items()}))
        if kind == "round":
            return say(q.guess(""))
        if kind in ("form", "look", "proof", "strip", "cover"):
            names = json.loads(re.search(r"Fields: (\[.*\])", q.prompt)[1])
            return say(json.dumps({n: None if kind == "cover" else value(n, kind != "strip") for n in names}))
        if kind == "words":
            name = json.loads(re.search(r"Fields: (\[.*\])", q.prompt)[1])[0]
            return say(json.dumps({name: self.words.get(name)}))
        if kind == "every":
            names = json.loads(re.search(r"Fields: (\[.*\])", q.prompt)[1])
            return say(json.dumps({n: [value(n), *self.more.get(n, [])] if value(n) else None for n in names}))
        if kind == "void":
            return Reply("Yes", [["Yes", 0.8, "No", 0.2]]) if self.cancelled else Reply("No", [["No", 0.8, "Yes", 0.2]])
        if kind in ("blind", "void own", "void other"):
            return Reply("No", [["No", 0.9, "Yes", 0.1 + 0.2 * (kind == "void other")]])
        yes = lambda ok: Reply("Yes", [["Yes", 0.95, "No", 0.05]]) if ok else Reply("No", [["No", 0.95, "Yes", 0.05]])
        label = lambda n: self.labels.get(n, n)
        if kind in ("label", "called"):
            n = next((n for n in [*self.wild, *VALUES] if f'"{value(n)}"' in q.prompt), None)
            return say(f"{label(n)}: {value(n)}" if n and kind == "label" else label(n) if n else "NONE")
        if kind == "means":
            t = re.search(r'the label "(.*?)" is printed', q.prompt)[1]
            rows = dict(re.findall(r"^([A-Z])\. (?:the )?(.*)$", q.prompt, re.M))
            return say(next((k for k, v in rows.items() if v == t), max(rows)))
        if kind == "fits":
            return yes(
                re.search(r'the label "(.*?)" is printed', q.prompt)[1]
                == re.search(r"Is this value (?:the )?(.*)\? Reply", q.prompt)[1]
            )
        name = next((n for n in [*self.wild, *VALUES] if n in q.prompt), None)
        if kind == "there":
            return yes(value(name))
        if kind.startswith("point") and name in self.wild:
            k = int(name[-2:])
            return say(f'<points coords="1 1 {100 + 30 * k:03d} {(240, 330, 415)[k % 3]:03d}">')
        if kind.startswith("point"):
            return say(
                f'<points coords="1 1 {(VALUES[name][1] + 60) * 1000 // 1200:03d} {(VALUES[name][2] - 10) * 1000 // 800:03d}">'
                if name
                else "null"
            )
        if kind == "confront" and self.waver:
            return say(re.findall(r'says it is "(.*?)"', q.prompt)[-1])
        return say("I DON'T KNOW" if kind == "free" and name in self.unsure else value(name) or "NOT ON PAGE")


def page():
    im = np.full((800, 1200, 3), 245, np.uint8)
    for n, (v, x, y) in VALUES.items():
        cv2.putText(im, n, (60, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (30, 30, 30), 2, cv2.LINE_AA)
        cv2.putText(im, v, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (30, 30, 30), 2, cv2.LINE_AA)
    return cv2.imencode(".png", im)[1].tobytes()


def test_honest_answers_are_accepted_and_missing_fields_stay_empty():
    c, *_ = check(Pretend(), page(), [*VALUES, "PAN"], WEIGHTS)
    assert [a["status"] for a in c["answers"]] == ["accept"] * 3 + ["abstain"]
    assert [a["value"] for a in c["answers"]] == [v[0] for v in VALUES.values()] + [""]


def test_a_confident_mistake_is_sent_to_a_person_with_the_right_reading_on_offer():
    c, *_ = check(Pretend({"account number": "77273094224352"}), page(), list(VALUES), WEIGHTS)
    a = c["answers"][0]
    assert a["status"] == "review"
    assert "77273094224362" in a["readings"]
    assert [x["status"] for x in c["answers"][1:]] == ["accept"] * 2


def test_a_second_look_on_a_clean_copy_wins_back_a_misread_value():
    c, *_ = check(Pretend(slip={"account number": "77273094224352"}), page(), list(VALUES), WEIGHTS)
    a, *rest = c["answers"]
    assert a["value"] == "77273094224362" and a["first"] == "77273094224352"
    assert a["score"] < min(x["score"] for x in rest)
    assert any("on the page as it came" in x for x in a["against"]) and not any(
        "another value" in x for x in a["against"]
    )
    c, *_ = check(Pretend(slip={"account number": "77273094224352"}, waver=True), page(), list(VALUES), WEIGHTS)
    b = c["answers"][0]
    assert (
        b["score"] < a["score"]
        and any("wavers" in x for x in b["against"])
        and set(b["readings"]) >= {"77273094224352", "77273094224362"}
    )


@pytest.mark.parametrize("typ", ["money", "number", "date", "name", "id", "text", "rupiah"])
def test_strange_replies_never_stop_the_work(typ):
    odd = [
        "-10.00",
        "0",
        "-0.5",
        "99999999999999999999",
        "1e400",
        "NaN",
        "½",
        "०९/१२/२०२५",
        "99/99/9999",
        "",
        " ",
        '"',
        "\\",
        "{",
        "null",
        "[]",
        "<illegible_partial>1</illegible_partial>",
        "<illegible_complete></illegible_complete>",
        "x" * 400,
        "a\nb",
        "“”",
        "I don't know",
        "Not on page",
        "12.5.6",
        "+",
        "₹",
        "₹ -12,34,567.89",
        "Rupees Only",
    ]
    names = [f"odd field {k:02d}" for k in range(len(odd))]
    c, *_ = check(Pretend(wild=dict(zip(names, odd))), page(), [dict(key=n, ask=n, type=typ) for n in names], WEIGHTS)
    assert len(c["answers"]) == len(odd) and json.dumps(c, allow_nan=False)


def test_a_page_that_contradicts_itself_is_noticed():
    c, *_ = check(Pretend(more={"account number": ["77273094224361"]}), page(), list(VALUES), WEIGHTS)
    a, *rest = c["answers"]
    assert (
        "the page gives two different values for this" in a["against"]
        and a["status"] == "review"
        and a["readings"] == ["77273094224362", "77273094224361"]
    )
    assert a["score"] < min(x["score"] for x in rest)
    c, *_ = check(Pretend(more={"account number": ["77273094224361"]}, cancelled=True), page(), list(VALUES), WEIGHTS)
    b = c["answers"][0]
    assert (
        not b["against"] and b["score"] > a["score"] and any(t["said"] == "Yes, “77273094224361”" for t in b["tests"])
    )


def test_giving_up_when_it_is_allowed_to_counts_against_the_answer():
    c, *_ = check(Pretend(unsure=["account number"]), page(), list(VALUES), WEIGHTS)
    a, b, _ = c["answers"]
    assert a["score"] < b["score"] and any("may say that it does not know" in x for x in a["against"])
    assert next(t for t in a["tests"] if t["name"] == "Allowed not to know")["said"] == "I don't know"


def test_the_right_number_in_the_wrong_field_is_noticed():
    c, *_ = check(Pretend(labels={"account number": "Customer ID"}), page(), list(VALUES), WEIGHTS)
    a, *rest = c["answers"]
    assert (
        "the page calls it “Customer ID”, which is something else" in a["against"]
        and a["score"] < min(x["score"] for x in rest)
        and not any(x["against"] for x in rest)
    )
    t = next(t for t in a["tests"] if t["name"] == "Asked for its label")
    assert t["said"] == "“Customer ID”" and not t["ok"] and t["crop"][0] < a["at"][0] - 200


def test_a_label_with_a_word_of_the_name_fits_whatever_patram_thinks_of_it():
    qs = {k: dict(key=k, ask=k, type="money") for k in ("subtotal", "total price", "cash amount paid")}
    doubt = lambda t: dict(text=t, means=0.1, fits=0.2)

    def fits(printed):
        page = [
            dict(key=k, form=dict(text="450", low=0.9), ask=dict(text="450", low=0.9), label=doubt(printed)) for k in qs
        ]
        return [J.label(e, qs[e["key"]])[0] > 0 for e in J.relate(page, qs)]

    assert fits("CASH") == [False, False, True] and fits("Total") == [False, True, False]
    assert fits("Sub Total") == [True, False, False] and fits("PB1 10%") == [False] * 3


def test_one_value_for_two_fields_is_noticed():
    """Patram likes to give the total again when it is asked for a subtotal that the receipt does not print."""
    qs = {k: dict(key=k, ask=k, type="money") for k in ("subtotal", "total amount", "cash paid")}
    says = dict(zip(qs, ("Rs. 450.00", "450", "500.00")))
    page = [dict(key=k, **{r: dict(text=v, low=0.9) for r in ("form", "ask")}) for k, v in says.items()]
    found = [J.evidence(e, qs[e["key"]])[1]["shared"] for e in J.relate(page, qs)]
    assert found == [1, 1, 0]


def test_an_answer_counts_for_more_when_patram_is_sure_of_it_twice():
    q = dict(key="total", ask="total amount", type="money")
    mark = lambda text, low: J.evidence(
        dict(key="total", form=dict(text="450", low=0.95), ask=dict(text=text, low=low)), q
    )[1]["both"]
    assert mark("450.00", 0.95) > mark("450.00", 0.5) > mark("540.00", 0.95)


def test_a_value_in_another_script_always_goes_to_a_person():
    q = dict(ask="name of the account holder", type="name")
    sure = lambda t: dict(text=t, low=0.99)
    for name, stopped in (("नफीसा चकमा", True), ("Nafisa Chakma", False)):
        e = dict(ask=sure(name), form=sure(name), value=name)
        assert any("Latin" in x for x in J.objections(e, q)) == stopped
    assert near_miss("नफीसा", "name", 1) != "नफीसा" and not re.search("[a-zA-Z]", near_miss("नफीसा", "name", 1))


def test_figures_must_match_the_words():
    qs = [dict(key="a", ask="account number", type="number")]
    VALUES_ONLY = {"account number": "77273094224362"}
    for words, status in (("Seven", "review"), (None, "accept")):
        c, *_ = check(Pretend(words={"account number in words": words}), page(), qs, WEIGHTS)
        assert c["answers"][0]["value"] == VALUES_ONLY["account number"] and c["answers"][0]["status"] == status


def test_words_from_the_next_line_of_a_table_are_ignored():
    q = lambda k: dict(key=k, ask=k, type="number")
    e = lambda k, v, w: dict(key=k, ask=dict(text=v, low=0.9), form=dict(text=v, low=0.9), words=dict(text=w, low=0.9))
    a = [e("x", "085", "Sixty Nine"), e("y", "093", "Eighty Five"), e("z", "067", "Sixty Seven")]
    J.relate(a, {k: q(k) for k in "xyz"})
    assert [bool(J.objections(x, q(x["key"]))) for x in a] == [True, False, False]


def test_guessed_words():
    go = words_guess("fee in words", "1,24,850.00")
    assert (
        go("") == '{"fee in words": null}'
        and go('{"fee in words": "Ru') == 'pees One Lakh Twenty Four Thousand Eight Hundred Fifty Only"}'
        and go('{"fee in words": "One') == ' Lakh Twenty Four Thousand Eight Hundred Fifty"}'
        and go("I") == ""
    )


def test_an_impossible_code_never_skips_a_person():
    c, *_ = check(Pretend({"IFSC code": "NVGBO979565"}), page(), list(VALUES), dict(WEIGHTS, bar=0))
    assert c["answers"][1]["status"] == "review" and c["answers"][1]["veto"]


def test_failing_a_test_never_raises_the_score():
    r = random.Random(3)
    w = J.fit([({k: float(r.random() < 0.8) for k in J.VALUE}, r.random() < 0.8) for _ in range(300)], J.VALUE)
    for _ in range(200):
        m = {k: float(r.random() < 0.5) for k in J.VALUE}
        for k, sign in J.VALUE.items():
            assert (
                J.score("value", dict(m, **{k: float(sign > 0)}), dict(value=w))
                >= J.score("value", dict(m, **{k: float(sign < 0)}), dict(value=w)) - 1e-12
            )


def test_broken_json_is_still_read():
    assert parse_form('```json\n{"a": "1", "b": null}\n```', ["a", "b"]) == {"a": "1", "b": ""}
    assert parse_form('{"a": "x y", "b": "2", "c', ["a", "b", "c"]) == {"a": "x y", "b": "2"}


def test_lists_and_their_guesses():
    go = form_guess(["a", "b"], ["1", ""], lists=True)
    whole = go("")
    assert whole == '{"a": ["1"], "b": null}'
    assert all(whole[:i] + go(whole[:i]) == whole for i in range(len(whole)))
    assert go('{"a": ["1", "2"]') == ', "b": null}'
    assert parse_lists('{"a": ["1", "2, 3"], "b": null, "c": "4"}', ["a", "b", "c"]) == {
        "a": ["1", "2, 3"],
        "b": [],
        "c": ["4"],
    }


def test_guesses_follow_the_reply():
    go = form_guess(["a", "b"], ["1", "2"])
    whole = go("")
    assert whole == '{"a": "1", "b": "2"}'
    assert all(whole[:i] + go(whole[:i]) == whole for i in range(len(whole)))
    assert go('{"a": "9", ') == '"b": "2"}'
    assert go('{"a": "<ill') == 'egible_partial>1</illegible_partial>", "b": "2"}'
    assert go('{"a": "<illegible_c') == 'omplete></illegible_complete>", "b": "2"}'
    assert go('{"a": "7') == ""


def test_a_leaning_photo_is_examined_on_a_straight_copy():
    im = cv2.imdecode(np.frombuffer(page(), np.uint8), 1)
    [
        cv2.putText(
            im,
            f"Other line {k} of this paper with more print",
            (60, 420 + 60 * k),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (30, 30, 30),
            2,
            cv2.LINE_AA,
        )
        for k in range(6)
    ]
    a = np.radians(5)
    H = np.array([[np.cos(a), -np.sin(a), 90], [np.sin(a), np.cos(a), 20], [0, 0, 1]])
    photo = cv2.warpPerspective(im, H, (1300, 940), borderValue=(100, 110, 120))
    copy, T, done = P.clean(photo)
    h, w = copy.shape[:2]
    assert "turned straight" in done

    class Leaning(Pretend):
        def one(self, q):
            if q.hint[0] == "point" and (n := next((n for n in VALUES if n in q.prompt), None)):
                ((x, y),) = P.move([(VALUES[n][1] + 60, VALUES[n][2] - 10)], T @ H)
                return Reply(
                    t := f'<points coords="1 1 {round(x * 1000 / w):03d} {round(y * 1000 / h):03d}">',
                    [[t, 0.97, "", 0.01]],
                )
            return super().one(q)

    ev = Jirah(Leaning()).examine(
        cv2.imencode(".png", photo)[1].tobytes(),
        [dict(key=n, ask=n, type="id" if "name" not in n else "name") for n in VALUES],
    )
    assert ev["cleaned"] == done and json.dumps(ev) and all(e["cover"]["text"] == "" for e in ev["answers"])
    for e, (v, x, y) in zip(ev["answers"], VALUES.values()):
        s = e["spot"]
        assert s["found"]
        for b, M in ((s["box"], H), (s["clean"], T @ H)):
            ((px, py),) = P.move([(x + 60, y - 10)], M)
            assert b[0] < px < b[2] and b[1] < py < b[3]
        assert s["clean"][3] - s["clean"][1] < 75
