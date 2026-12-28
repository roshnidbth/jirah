"""Compare two readings the way a careful clerk would.

"Rs. 1,649.00" and "1649" are the same amount, and "27/11/2026" and "27 Nov 2026" are the same day.
But one different digit makes two readings different.
"""

import datetime
import re
import unicodedata

MISSING, UNREADABLE = "NOT ON PAGE", "CANNOT READ"
_GONE = re.compile(
    r"\bnot (on|in) (the |this )?(page|document|image)\b|\b(is|are|was) not (shown|given|present|mentioned|available|found|visible|provided|specified|printed)\b"
    r"|\bnot (shown|given|mentioned|available|found|visible|provided|specified|printed|applicable)\b|\bdoes not (show|contain|mention|have|include)\b|^\W*(none|null|n/?a|nil|no|blank|empty)?\W*$",
    re.I,
)
_BLIND = re.compile(
    r"\b(cannot|can't|can not|could not|unable to) (be )?read\b|\b(don['’]?t|do not) know\b|\b(unreadable|illegible)\b|\bnot (legible|readable|clear)\b",
    re.I,
)
_MARKED = re.compile(r"</?illegible\w*>", re.I)  # Patram's own marks for print that it cannot read, or not fully
_MONTH = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_UNIT = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_UNIT.update({w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())})
_SCALE = {
    "hundred": 100,
    "thousand": 1000,
    "lakh": 10**5,
    "lac": 10**5,
    "lakhs": 10**5,
    "crore": 10**7,
    "million": 10**6,
}
_FADED = re.compile(
    r"(?<![\d.,])(?<!\d )(\d{1,2}(?: \d{2})* \d{3}|\d{1,3}(?: \d{3})+)(?: (\d{2}))?(?![\d.,]| \d)"
)  # "25 665 00": on a worn copy the comma and the point are gone
_CURRENCY = re.compile(
    r"(?<![a-z])(rs|inr|rupees|rupee|rm|rp|idr|myr|usd)(?![a-z])\.?|[₹$]|/-|रु(पये|पए)?\.?", re.I
)  # also when it is glued to the digits: "RM8.35"
_TITLE = re.compile(
    r"^\s*((shri|smt|sri|kumari|km|mr|mrs|ms|dr|md|miss|late)\b\.?[\s/]*|(श्रीमती|सुश्री|श्री|कुमारी|डॉ)[.\s/]+)+", re.I
)
_FIGURES = str.maketrans("०१२३४५६७८९", "0123456789")


def unclear(text):
    """Did Patram mark (part of) this print as hard to read?"""
    return bool(_MARKED.search(text or ""))


def plain(text):
    """The reading without Patram's marks for unclear print."""
    return _MARKED.sub("", text or "").strip()


def written(text):
    """The same print can be stored in two ways: a letter with its dot as one sign or as two, and figures in Hindi or in Latin."""
    return unicodedata.normalize("NFC", text or "").translate(_FIGURES)


def foreign(text):
    """Is there a letter that is not Latin?"""
    return any(c.isalpha() and c > "\u024f" for c in text or "")


def silent(text):
    """Did the witness decline to give a value? Returns "missing", "unreadable" or None."""
    t = plain(text)
    if _BLIND.search(t) or (unclear(text) and not t):
        return "unreadable"
    return "missing" if _GONE.search(t) else None


def numbers(text, rupiah=False, join=True):
    """Every number written in digits in the text, as floats. Indian and western grouping both work. `join` also reads "25 665 00" as 25,665.00."""
    out = []
    text = _CURRENCY.sub(" ", written(text))
    text = _FADED.sub(lambda m: m[1].replace(" ", "") + (f".{m[2]}" if m[2] else ""), text) if join else text
    for m in re.finditer(r"(?<![\w.])[-+]?\d[\d,.]*", text):
        t = m.group().rstrip(".,")
        if rupiah and re.fullmatch(r"[-+]?\d{1,3}([.,]\d{3})+", t):
            t = re.sub(r"[.,]", "", t)
        t = t.replace(",", "")
        if t.count(".") <= 1:
            try:
                out.append(float(t))
            except ValueError:
                pass
    return out


def from_words(text):
    """'One Lakh Twenty Four Thousand Eight Hundred Fifty' -> 124850. None when it is not a number in words."""
    total = part = 0
    seen = False
    for w in re.findall(r"[a-z]+", (text or "").lower()):
        if w in _UNIT:
            part += _UNIT[w]
            seen = True
        elif w == "hundred" and seen:
            part = (part or 1) * 100
        elif w in _SCALE and seen:
            total += (part or 1) * _SCALE[w]
            part = 0
        elif seen and w not in ("and", "rupees"):
            break
    return total + part if seen else None


