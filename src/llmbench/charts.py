"""SVG line charts against concurrency, hand-built (no plotting dependency).

Three charts per set of run files, one line per setup, median of the repeats with a band
for their range (shown only when a setup was repeated), and a dashed SLO line:

- ``decode_per_user.svg``: decode speed per user, 1000 / TPOT p50 (tokens/s); SLO is a floor.
- ``ttft_p95.svg``: time to first token, p95 (ms); SLO is a ceiling.
- ``total_throughput.svg``: output tokens/s of the whole server; no SLO.

Static images for a README: white surface, a legend above the plot and direct labels at the
line ends, so a series is never told apart by colour alone. Colours are the first three
categorical slots of the dataviz reference palette, validated on white.
"""

from __future__ import annotations

import math
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from llmbench.capacity import Slo
from llmbench.report import aggregate

WIDTH, HEIGHT = 680, 380
PLOT = {"left": 64.0, "right": 560.0, "top": 72.0, "bottom": 320.0}
SURFACE, INK, INK_2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
FONT = "font-family='system-ui, -apple-system, Segoe UI, sans-serif'"


def _step(y_max: float) -> float:
    """Gridline step: a 1 / 2 / 2.5 / 5 × 10^k value giving about five gridlines."""
    raw = y_max / 5
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw - 1e-9)


def nice_max(value: float) -> float:
    """The axis top: ``value`` rounded up to a whole number of gridline steps."""
    if value <= 0:
        return 1.0
    step = _step(value)
    return math.ceil(value / step - 1e-9) * step


def y_px(value: float, y_max: float) -> float:
    span = PLOT["bottom"] - PLOT["top"]
    return PLOT["bottom"] - span * value / y_max


def _x_px(x: float, x_min: float, x_max: float) -> float:
    if x_max == x_min:
        return (PLOT["left"] + PLOT["right"]) / 2
    f = (math.log2(x) - math.log2(x_min)) / (math.log2(x_max) - math.log2(x_min))
    return PLOT["left"] + f * (PLOT["right"] - PLOT["left"])


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if v >= 100 else f"{v:,.1f}".rstrip("0").rstrip(".")


