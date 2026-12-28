"""Talk to Patram 1.5 through any OpenAI-compatible server, for example `vllm serve`."""

import base64
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import cv2
import requests


@dataclass
class Reply:
    text: str
    tokens: list = field(default_factory=list)  # [piece, probability, runner-up piece, runner-up probability]
    end: float = 1.0  # how sure it was that the answer stops here

    @property
    def low(self):
        """Probability of the least certain piece of the answer."""
        return min((t[1] for t in self.tokens), default=0.0)

    @property
    def yes(self):
        """How likely "yes" was as the reply to a yes-or-no question."""
        a, p, b, q = self.tokens[0] if self.tokens else ("", 1.0, "", 0.0)
        return (
            p if a.strip().lower().startswith("y") else q if b.strip().lower().startswith("y") else max(0.0, 1 - p - q)
        )

    def odds(self, word):
        """How likely this one-word reply was: the probability of the reply itself or of the runner-up, whichever it is."""
        a, p, b, q = self.tokens[0] if self.tokens else ("", 0.0, "", 0.0)
        w = word.strip().lower()
        return p if a.strip().lower() == w else q if b.strip().lower() == w else 0.0

    @property
    def mean(self):
        return math.exp(sum(math.log(max(t[1], 1e-9)) for t in self.tokens) / len(self.tokens)) if self.tokens else 0.0

    def shaky(self, below=0.9):
        """The pieces Patram hesitated on, with what it nearly said instead."""
        return [[t[0], round(t[1], 3), t[2], round(t[3], 3)] for t in self.tokens if t[1] < below]


@dataclass
class Ask:
    """One question. `guess` is the likely answer, or a function that says how the text so far may go on. A guess only saves time: the
    reply is the same without it. `stop` ends the reply early."""

    prompt: str
    limit: int = 64
    guess: object = ""
    stop: str = ""
    hint: tuple = ()


def data_url(image):
    """A page is sent exactly as it was given (bytes); pictures made by Jirah are sent as PNG, without loss."""
    if isinstance(image, bytes):
        return (
            f"data:image/{'png' if image[:4] == bytes([137, 80, 78, 71]) else 'jpeg'};base64,"
            + base64.b64encode(image).decode()
        )
    return (
        "data:image/png;base64,"
        + base64.b64encode(cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1]).decode()
    )


class Patram:
    def __init__(self, url="http://localhost:8000/v1", model="patram", key="none", timeout=600, workers=12):
        self.pool = ThreadPoolExecutor(workers)
        self.url, self.model, self.timeout, self.http = url.rstrip("/"), model, timeout, requests.Session()
        self.http.headers["Authorization"] = f"Bearer {key}"
        self.http.mount("http", requests.adapters.HTTPAdapter(pool_maxsize=64))
        self.calls = 0

    def ask(self, image, q):
        """One question about one picture. Always the most likely answer (no randomness)."""
        body = dict(
            model=self.model,
            temperature=0,
            max_tokens=q.limit,
            logprobs=True,
            top_logprobs=2,
            skip_special_tokens=False,
            messages=[
                dict(
                    role="user",
                    content=[
                        dict(type="image_url", image_url=dict(url=data_url(image))),
                        dict(type="text", text=q.prompt),
                    ],
                )
            ],
        )
        if q.stop:
            body.update(stop=[q.stop], include_stop_str_in_output=True)
        for wait in (2, 8, 20, None):
            try:
                r = self.http.post(self.url + "/chat/completions", json=body, timeout=self.timeout)
                r.raise_for_status()
                break
            except requests.RequestException:
                if wait is None:
                    raise
                time.sleep(wait)
        self.calls += 1
        c = r.json()["choices"][0]
        toks = []
        for t in (c.get("logprobs") or {}).get("content") or []:
            alt = next((a for a in t["top_logprobs"] if a["token"] != t["token"]), dict(token="", logprob=-99))
            toks.append([t["token"], math.exp(t["logprob"]), alt["token"], math.exp(alt["logprob"])])
        end = [t[1] for t in toks if t[0].startswith("<|")]
        return Reply(
            (c["message"]["content"] or "").replace("<|im_end|>", "").strip(),
            [t for t in toks if not t[0].startswith("<|")],
            end[-1] if end else 1.0,
        )

    def many(self, image, asks):
        """Many questions about one page."""
        return list(self.pool.map(lambda q: self.ask(image, q), asks))

    def each(self, pairs):
        """One question each about many small pictures: [(image, Ask)]"""
        return list(self.pool.map(lambda j: self.ask(*j), pairs))


def point_in(text, width, height):
    """The first point in a reply, in pixels, or None. Patram writes <points coords="1 1 367 623">label</points>, scaled to 0-1000."""
    if m := re.search(r'coords="([^"]*)"', text or ""):
        for _, x, y in re.findall(r"(\d+) (\d{3,4}) (\d{3,4})", re.sub(r"^\s*[\d.]+ ", "", m[1])):
            if int(x) <= 1000 and int(y) <= 1000:
                return int(x) / 1000 * width, int(y) / 1000 * height
    if m := re.search(r'x="([\d.]+)"\s+y="([\d.]+)"', text or ""):
        return float(m[1]) / 100 * width, float(m[2]) / 100 * height
    return None
