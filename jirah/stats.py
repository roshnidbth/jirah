"""The small amount of statistics that the results rest on."""

import math

import numpy as np


def _betacf(a, b, x):
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 400):
        for n in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1 + n * d
            d = 1 / (d if abs(d) > 1e-300 else 1e-300)
            c = 1 + n / c
            c = c if abs(c) > 1e-300 else 1e-300
            h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return h


def beta_cdf(x, a, b):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    f = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    return f * _betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - f * _betacf(b, a, 1 - x) / b


def beta_ppf(p, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if beta_cdf(mid, a, b) < p else (lo, mid)
    return (lo + hi) / 2


def upper(wrong, n, conf=0.95):
    """Clopper-Pearson: with this confidence, the true error rate is not above the returned value."""
    return 1.0 if n == 0 or wrong == n else beta_ppf(conf, wrong + 1, n - wrong)


def interval(wrong, n, conf=0.95):
    t = (1 - conf) / 2
    return (0.0 if wrong == 0 or n == 0 else beta_ppf(t, wrong, n - wrong + 1), upper(wrong, n, 1 - t))


def curve(score, right):
    """Risk against coverage. Answers with equal scores are let in together, so ties cannot flatter anyone."""
    s, r = np.asarray(score, float), np.asarray(right, bool)
    order = np.argsort(-s, kind="stable")
    s, r = s[order], r[order]
    end = np.flatnonzero(np.append(s[1:] != s[:-1], True)) if len(s) else np.array([], int)
    wrong = np.cumsum(~r)[end] if len(s) else np.array([])
    n = end + 1
    return n / max(1, len(s)), wrong / np.maximum(n, 1), s[end] if len(s) else s, wrong, n


def coverage_at(score, right, risk):
    """The largest share of answers that can be let through while at most `risk` of them are wrong."""
    c, e, *_ = curve(score, right)
    ok = c[e <= risk + 1e-12]
    return float(ok.max()) if len(ok) else 0.0


def auc(score, right):
    """How often a right answer scores higher than a wrong one (ties count half). 0.5 is no better than a coin toss."""
    s, r = np.asarray(score, float), np.asarray(right, bool)
    a, b = s[r], np.sort(s[~r])
    return (
        float((np.searchsorted(b, a, "left") + np.searchsorted(b, a, "right")).sum() / (2 * len(a) * len(b)))
        if len(a) and len(b)
        else float("nan")
    )


def area(score, right):
    """Area under the risk-coverage curve. Smaller is better."""
    c, e, *_ = curve(score, right)
    return float(np.sum(np.diff(np.concatenate([[0], c])) * e)) if len(c) else 0.0


def proven(wrong, n, risk, conf=0.95):
    """Is the error rate below `risk` with this confidence? The same test as upper(wrong, n) <= risk, in one step."""
    return n > wrong and beta_cdf(risk, wrong + 1, n - wrong) >= conf


def certified_bar(score, right, risk, conf=0.95, start=0.5, step=0.01):
    """Learn then Test. The candidate bars let 50%, 51%, 52%, ... of the answers through. This order is fixed without looking at which answers
    are right, so walking along it and stopping at the first bar that is not proven safe keeps the promise with the given confidence.
    """
    s, r = np.asarray(score, float), np.asarray(right, bool)
    top = np.sort(s)[::-1]
    best = None
    for i in range(int(round((1 - start) / step)) + 1):
        bar = top[max(0, math.ceil((start + i * step) * len(s) - 1e-9) - 1)] if len(s) else -1
        if bar < 0:
            break  # from here on only answers that were sent to a person outright
        go = s >= bar
        if not proven(int((go & ~r).sum()), int(go.sum()), risk, conf):
            break
        best = float(bar)
    return best
