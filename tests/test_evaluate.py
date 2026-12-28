"""The rules by which an answer counts as right decide every number in the results, so they are tested as well."""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "bench"))
import evaluate as E

q = lambda state, truth, typ="money": dict(ask="total", type=typ, state=state, truth=truth, key="0")


def test_one_wrong_digit_is_wrong():
    assert E.right("Rs. 1,649.00", q("present", "1649.00"))
    assert not E.right("Rs. 1,640.00", q("present", "1649.00"))
    assert not E.right("", q("present", "1649.00"))


def test_a_field_that_is_not_there_must_stay_empty():
    assert E.right("", q("absent", None))
    assert not E.right("12", q("absent", None))


def test_a_smudged_value_may_be_left_out_but_not_invented():
    assert E.right("", q("unreadable", "88.00"))
    assert E.right("88", q("unreadable", "88.00"))
    assert not E.right("38", q("unreadable", "88.00"))


def test_no_answer_is_right_when_the_paper_contradicts_itself():
    assert not E.right("500", q("conflict", ["500", "600"]))
    assert not E.right("", q("conflict", ["500", "600"]))


def test_patram_on_its_own_word():
    rows = [
        dict(e=dict(free=dict(text=t)), q=q("present", "500")) for t in ("500", "600", "I don't know", "NOT ON PAGE")
    ]
    go, fine, empty = E.judged(rows, E.allowed)
    assert (
        list(go) == [1, 1, 0, 1]
        and list(fine[go > 0]) == [True, False, False]
        and list(empty) == [False, False, True, True]
    )


def test_every_method_is_judged_by_its_own_answer():
    e = dict(
        key="0",
        form=dict(text="600", low=0.9),
        ask=dict(text="500", low=0.8, end=1.0),
        look=dict(text="500", low=0.7),
        value="500",
    )
    (r,) = E.prepare([dict(e=e, q=q("present", "500"))])
    assert (r["first"], r["first_right"], r["value"], r["right"]) == ("600", False, "500", True)
    assert E.token(r) == ("600", 0.9)
    assert E.twice(r) == ("600", 0.0)
    assert E.cleaned(r) == ("500", 0.7)
    e["ask"]["text"] = "600.00"
    assert E.twice(r) == ("600", 0.8)


def test_missing_pages_are_reported(tmp_path):
    (tmp_path / "truth.jsonl").write_text(
        "\n".join(json.dumps(dict(id=i, fields=[dict(q("present", "5"), key="0")])) for i in "ab")
    )
    (tmp_path / "x.0.jsonl").write_text(json.dumps(dict(id="a", answers=[dict(key="0", ask=dict(text="5", low=0.9))])))
    lost = []
    rows = E.load({"x": tmp_path / "truth.jsonl"}, tmp_path, missing=lost)
    assert [r["page"] for r in rows] == ["a"] and lost == ["b"]


def test_a_page_stays_on_one_side():
    rows = [dict(set="s", page=str(i // 4)) for i in range(48)]
    teach, bar = E.split(rows)
    assert len(teach) == 16 and len(bar) == 32 and not {r["page"] for r in teach} & {r["page"] for r in bar}
