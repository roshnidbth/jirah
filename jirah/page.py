"""What Jirah does to the paper itself: make a clean copy, find the ink under a point, cover it, and look closer."""

import cv2
import numpy as np


def _ink(gray, soft):
    """Dark marks on the paper as a 0/1 mask, without table lines. Works on uneven light and grey photocopies."""
    h, w = gray.shape
    k = max(15, int(w * 0.03)) | 1
    paper = cv2.morphologyEx(cv2.GaussianBlur(gray, (3, 3), 0), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    depth = cv2.subtract(paper, gray)
    level, _ = cv2.threshold(depth, 0, 255, cv2.THRESH_OTSU)
    ink = (depth > (max(9, 0.3 * level) if soft else max(20, 0.6 * level))).astype(np.uint8)
    for size in ((max(60, int(w * 0.15)), 1), (1, max(40, int(w * 0.07)))):
        line = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones(size[::-1], np.uint8))
        t = max(5, int(w * 0.012))
        fat = cv2.morphologyEx(line, cv2.MORPH_OPEN, np.ones((t, 1) if size[1] == 1 else (1, t), np.uint8))
        ink[cv2.dilate(line & (1 - fat), np.ones((3, 3), np.uint8)) > 0] = (
            0  # only thin strokes are ruled lines; blurred words are fat
        )
    return ink


def _marks(gray, x, y, soft):
    """The printed marks (letters, or pieces of them) around a point, as boxes, and the corner of the part of the page they were taken from."""
    H, W = gray.shape
    rx, ry = int(0.27 * W), max(30, int(0.05 * H))
    X0, Y0 = max(0, int(x) - rx), max(0, int(y) - ry)
    win = gray[Y0 : int(y) + ry, X0 : int(x) + rx]
    st = cv2.connectedComponentsWithStats(_ink(win, soft), connectivity=8)[2] if win.size else np.zeros((0, 5))
    lo = max(4, W * 0.0035)
    return [
        (a + X0, b + Y0, a + c + X0, b + d + Y0)
        for a, b, c, d, s in st[1:].tolist()
        if d >= lo and d <= 0.075 * W and c <= 0.4 * W and s >= lo
    ]


def _grow(parts, seed, x, chars, W):
    """Grow one mark into the words around it. `chars` is how long the value should be."""
    row = [b for b in parts if min(b[3], seed[3]) - max(b[1], seed[1]) > 0.35 * min(b[3] - b[1], seed[3] - seed[1])]
    tall = max(float(np.percentile([b[3] - b[1] for b in row], 85)), 0.0085 * W)
    mid = (seed[1] + seed[3]) / 2
    row = sorted(b for b in row if abs((b[1] + b[3]) / 2 - mid) < 0.75 * tall)
    words = []
    for b in row:
        if words and b[0] - words[-1][2] < 0.33 * tall:
            w = words[-1]
            words[-1] = [w[0], min(w[1], b[1]), max(w[2], b[2]), max(w[3], b[3])]
        else:
            words.append(list(b))
    gap = lambda w: max(w[0] - x, x - w[2], 0)
    i = j = min(range(len(words)), key=lambda k: gap(words[k]))
    room = max(1.25 * chars * tall, 2.5 * tall)
    while True:
        side = [(x - words[i - 1][2], -1)] if i > 0 and words[i][0] - words[i - 1][2] < 1.15 * tall else []
        side += [(words[j + 1][0] - x, 1)] if j + 1 < len(words) and words[j + 1][0] - words[j][2] < 1.15 * tall else []
        side = [
            s for s in side if (words[j][2] - words[i - 1][0] if s[1] < 0 else words[j + 1][2] - words[i][0]) <= room
        ]
        if not side:
            break
        if min(side)[1] < 0:
            i -= 1
        else:
            j += 1
    grp = words[i : j + 1]
    pad = 0.18 * tall
    return (
        int(grp[0][0] - pad),
        int(min(w[1] for w in grp) - pad),
        int(grp[-1][2] + pad) + 1,
        int(max(w[3] for w in grp) + pad) + 1,
    )


