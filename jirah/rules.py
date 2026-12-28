"""What the page itself can prove, without asking Patram anything new.

- An amount in figures must agree with the same amount in words.
- Codes such as GSTIN carry a check character, and IFSC, PAN, PIN codes and mobile numbers have a fixed shape.
"""

import re

from . import match as M

_CS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_ok(code):
    c = re.sub(r"\W", "", code or "").upper()
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", c):
        return False
    t = sum((p := _CS.index(x) * (1 + i % 2)) // 36 + p % 36 for i, x in enumerate(c[:14]))
    return c[14] == _CS[(36 - t % 36) % 36]


SHAPES = [
    (r"\bgstin\b|\bgst (number|no)", gstin_ok),
    (r"\bifsc\b", lambda v: bool(re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", re.sub(r"\s", "", v).upper()))),
    (r"\bpan\b", lambda v: bool(re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", re.sub(r"\s", "", v).upper()))),
    (r"\bpin code\b", lambda v: bool(re.fullmatch(r"[1-9]\d{5}", re.sub(r"\s", "", v)))),
    (r"\bmobile\b", lambda v: bool(re.fullmatch(r"(\+?91|0)?[6-9]\d{9}", re.sub(r"[\s-]", "", v)))),
]


def shape(name, value, typ):
    """True or False when the kind of value has a rule that can be checked, otherwise None."""
    for pattern, ok in SHAPES:
        if re.search(pattern, name or "", re.I):
            return ok(value)
    if typ == "date":
        return M.day(value) is not None
    if typ in ("money", "number", "rupiah"):
        return bool(M.numbers(value, typ == "rupiah"))
    return None


KINDS = [
    ("name", r"\bname\b"),
    ("date", r"\bdate\b|\bday\b|\bvalid (till|until|upto)\b"),
    ("number", r"\b(reading|units|area|quantity|qty|weight|age|entitlement|members|count|total)\b"),
    ("id", r"\b(pan|gstin|ifsc|uhid|account|mobile|phone|aadhaar)\b"),
    (
        "money",
        r"\b(amount|fees?|price|cost|premium|charges?|income|salary|wages?|balance|paid|payable|(grand|net|sub) ?total|sum insured|taxable value|revenue|rent|tax|advance|deposit|loan)\b",
    ),
]


def kind_of(name):
    """What kind of value a field with this name holds. Used when the person who made the form did not say."""
    n = (name or "").lower()
    if re.search(r"^(total )?number of\b|\bmarks\b", n):
        return "number"
    if re.search(r"\b(number|no|code|id)\W*$", n):
        return "id"
    return min(
        [(m.start(), -m.end(), kind) for kind, pattern in KINDS if (m := re.search(pattern, n))], default=(0, 0, "text")
    )[2]


def in_words(text):
    """Every amount written in words in a transcribed page."""
    out = []
    for run in re.findall(
        r"(?:\b(?:%s)\b[\s,-]*)+" % "|".join(list(M._UNIT) + list(M._SCALE) + ["and"]), (text or "").lower()
    ):
        w = M.from_words(run)
        if w is not None and len(run.split()) >= 2:
            out.append(float(w))
    return out
