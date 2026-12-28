"""Check one page: hand over the file and the names of the fields, get every answer back with a status."""

import functools
import json
import re
import time

import cv2
import numpy as np

from . import judge as J, page as P, rules as R, show
from .engine import Jirah
from .patram import Ask

PROPOSE = 'Which fields are filled in on this page? Reply with a JSON list of their names only, without the values: at most 10 names, the most important first. Example: ["account number", "date of issue"]'


@functools.lru_cache(maxsize=2)
def open_page(data, longest=2600):
    """A JPG, PNG or PDF (first page) as an array and as a plain file: turned the right way up and not larger than needed."""
    if data[:5] == b"%PDF-":
        import pypdfium2

        im = pypdfium2.PdfDocument(data)[0].render(scale=200 / 72).to_numpy()[:, :, :3].copy()
    else:
        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise ValueError("this file is not a JPG, PNG or PDF")
    if (k := longest / max(im.shape[:2])) < 1:
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    return im, cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()


def as_field(line):
    """ "What is the due date?" asks for the field "due date". Any other question is asked word for word."""
    line = line.strip()
    m = re.fullmatch(r"(?:what|which|who|when) (?:is|are|was|were) (?:the )?(.+?)\s*\?", line, re.I)
    return dict(ask=m[1]) if m else dict(question=line) if line.endswith("?") else dict(ask=line)


def suggest(patram, data, most=10):
    """The names of the fields that a page fills in, read by Patram. A start for the person who decides which ones are needed."""
    text = patram.many(open_page(data)[1], [Ask(PROPOSE, 180, hint=("names", "page"))])[0].text
    out = {}
    for n in re.findall(r'"((?:[^"\\]|\\.)*)"', text):
        n = " ".join(json.loads(f'"{n}"').strip(" :.*").split())
        out.setdefault(n.lower(), n) if 1 < len(n) <= 60 else None
    return list(out.values())[:most]


def check(patram, data, fields, weights=None, page_id="page", step=lambda text: None):
    """`fields` is a list of names such as "account number", of questions, or of dicts with "ask" and "type" (money, number, date, name, id or text).

    Returns every answer with its status ("accept", "review" or "abstain") and all the questioning behind it, the page as a JPG, and its clean copy
    as a JPG.
    """
    t = time.time()
    step("Opening the page")
    _, jpg = open_page(data)
    qs = [as_field(f) if isinstance(f, str) else dict(f) for f in fields]
    qs = [
        dict(q, key=q.get("key", str(i)), type=q.get("type") or R.kind_of(q.get("ask") or q["question"]))
        for i, q in enumerate(qs)
    ]
    ev = Jirah(patram, step=step).examine(jpg, qs, page_id)
    step("Weighing the evidence")
    clean = P.clean(cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR))[0]
    return (
        dict(show.case(clean, ev, qs, weights or J.load()), seconds=round(time.time() - t, 1)),
        jpg,
        cv2.imencode(".jpg", clean, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes(),
    )


def connect(url=None, model="patram", local=None, int8=False):
    """Patram behind an OpenAI-compatible address, or loaded into this process."""
    if url:
        from .patram import Patram

        return Patram(url, model)
    from .local import LocalPatram

    return LocalPatram(local or "bharatgenai/Patram1.5-7B", int8=int8)


def options(parser):
    parser.add_argument(
        "--url", help="address of a server that runs Patram, for example http://localhost:8000/v1 of vLLM"
    )
    parser.add_argument("--model", default="patram", help="its name on that server")
    parser.add_argument(
        "--local",
        nargs="?",
        const="bharatgenai/Patram1.5-7B",
        help="load Patram here instead (a folder or a Hugging Face name)",
    )
    parser.add_argument(
        "--int8", action="store_true", help="store the weights in 8 bits, so that a 16 GB GPU is enough"
    )
    return parser