def _stretch(gray, box, x, chars):
    """Where a crease, a stain or noise joins or breaks the letters, a frame can end in the middle of the value. If it is clearly too short for that
    many characters, follow the line of print, column by column, until there is a real gap."""
    H, W = gray.shape
    x0, y0, x1, y1 = box
    tall = (y1 - y0) / 1.36
    if tall > 0.04 * W or x1 - x0 >= 0.62 * chars * tall:
        return box
    X0 = max(0, int(x) - int(0.27 * W))
    win = gray[max(0, y0 - int(tall)) : y1 + int(tall), X0 : int(x) + int(0.27 * W)]
    top = min(y0, int(tall))
    ink = _ink(win, True)[top : top + y1 - y0]
    full = ink.sum(0) >= max(2, 0.1 * (y1 - y0))
    gap, room = 0.8 * tall, 1.05 * chars * tall
    a, b = max(0, x0 - X0), min(len(full), x1 - X0)
    for _ in range(2):  # to the right first: values start at the left more often than they end at the right
        i = last = b
        while i < len(full) and i - last <= gap and i - a <= room:
            last = i + 1 if full[i] else last
            i += 1
        b = max(b, last)
        i = last = a
        while i > 0 and last - i <= gap and b - i <= room:
            last = i - 1 if full[i - 1] else last
            i -= 1
        a = min(a, last)
    pad = int(0.18 * tall)
    return (min(x0, a + X0 - pad), y0, max(x1, b + X0 + pad), y1)


def ink_box(gray, x, y, chars=12, soft=False):
    """Grow one point into the box of the printed words it sits on. Returns (box, on_ink); on_ink is False when there is only blank paper."""
    W = gray.shape[1]
    parts = _marks(gray, x, y, soft)
    far = lambda b: max(b[0] - x, x - b[2], 0) + 2.0 * max(b[1] - y, y - b[3], 0)
    if not parts or far(seed := min(parts, key=far)) > 0.03 * W:
        return (
            ((int(x - 0.09 * W), int(y - 0.013 * W), int(x + 0.09 * W), int(y + 0.013 * W)), False)
            if soft
            else ink_box(gray, x, y, chars, True)
        )
    box = _stretch(gray, _grow(parts, seed, x, chars, W), x, chars)
    if not soft and box[3] - box[1] < 0.0155 * W and (faint := ink_box(gray, x, y, chars, True))[1]:
        return faint  # blurred print: accept lighter marks
    return box, True


def around(gray, box, x, y, on_ink=True, chars=12, most=6):
    """Other print near a spot, nearest first. The right-hand side comes first, because Patram often points at the label instead of the value."""
    out = []
    for soft in (False, True):
        x0, y0, x1, y1 = box if on_ink else (x, y, x, y)
        parts = _marks(gray, x, y, soft)
        taken = [box] * on_ink + out
        mid = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        far = lambda b: (0.35 * (b[0] - x1) if b[0] > x1 else max(0, x0 - b[2])) + 2.4 * max(b[1] - y1, y0 - b[3], 0)
        while len(out) < most // 2 * (1 + soft) + (0 if soft else 1):
            parts = [
                b for b in parts if not any(t[0] <= mid(b)[0] <= t[2] and t[1] <= mid(b)[1] <= t[3] for t in taken)
            ]
            if not parts:
                break
            seed = min(parts, key=far)
            g = _grow(parts, seed, seed[0] if seed[0] >= x1 else mid(seed)[0], chars, gray.shape[1])
            taken.append(g)
            out.append(g)
            if not (g[0] <= mid(seed)[0] <= g[2] and g[1] <= mid(seed)[1] <= g[3]):
                parts.remove(seed)
    return out[:most]


def _rows(x, y, lean, fan):
    return (y - lean * x) / (
        1 + fan * x
    )  # which line of print a mark belongs to, if all lines lean by `lean` and spread out by `fan`


