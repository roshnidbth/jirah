"""The trade-off chart as an SVG: how much work is saved, and how many wrong answers slip through."""

COLOUR = {
    "Jirah": "#257de0",
    "Token probability": "#f47230",
    "Asked in two ways": "#00b894",
    'Patram, told to say "I don\'t know"': "#f2a600",
}
DOTS = list(COLOUR)[3:]  # this one has no bar to move, so it is a single point
INK, SOFT, GRID = "#17213b", "#4d5872", "#e3e7e1"


def tradeoff(res, W=760, H=430, L=58, R=22, T=92, B=52, titles=True):
    points = {
        k: [[m["automatic"], m["error"]]]
        for m in res["methods"]
        if (k := m["method"]) in DOTS and k not in res["curves"]
    } | {k: c[:1] for k, c in res["curves"].items() if k in DOTS}
    shown = [k for k in COLOUR if k in res["curves"] or k in points]
    promise = f"Promise: at most {100 * res['risk']:.0f}% wrong"
    rows, x = [[]], L - 40
    for k in [*shown, promise]:
        if x + 23 + 7 * len(k) > W - 4:
            rows.append([])
            x = L - 40
        rows[-1].append((k, x))
        x += 40 + 7 * len(k)
    T = (T if titles else 44) + 20 * (len(rows) - 1)
    base = res["patram_wrong"] / res["questions"]
    step = next(s for s in (0.002, 0.005, 0.01, 0.02, 0.05) if base * 1.15 / s <= 7)
    top = step * int(base * 1.15 / step + 0.999)
    X = lambda v: L + v * (W - L - R)
    Y = lambda v: H - B - min(v, top) / top * (H - B - T)
    pct = lambda v, d=0: f"{100 * v:.{d}f}%"
    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Mukta, \'Segoe UI\', Arial, sans-serif" font-size="13" fill="{SOFT}"><rect width="{W}" height="{H}" fill="#fff"/>',
        (
            f'<text x="{L - 40}" y="26" font-size="17" font-weight="700" fill="{INK}">Wrong answers against work saved</text><text x="{L - 40}" y="46">{res["questions"]:,} test answers from {res["pages"]:,} pages that were never used for tuning</text>'
            if titles
            else ""
        ),
    ]
    for i, r in enumerate(rows):
        for k, x in r:
            ky, c = T - 26 - 20 * (len(rows) - 1 - i), COLOUR.get(k, SOFT)
            end = 'stroke-dasharray="4 3"' if k == promise else 'stroke-linecap="round"'
            o.append(
                (
                    f'<circle cx="{x + 8}" cy="{ky}" r="5" fill="{c}"/>'
                    if k in DOTS
                    else f'<line x1="{x}" x2="{x + 16}" y1="{ky}" y2="{ky}" stroke="{c}" stroke-width="2" {end}/>'
                )
                + f'<text x="{x + 23}" y="{ky + 4.5}">{k}</text>'
            )
    k = 0
    while k * step <= top + 1e-9:
        v = k * step
        k += 1
        o.append(
            f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{GRID}"/><text x="{L - 9}" y="{Y(v) + 4.5:.1f}" text-anchor="end">{pct(v, 1 if step < .01 else 0)}</text>'
        )
    o += [f'<text x="{X(v / 5):.1f}" y="{H - B + 20}" text-anchor="middle">{pct(v / 5)}</text>' for v in range(6)] + [
        f'<text x="{X(.5):.1f}" y="{H - 8}" text-anchor="middle">Answers that need no person</text>',
        f'<line x1="{L}" x2="{W - R}" y1="{Y(res["risk"]):.1f}" y2="{Y(res["risk"]):.1f}" stroke="{SOFT}" stroke-width="1.5" stroke-dasharray="6 4"/>',
    ]
    for k in reversed(shown):
        c = points[k] if k in DOTS else res["curves"][k]
        if k in DOTS:
            o.append(
                f'<circle cx="{X(c[0][0]):.1f}" cy="{Y(c[0][1]):.1f}" r="5" fill="{COLOUR[k]}" stroke="#fff" stroke-width="2"/>'
            )
        else:
            o.append(
                f'<path d="M{"L".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in c)}" fill="none" stroke="{COLOUR[k]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
            )
    halo = 'stroke="#fff" stroke-width="4" stroke-linejoin="round" paint-order="stroke"'  # text stays readable where a curve passes
    if (m := next((m for m in res["methods"] if m["method"] == "Jirah"), None)) and m["automatic"]:
        x = X(m["automatic"])
        near = [Y(b) for k in shown if k not in DOTS for a, b in res["curves"][k] if x - 165 < X(a) < x + 12]
        y = min([Y(res["risk"]), *near]) - 14  # above every curve that passes here, with a line down to the point
        halo += ' text-anchor="end" font-weight="700"'
        o.append(
            f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y + 5:.1f}" y2="{Y(m["error"]):.1f}" stroke="{INK}"/><circle cx="{x:.1f}" cy="{Y(m["error"]):.1f}" r="6" fill="{COLOUR["Jirah"]}" stroke="#fff" stroke-width="2"/><text x="{x + 6:.1f}" y="{y - 16:.1f}" {halo} fill="{INK}">{pct(m["automatic"], 1)} need no person,</text><text x="{x + 6:.1f}" y="{y:.1f}" {halo} fill="{INK}">{m["wrong"]} of them wrong</text>'
        )
    x, y = X(1), Y(base)
    o.append(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{SOFT}" stroke="#fff" stroke-width="2"/><text x="{x - 11:.1f}" y="{y - 9:.1f}" text-anchor="end">Patram alone: {pct(base, 1)} wrong</text>'
    )
    return "".join(o) + "</svg>\n"