def line_chart(series: list[dict[str, Any]], *, title: str, y_label: str,
               slo: float | None = None, slo_label: str = "") -> str:
    """``series``: [{"name", "points": [(x, median, lo, hi), ...]}], in a fixed order."""
    xs = sorted({p[0] for s in series for p in s["points"]})
    x_min, x_max = (xs[0], xs[-1]) if xs else (1, 1)
    top = max([p[3] for s in series for p in s["points"]] + [slo or 0, 0])
    y_max = nice_max(top * 1.05)
    out = [
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {WIDTH} {HEIGHT}' width='{WIDTH}' "
        f"height='{HEIGHT}' role='img' aria-label={quoteattr(title)} data-y-max='{y_max:g}' {FONT}>",
        f"<title>{escape(title)}</title>",
        f"<rect width='{WIDTH}' height='{HEIGHT}' fill='{SURFACE}'/>",
        f"<text x='{PLOT['left']}' y='24' font-size='15' font-weight='600' fill='{INK}'>{escape(title)}</text>",
    ]
    # Legend, one row above the plot.
    lx = PLOT["left"]
    for i, s in enumerate(series):
        color = SERIES[i % len(SERIES)]
        out.append(f"<rect x='{lx}' y='38' width='12' height='12' rx='3' fill='{color}'/>")
        out.append(f"<text x='{lx + 18}' y='48' font-size='12' fill='{INK_2}'>{escape(s['name'])}</text>")
        lx += 30 + 7.2 * len(s["name"])
    if slo is not None:  # the SLO's label lives in the legend row, where no data can cover it
        out.append(f"<line x1='{lx}' x2='{lx + 22}' y1='44' y2='44' stroke='{INK_2}' "
                   f"stroke-width='1.5' stroke-dasharray='6 4'/>")
        out.append(f"<text x='{lx + 28}' y='48' font-size='12' fill='{INK_2}'>{escape(slo_label)}</text>")
    # Grid and axes.
    step = _step(y_max)
    v = 0.0
    while v <= y_max + 1e-9:
        y = y_px(v, y_max)
        out.append(f"<line x1='{PLOT['left']}' x2='{PLOT['right']}' y1='{y:.2f}' y2='{y:.2f}' "
                   f"stroke='{GRID}' stroke-width='1'/>")
        out.append(f"<text x='{PLOT['left'] - 8}' y='{y + 4:.2f}' font-size='11' fill='{INK_2}' "
                   f"text-anchor='end'>{_fmt(v)}</text>")
        v += step
    for x in xs:
        px = _x_px(x, x_min, x_max)
        out.append(f"<text x='{px:.2f}' y='{PLOT['bottom'] + 18}' font-size='11' fill='{INK_2}' "
                   f"text-anchor='middle'>{x:g}</text>")
    out.append(f"<text x='{(PLOT['left'] + PLOT['right']) / 2}' y='{PLOT['bottom'] + 40}' font-size='12' "
               f"fill='{INK_2}' text-anchor='middle'>Users at once (concurrent requests)</text>")
    out.append(f"<text transform='translate(16 {(PLOT['top'] + PLOT['bottom']) / 2}) rotate(-90)' "
               f"font-size='12' fill='{INK_2}' text-anchor='middle'>{escape(y_label)}</text>")
    # SLO line.
    if slo is not None:
        y = y_px(slo, y_max)
        out.append(f"<line x1='{PLOT['left']}' x2='{PLOT['right']}' y1='{y:.2f}' y2='{y:.2f}' "
                   f"stroke='{INK_2}' stroke-width='1.5' stroke-dasharray='6 4' data-slo='{slo:g}'/>")
    # Bands, then lines and markers, then end labels.
    ends = []
    for i, s in enumerate(series):
        color = SERIES[i % len(SERIES)]
        pts = sorted(s["points"])
        if any(p[2] != p[3] for p in pts):
            upper = [f"{_x_px(p[0], x_min, x_max):.2f},{y_px(p[3], y_max):.2f}" for p in pts]
            lower = [f"{_x_px(p[0], x_min, x_max):.2f},{y_px(p[2], y_max):.2f}" for p in reversed(pts)]
            out.append(f"<polygon points='{' '.join(upper + lower)}' fill='{color}' fill-opacity='0.18' "
                       f"data-band={quoteattr(s['name'])}/>")
    for i, s in enumerate(series):
        color = SERIES[i % len(SERIES)]
        pts = sorted(s["points"])
        coords = [(_x_px(p[0], x_min, x_max), y_px(p[1], y_max)) for p in pts]
        out.append(f"<polyline points='{' '.join(f'{x:.2f},{y:.2f}' for x, y in coords)}' fill='none' "
                   f"stroke='{color}' stroke-width='2' stroke-linejoin='round' "
                   f"data-series={quoteattr(s['name'])}/>")
        for (x, y), p in zip(coords, pts):
            band = f" (range {_fmt(p[2])}–{_fmt(p[3])})" if p[2] != p[3] else ""
            out.append(f"<circle cx='{x:.2f}' cy='{y:.2f}' r='4' fill='{color}' stroke='{SURFACE}' "
                       f"stroke-width='2'><title>{escape(s['name'])}, {p[0]:g} users: "
                       f"{_fmt(p[1])}{band}</title></circle>")
        # Direct label only where the line reaches the right edge: a label inside the plot would
        # sit on the other lines. A series that stops earlier is named by the legend.
        if coords and pts[-1][0] == x_max:
            ends.append([coords[-1][1], coords[-1][0], s["name"]])
    ends.sort()
    for k in range(1, len(ends)):  # keep end labels at least 14 px apart
        ends[k][0] = max(ends[k][0], ends[k - 1][0] + 14)
    for y, x, name in ends:
        out.append(f"<text x='{x + 10:.2f}' y='{y + 4:.2f}' font-size='12' fill='{INK}'>{escape(name)}</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build_charts(runs: list[dict[str, Any]], slo: Slo) -> dict[str, str]:
    setups = aggregate(runs)

    def series(get) -> list[dict[str, Any]]:
        return [{"name": s["label"],
                 "points": [p for lv in s["levels"] if (p := get(lv)) is not None]} for s in setups]

    def plain(key):
        def get(lv):
            st = lv[key]
            return None if st is None else (lv["concurrency"], st["median"], st["min"], st["max"])
        return get

    def decode(lv):
        st = lv["tpot_p50_ms"]
        if st is None or not st["min"]:
            return None
        return (lv["concurrency"], 1000 / st["median"], 1000 / st["max"], 1000 / st["min"])

    floor = 1000 / slo.tpot_p50_ms
    return {
        "decode_per_user.svg": line_chart(
            series(decode), title="Decode speed per user", y_label="tokens/s (1000 / TPOT p50)",
            slo=floor, slo_label=f"SLO: at least {floor:g} tokens/s"),
        "ttft_p95.svg": line_chart(
            series(plain("ttft_p95_ms")), title="Time to first token, p95", y_label="ms",
            slo=slo.ttft_p95_ms, slo_label=f"SLO: at most {slo.ttft_p95_ms:,.0f} ms"),
        "total_throughput.svg": line_chart(
            series(plain("output_tok_per_s")), title="Total output throughput",
            y_label="tokens/s, all users"),
    }