def straighten(im, width=800, most=20000):
    """On a photo the lines of print lean, and Patram slips into the next row. Find the view in which they run level: there the marks of a line
    fall into the same rows of the picture. Returns the page seen that way and the matrix that takes a point there. A level page is left alone.
    """
    H, W = im.shape[:2]
    k = width / W
    gray = cv2.cvtColor(
        cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY
    )
    y, x = np.nonzero(_ink(gray, False))
    keep = np.random.default_rng(0).permutation(len(x))[:most]
    if len(x) < 500:
        return im, np.eye(3)
    h = gray.shape[0]
    x, y = x[keep] / width - 0.5, (y[keep] - h / 2) / width
    sharp = lambda lean, fan: float(
        (np.bincount(np.clip((_rows(x, y, lean, fan) * width + h).astype(int), 0, 2 * h)).astype(float) ** 2).sum()
    )
    best = max(
        ((a, f) for a in np.arange(-0.24, 0.241, 0.012) for f in (-0.12, -0.08, -0.04, 0, 0.04, 0.08, 0.12)),
        key=lambda p: sharp(*p),
    )
    for da, df in ((0.006, 0.02), (0.003, 0.01), (0.0015, 0.005)):
        best = max(
            ((best[0] + i * da, best[1] + j * df) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda p: sharp(*p)
        )
    if (abs(best[0]) < 0.012 and abs(best[1]) < 0.03) or sharp(*best) < 1.08 * sharp(0, 0):
        return im, np.eye(3)
    lean, fan = best
    c = np.array([[1 / W, 0, -0.5], [0, 1 / W, -H / (2 * W)], [0, 0, 1]])
    T = np.array([[1, lean, 0], [-lean, 1, 0], [fan, 0, 1.0]]) @ c
    p = np.array([[0, 0, 1], [W, 0, 1], [W, H, 1], [0, H, 1.0]]) @ T.T
    p = p[:, :2] / p[:, 2:]
    lo, hi = p.min(0), p.max(0)
    T = np.array([[W, 0, -W * lo[0]], [0, W, -W * lo[1]], [0, 0, 1.0]]) @ T
    w, h = np.ceil((hi - lo) * W).astype(int)
    return (
        cv2.warpPerspective(
            im,
            T,
            (int(w), int(h)),
            flags=cv2.INTER_CUBIC,
            borderValue=tuple(float(v) for v in np.median(im.reshape(-1, 3), axis=0)),
        ),
        T,
    )


def _even(im):
    """Even out the light: bare paper becomes white everywhere, whatever its shade."""
    h, w = im.shape[:2]
    k = min(1.0, 360 / w)
    small = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    paper = np.dstack(
        [
            cv2.GaussianBlur(
                cv2.morphologyEx(cv2.medianBlur(c, 3), cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8)), (0, 0), 5
            )
            for c in cv2.split(small)
        ]
    )
    return np.clip(im / np.maximum(cv2.resize(paper, (w, h)).astype(np.float32), 40) * 250, 0, 255).astype(np.uint8)


def _softness(gray):
    """How soft the edges of the print are, sideways and up and down, as the width (sigma) of a blur in pixels. About 0 for sharp print."""
    g = gray.astype(np.float32)
    out = []
    for d in ((1, 0), (0, 1)):
        a, b = (np.abs(cv2.Sobel(cv2.GaussianBlur(g, (0, 0), s), cv2.CV_32F, *d)) for s in (1.0, 2.5))
        m = a > np.percentile(a, 98)
        r = float(np.median(a[m] / np.maximum(b[m], 1e-3))) if m.any() else 9.0
        out.append(
            max(0.0, (6.25 - r * r) / (r * r - 1)) ** 0.5 if r > 1.02 else 6.0
        )  # the more an extra blur changes an edge, the sharper it was
    return out


def _sharpen(im, sx, sy, keep):
    """Undo a blur of these widths (Wiener filter). `keep` holds back the noise."""
    n = 2 * int(4 * max(sx, sy) + 4) + 1
    f = np.fft.fftfreq(n)
    g = np.exp(-2 * np.pi**2 * ((sx * f[None]) ** 2 + (sy * f[:, None]) ** 2))
    k = np.fft.fftshift(np.fft.ifft2(g / (g * g + keep)).real)
    return cv2.filter2D(im, -1, (k / k.sum()).astype(np.float32), borderType=cv2.BORDER_REPLICATE)