def to_words(n):
    """124850 -> 'One Lakh Twenty Four Thousand Eight Hundred Fifty', as Indian forms write it."""
    n = int(n)
    unit = {v: k.capitalize() for k, v in _UNIT.items()}
    if n < 0:
        return "Minus " + to_words(-n)
    if n < 100:
        return unit[n] if n in unit else unit[n - n % 10] + " " + unit[n % 10]
    size, name = next(
        (s, w) for s, w in ((10**7, "Crore"), (10**5, "Lakh"), (1000, "Thousand"), (100, "Hundred")) if n >= s
    )
    return f"{to_words(n // size)} {name}" + (f" {to_words(n % size)}" if n % size else "")


def day(text):
    """A date as YYYY-MM-DD. Indian order: the day comes first."""
    t = written(text)
    y = m = d = None
    if g := re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", t):
        y, m, d = map(int, g.groups())
    elif g := re.search(r"\b(\d{1,2})\s*[-/. ]\s*(\d{1,2})\s*[-/. ]\s*(\d{4}|\d{2})\b", t):
        d, m, y = map(int, g.groups())
    elif g := re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/.,]*([a-z]{3,9})[\s\-/.,']*(\d{4}|\d{2})\b", t, re.I):
        d, m, y = int(g[1]), _MONTH.get(g[2][:3].lower()), int(g[3])
    elif g := re.search(r"\b([a-z]{3,9})[\s\-.]*(\d{1,2})(?:st|nd|rd|th)?[\s,\-]+(\d{4}|\d{2})\b", t, re.I):
        m, d, y = _MONTH.get(g[1][:3].lower()), int(g[2]), int(g[3])
    try:
        return datetime.date(y + 2000 if y < 100 else y, m, d).isoformat()
    except (TypeError, ValueError):
        return None


def squash(text):
    return re.sub(r"[^a-z0-9\u0900-\u0963\u0970-\u0dff]", "", written(text).lower())


def key(text, typ):
    """The form in which two readings are compared. Empty when no value of this type is there."""
    if not text or silent(text):
        return ""
    text = plain(text)
    if typ in ("money", "number", "rupiah"):
        n = numbers(text, typ == "rupiah")
        n = n or ([w] if (w := from_words(text)) is not None else [])
        return f"{abs(n[0]):.4f}".rstrip("0").rstrip(".") if n else ""  # a discount may be printed as -500 or as 500
    if typ == "date":
        return day(text) or squash(text)
    if typ == "name":
        return squash(_TITLE.sub("", text))
    return squash(text)


def same(a, b, typ):
    ka = key(a, typ)
    return bool(ka) and ka == key(b, typ)


def holds(text, value, typ):
    """Is this value somewhere in a longer piece of transcribed text?"""
    text = plain(text)
    if not text or not key(value, typ):
        return False
    if typ in ("money", "number", "rupiah"):
        return any(
            abs(abs(n) - float(key(value, typ))) < 5e-5
            for join in (True, False)
            for n in numbers(text, typ == "rupiah", join)
        )
    if typ == "date":
        return key(value, typ) in {day(text[i:]) for i in [m.start() for m in re.finditer(r"\b\w", text)]}
    return key(value, typ) in squash(text)


def label(text, value, typ):
    """The label that Patram copied for a value, without the value itself. Empty if it saw none."""
    t = plain(text).replace(value, " ") if value else ""
    t = " ".join(t.replace('"', " ").split()).strip(" :.-=|")[:60]
    return (
        ""
        if len(t) < 2
        or not re.search(r"[^\W\d_]", t)
        or silent(t)
        or re.match(r"no label\b", t, re.I)
        or same(t, value, typ)
        else t
    )


_VAGUE = set("the of an on in by for to and or number name amount given date this is".split())


def shared(label, name):
    """Which part of the telling words in the name of a field does a printed label have? "Present" has a third of "present meter reading"."""
    label, name = (re.findall(r"[a-z]{3,}", re.sub(r"\bsub[\s-]+total", "subtotal", t.lower())) for t in (label, name))
    tell = set(name) - _VAGUE
    same_word = lambda a, b: a == b or min(len(a), len(b)) > 3 and (a.startswith(b) or b.startswith(a))
    return sum(any(same_word(w, x) for x in label) for w in tell) / max(1, len(tell))


def edits(a, b):
    """How many single-character changes turn one reading into the other."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]