def _lift(im):
    """Take stamps and signatures off the print. Black print is dark in all three colours, a coloured ink is light in at least one. Only large
    coloured strokes that cross black print are faded, so handwriting in blue ink stays, and so do coloured headings."""
    W = im.shape[1]
    fat = lambda m, n: cv2.dilate(m, np.ones((n, n), np.uint8))
    v, lab = im.max(2), cv2.cvtColor(cv2.GaussianBlur(im, (3, 3), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    tint = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    colour = ((im.min(2) < 165) & (tint > 18)).astype(np.uint8)
    black = ((v < 105) & (tint < 18)).astype(np.uint8)
    k = max(5, int(0.02 * W))
    colour &= 1 - fat(
        cv2.morphologyEx(colour, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)), 5
    )  # a filled area is part of the form
    for size in ((1, max(40, int(W * 0.07))), (max(40, int(W * 0.07)), 1)):
        black &= 1 - fat(cv2.morphologyEx(black, cv2.MORPH_OPEN, np.ones(size, np.uint8)), 3)  # and so is a ruled line
    n, label, st, _ = cv2.connectedComponentsWithStats(fat(colour, 3), connectivity=8)
    big = np.minimum(st[:, 2], st[:, 3]) > 0.04 * W
    big[0] = False
    if not big.any():
        return im
    m, part, ps, _ = cv2.connectedComponentsWithStats(black, connectivity=8)
    own = np.bincount(part[fat(colour, 5) == 0], minlength=m) > 0.35 * ps[:, 4]
    own[0] = False  # print of its own, not the dark middle of a coloured stroke
    touch = np.bincount(label[(fat(own[part].astype(np.uint8), 5) > 0) & (label > 0)], minlength=n)
    off = big & (touch > 40)
    x0, y0, x1, y1 = st[:, 0], st[:, 1], st[:, 0] + st[:, 2], st[:, 1] + st[:, 3]
    for i in np.flatnonzero(off):
        off |= (
            (x0 >= x0[i]) & (y0 >= y0[i]) & (x1 <= x1[i]) & (y1 <= y1[i])
        )  # the words inside a round stamp go with it
    if not off.any():
        return im
    zone = fat(off[label].astype(np.uint8), 7) > 0
    out = im.copy()
    out[zone] = np.maximum(im, (np.clip((v.astype(np.float32) - 55) / 80, 0, 1) * 250)[..., None])[zone].astype(
        np.uint8
    )
    return out


def _unshade(im, width=600):
    """Take the shadows of folds and the rings of cups off the paper. They are wider than the strokes of the print, narrower than a filled area,
    have soft edges, unlike printed lines, and run on across a good part of the page. Only the shade is taken away; the print under it stays.
    """
    H, W = im.shape[:2]
    w, h = width, max(1, round(H * width / W))
    dark = cv2.subtract(np.full((h, w, 3), 250, np.uint8), cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA))
    opened = lambda d, n: cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((n, n), np.uint8))

    def along(
        d, run
    ):  # what is at least this dark for `run` pixels in some direction. Sideways the run must be longer, or a blurred word would do
        out = np.zeros_like(d)
        for a in np.arange(0, np.pi, np.pi / 12):
            r = run if a else 2.3 * run
            c = int(r / 2) + 1
            x, y = np.cos(a) * r / 2, np.sin(a) * r / 2
            k = np.zeros((2 * c + 1, 2 * c + 1), np.uint8)
            cv2.line(k, (round(c - x), round(c - y)), (round(c + x), round(c + y)), 1)
            out = np.maximum(out, cv2.morphologyEx(d, cv2.MORPH_OPEN, k))
        return out

    grey = dark.mean(2).astype(np.uint8)
    band = (cv2.subtract(along(opened(grey, 3), 26), opened(grey, 9)) > 12).astype(np.uint8)
    n, part, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(band, np.ones((5, 5), np.uint8)), connectivity=8)
    far = (np.maximum(st[:, 2], st[:, 3]) > 0.4 * w) | (np.minimum(st[:, 2], st[:, 3]) > 0.13 * w)
    far[0] = False
    full = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    step = cv2.dilate(
        cv2.magnitude(*(cv2.Sobel(full, cv2.CV_32F, *d, scale=1 / 8) for d in ((1, 0), (0, 1)))),
        np.ones((3, 3), np.uint8),
    )
    step = cv2.resize(step, (w, h), interpolation=cv2.INTER_NEAREST) / np.maximum(grey, 1)
    for i in np.flatnonzero(far):
        far[i] = np.median(step[(part == i) & (band > 0)]) < 0.4
    if not far.any():
        return im
    zone = cv2.dilate(far[part].astype(np.uint8), np.ones((7, 7), np.uint8))
    shade = cv2.subtract(along(dark, 16), opened(dark, 9)) * zone[..., None]
    shade = cv2.resize(cv2.GaussianBlur(shade, (0, 0), 0.6), (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    return np.clip(im * (250 / np.maximum(250 - shade, 40)), 0, 255).astype(np.uint8)


def clean(im, wide=1400, area=2.8e6):
    """A clean copy of a worn page: straight, large enough, evenly lit, sharper, without fold shadows and without stamps over the print. Nothing is
    drawn or guessed.
    Returns the copy, the matrix that takes a point of the page to the copy, and what was done, in words."""
    flat, T = straighten(im)
    done = [] if flat is im else ["turned straight"]
    H, W = flat.shape[:2]
    soft = _softness(cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY))
    k = min(wide / W, (area / (W * H)) ** 0.5)
    k = k if k > 1.15 else 1.0
    if k > 1:
        flat = cv2.resize(flat, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        T = np.diag([k, k, 1.0]) @ T
        done.append("enlarged")
    lit = _even(flat)
    done += ["evenly lit"] if np.abs(lit.astype(int) - flat).mean() > 12 else []
    out = _unshade(lit) if max(soft) <= 1.0 else lit
    done += ["fold shadows and stains lightened"] if out is not lit else []
    if max(soft) > 1.0:
        g = out[..., 1].astype(np.float32)
        bare = cv2.erode((g > 225).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        noise = (
            float((g - cv2.GaussianBlur(g, (0, 0), 1.5))[bare].std()) if bare.any() else 3.0
        )  # the grain of bare paper
        out = _sharpen(out, *(min(max(s, 0.8), 4.5) * k for s in soft), min(0.2, 0.004 + 0.008 * noise**2))
        done.append("sharpened")
    free = _lift(out)
    return free, T, done + (["stamps taken off the print"] if free is not out else [])


def move(points, T):
    p = np.c_[np.asarray(points, float).reshape(-1, 2), np.ones(len(points))] @ T.T
    return p[:, :2] / p[:, 2:]


def seen(box, T, im):
    """A box after `move`, as an upright box on the picture im."""
    x0, y0, x1, y1 = box
    c = move([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], T)
    return [int(v) for v in clip((*c.min(0), *c.max(0)), im)]


def clip(box, im):
    h, w = im.shape[:2]
    return max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2])), min(h, int(box[3]))


def cover(im, *boxes):
    """Paint the paper's own colour over a spot, so that only the value is gone."""
    out = im.copy()
    for box in boxes:
        x0, y0, x1, y1 = clip(box, im)
        p = max(3, (y1 - y0) // 4)
        X0, Y0, X1, Y1 = clip((x0 - p, y0 - p, x1 + p, y1 + p), im)
        ring = np.ones((Y1 - Y0, X1 - X0), bool)
        ring[y0 - Y0 : y1 - Y0, x0 - X0 : x1 - X0] = False
        px = im[Y0:Y1, X0:X1][ring]
        out[y0:y1, x0:x1] = np.median(px[px.sum(1) >= np.median(px.sum(1))], axis=0) if len(px) else 255
    return out


TILE = (
    266,
    112,
)  # Patram cuts a picture into tiles: n tiles side by side are 266 n + 112 pixels wide. Other shapes get stretched.


def _side(n):
    return TILE[0] * n + TILE[1]


def _paper(cut):
    px = cut.reshape(-1, 3)
    return np.median(px[px.sum(1) >= np.median(px.sum(1))], axis=0)


def _zoom(cut, k):
    return (
        cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
        if abs(k - 1) > 0.02
        else cut
    )


def cutout(im, box, tall=46, wide=770):
    """Only this spot, enlarged. Nothing else of the page can be seen."""
    x0, y0, x1, y1 = clip(box, im)
    cut = im[y0 : max(y1, y0 + 6), x0 : max(x1, x0 + 6)]
    h, w = cut.shape[:2]
    return _zoom(cut, min(max(0.6, tall / h), 4.0, wide / w))


def line(im, box):
    """The line of print that a spot belongs to, from far enough to the left to show the label of the value."""
    x0, y0, x1, y1 = box
    W = im.shape[1]
    h = y1 - y0
    return [int(v) for v in clip((x0 - 0.55 * W, y0 - 0.35 * h, x1 + 0.04 * W, y1 + 0.35 * h), im)]


def sheet(im, boxes, tall=46, row=74, tiles=3):
    """The evidence sheet: every spot cut out, enlarged and numbered, one below the other."""
    H = next((_side(n) for n in range(1, 9) if len(boxes) * row + 16 <= _side(n)), len(boxes) * row + 16)
    out = np.full((H, _side(tiles), 3), 255, np.uint8)
    gap = (H - 16) / max(1, len(boxes))
    gap = min(gap, 1.6 * row)
    for i, b in enumerate(boxes):
        cut = cutout(im, b, tall, _side(tiles) - 140)[: row - 6]
        y = int(8 + i * gap)
        cv2.putText(out, f"{i + 1}.", (12, y + 46), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (150, 60, 0), 2, cv2.LINE_AA)
        t = y + (row - cut.shape[0]) // 2
        out[t : t + cut.shape[0], 100 : 100 + cut.shape[1]] = cut
        if i:
            cv2.line(out, (0, y - 1), (_side(tiles), y - 1), (205, 205, 205), 1)
    return out


def _around(shape, box, tall=32, tiles=(4, 2)):
    """Where to look: the area around a spot in which its label should stand (to the left or above), and how much to enlarge it."""
    x0, y0, x1, y1 = box
    H, W = shape[:2]
    w, h = _side(tiles[0]), _side(tiles[1])
    k = min(max(1.0, tall / max(5, y1 - y0)), 3.0, 0.62 * w / max(8, x1 - x0))
    rw, rh = min(W, w / k), min(H, h / k)
    X = min(max(0, (x0 + x1) / 2 - 0.62 * rw), W - rw)
    Y = min(max(0, (y0 + y1) / 2 - 0.6 * rh), H - rh)
    return (X, Y, X + rw, Y + rh), k, (w, h)


def window(im, box):
    """The neighbourhood of a spot, enlarged, and its area on the page."""
    area, k, (w, h) = _around(im.shape, box)
    X, Y, X1, Y1 = map(int, area)
    cut = _zoom(im[Y:Y1, X:X1], k)[:h, :w]
    out = np.full((h, w, 3), _paper(cut), np.uint8)
    out[: cut.shape[0], : cut.shape[1]] = cut
    return out, area


def inside(box, area):
    """Does this area show the spot together with the place where its label should be?"""
    x0, y0, x1, y1 = box
    h = y1 - y0
    w = area[2] - area[0]
    return (
        x1 + 0.3 * h <= area[2]
        and y1 + 0.3 * h <= area[3]
        and (y0 - 1.5 * h >= area[1] or area[1] <= 0)
        and (x0 - 0.25 * w >= area[0] or area[0] <= 0)
    )


def neighbourhoods(shape, boxes):
    """As few areas as possible that show every spot with its label: [(area, the numbers of its spots, the number of the spot it is centred on)]"""
    left = list(range(len(boxes)))
    area = [_around(shape, b)[0] for b in boxes]
    out = []
    while left:
        show = {i: [j for j in left if j == i or inside(boxes[j], area[i])] for i in left}
        best = max(left, key=lambda i: len(show[i]))
        out.append((area[best], show[best], best))
        left = [j for j in left if j not in show[best]]
    return out


def windows(im, boxes):
    """The same as pictures: [(picture, the numbers of its spots)]"""
    return [(window(im, boxes[c])[0], mine) for _, mine, c in neighbourhoods(im.shape, boxes)]
