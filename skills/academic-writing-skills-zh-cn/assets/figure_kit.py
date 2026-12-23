#!/usr/bin/env python3
"""Field-adaptable figure and table templates, drawn at their printed size.

Edit a JSON file, not this script:

    python figure_kit.py figure_specs/general.json --out figures

Copy one file from figure_specs/ (general, cs, water), replace the labels and data,
and run it. Any list can come from a CSV column: {"csv": "runs.csv", "column": "loss"}.
Fonts are real printed points because the canvas is the printed width, so place the
figure without rescaling. Requires matplotlib; keep publication_figure_template.py beside it.

Kinds: diagram, lines, intervals, scatter, hydrograph, heatmap, and table (.tex and .md).
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
import sys
from typing import Any

import matplotlib
matplotlib.use("Agg")
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publication_figure_template import PALETTE, _LOCALE_FONTS  # noqa: E402

# Common printed widths in inches. Check the venue template; any number is accepted.
WIDTHS = {"single": 3.35, "text": 5.5, "double": 6.9}
INK = "#000000"
COLORS = [PALETTE["blue"], PALETTE["vermilion"], PALETTE["teal"], PALETTE["purple"], PALETTE["slate"]]
MARKERS = ["o", "s", "D", "^", "v"]
DASHES = ["-", (0, (5, 2)), (0, (1, 1.4)), (0, (5, 1.5, 1, 1.5)), "-"]
TINT = "#DCE9F3"

KEYS = {
    "diagram": ({"rows"}, {"label_width"}),
    "lines": ({"x", "series", "xlabel", "ylabel"}, {"ylim", "xlim", "reference", "xticks", "xticklabels", "yticks"}),
    "intervals": ({"categories", "series", "xlabel"}, {"xlim", "reference", "xticks"}),
    "scatter": ({"x", "y", "xlabel", "ylabel"}, {"one_to_one", "lim", "ticks"}),
    "hydrograph": ({"x", "observed", "simulated", "precipitation", "xlabel", "ylabel", "plabel"},
                   {"names", "xticks", "xticklabels", "ylim"}),
    "heatmap": ({"rows", "columns", "values", "clabel"}, {"center", "decimals", "xlabel", "ylabel"}),
}
PANEL_COMMON = {"kind", "title"}
FIGURE_KEYS = {"id", "width", "height", "caption", "panels", "ratios"} | PANEL_COMMON
TABLE_KEYS = {"id", "kind", "caption", "columns", "rows", "best", "note"}


class SpecError(ValueError):
    """The JSON file needs a correction; the message says where."""


def _resolve(value: Any, base: Path) -> Any:
    if isinstance(value, dict):
        if set(value) == {"csv", "column"}:
            path = base / value["csv"]
            if not path.is_file():
                raise SpecError(f"CSV file not found: {path}")
            with path.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            if not rows or value["column"] not in rows[0]:
                raise SpecError(f"{path.name} has no column named {value['column']!r}")
            raw = [row[value["column"]] for row in rows]
            try:
                return [float(cell) for cell in raw]
            except ValueError:
                if any(re.fullmatch(r"\s*[-+]?\d+(?:\.\d+)?\s*", cell) for cell in raw):
                    raise SpecError(f"{path.name}, column {value['column']!r}: some cells are not numbers") from None
                return raw
        return {key: _resolve(item, base) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve(item, base) for item in value]
    return value


def _same_length(where: str, **lists: Any) -> None:
    sizes = {name: len(items) for name, items in lists.items() if items is not None}
    if len(set(sizes.values())) > 1:
        raise SpecError(f"{where}: lists must have the same length, got {sizes}")


def _check_keys(where: str, given: set[str], required: set[str], allowed: set[str]) -> None:
    if required - given:
        raise SpecError(f"{where}: missing {sorted(required - given)}")
    if given - allowed:
        raise SpecError(f"{where}: unknown {sorted(given - allowed)}; allowed: {sorted(allowed)}")


def _interval(where: str, series: dict[str, Any], key: str) -> None:
    _check_keys(where, set(series), {"name", key}, {"name", key, "low", "high", "role"})
    if ("low" in series) != ("high" in series):
        raise SpecError(f"{where}: give both low and high, or neither")
    if "low" in series:
        _same_length(where, value=series[key], low=series["low"], high=series["high"])
        for k, (low, mid, high) in enumerate(zip(series["low"], series[key], series["high"])):
            if not low <= mid <= high:
                raise SpecError(f"{where}: item {k + 1} needs low <= value <= high, got {low}, {mid}, {high}")


def _inside(where: str, limits: Any, *lists: Any) -> None:
    """A point outside the axis would vanish without notice, so refuse to draw it."""
    low, high = min(limits), max(limits)
    lost = [v for items in lists for v in items if not low <= v <= high]
    if lost:
        raise SpecError(f"{where}: {len(lost)} value(s) lie outside the axis range {low} to {high}, e.g. {lost[0]}")


def _color(series: dict[str, Any], index: int) -> str:
    """Observations and references are black; compared items keep a fixed color order."""
    return INK if series.get("role") == "reference" else COLORS[index % len(COLORS)]


def _axes(ax: Any, grid: str | None = "y") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if grid:
        ax.grid(True, axis=grid, color="#D9DDE2", linewidth=0.5, linestyle=(0, (4, 3)))
        ax.set_axisbelow(True)


def _round_ticks(axis: Any, count: int = 5) -> None:
    axis.set_major_locator(MaxNLocator(nbins=count, steps=[1, 2, 2.5, 5, 10]))


def _legend(ax: Any, count: int, y: float = 1.02) -> None:
    if count > 1:
        ax.legend(loc="lower left", bbox_to_anchor=(0, y), ncol=min(count, 3), frameon=False,
                  borderaxespad=0, handlelength=1.8, columnspacing=1.2)


# ---- diagrams ----------------------------------------------------------------

def _wrap(ax: Any, text: str, width: float, size: float) -> str:
    """Wrap to a width in data units, using measured text. Chinese may break between characters."""
    fig = ax.figure
    renderer = fig.canvas.get_renderer()
    probe = ax.text(0, 0, "", fontsize=size)

    def measure(value: str) -> float:
        probe.set_text(value)
        box = probe.get_window_extent(renderer).transformed(ax.transData.inverted())
        return box.width

    lines = []
    for part in text.split("\n"):
        current = ""
        for token in re.findall(r"[\u3400-\u9fff\uff00-\uffef]|[^\s\u3400-\u9fff\uff00-\uffef]+\s*", part):
            if current and measure((current + token).rstrip()) > width:
                lines.append(current.rstrip())
                current = token
            else:
                current += token
        lines.append(current.rstrip())
        for line in lines:
            if measure(line) > width:
                probe.remove()
                raise SpecError(f"diagram: {line!r} is wider than its box; shorten it, use fewer steps, or widen the figure")
    probe.remove()
    return "\n".join(lines)


def _diagram(ax: Any, spec: dict[str, Any], size: float) -> None:
    """One or more left-to-right rows. Mark the step that is new with "new": true."""
    rows = spec["rows"]
    width, height = ax.get_window_extent().width / ax.figure.dpi, ax.get_window_extent().height / ax.figure.dpi
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")
    ax.figure.canvas.draw()
    names = [ax.text(0, 0, row["name"], fontsize=size) for row in rows if row.get("name")]
    renderer = ax.figure.canvas.get_renderer()
    widest = max((n.get_window_extent(renderer).width / ax.figure.dpi for n in names), default=0)
    for n in names:
        n.remove()
    named = bool(names)
    left = float(spec.get("label_width", min(widest + 0.15, 1.2))) if named else 0.0
    band = height / len(rows)
    longest = max(len(row["steps"]) for row in rows)
    gap = 0.24
    box_w = (width - left - 0.04 - gap * (longest - 1)) / longest
    if box_w < 0.55:
        raise SpecError(f"diagram: {longest} steps do not fit in {width:.1f} in; split the row or widen the figure")
    line = size * 1.28 / 72
    for r, row in enumerate(rows):
        _check_keys(f"diagram row {r + 1}", set(row), {"steps"}, {"name", "steps", "feedback"})
        steps = [{"text": s} if isinstance(s, str) else s for s in row["steps"]]
        for s in steps:
            _check_keys(f"diagram row {r + 1} step", set(s), {"text"}, {"text", "detail", "new", "arrow"})
        feedback = row.get("feedback")
        wrapped = [(_wrap(ax, s["text"], box_w - 0.12, size),
                    _wrap(ax, s["detail"], box_w + gap * 0.7, size - 1) if s.get("detail") else "") for s in steps]
        box_h = max(t.count("\n") + 1 for t, _ in wrapped) * line + 0.16
        detail_h = max((d.count("\n") + 1 for _, d in wrapped if d), default=0) * line + (0.04 if any(d for _, d in wrapped) else 0)
        back_h = line + 0.16 if feedback else 0
        used = box_h + detail_h + back_h
        if used > band - 0.04:
            raise SpecError(f"diagram: row {r + 1} needs {used + 0.04:.2f} in of height but has {band:.2f}; increase height")
        top = r * band + (band - used) / 2 + back_h
        middle = top + box_h / 2
        if row.get("name"):
            ax.text(0, middle, _wrap(ax, row["name"], left - 0.08, size), ha="left", va="center_baseline", fontsize=size)
        lefts = [left + 0.02 + k * (box_w + gap) for k in range(len(steps))]
        for k, (step, (label, detail)) in enumerate(zip(steps, wrapped)):
            new = step.get("new", False)
            ax.add_patch(Rectangle((lefts[k], top), box_w, box_h, facecolor=PALETTE["blue"] if new else TINT if not named else "#FFFFFF",
                                   edgecolor=INK, linewidth=0.7))
            ax.text(lefts[k] + box_w / 2, middle, label, ha="center", va="center_baseline" if "\n" not in label else "center", fontsize=size,
                    color="#FFFFFF" if new else INK, linespacing=1.15)
            if detail:
                single = "\n" not in detail
                ax.text(lefts[k] + box_w / 2, top + box_h + 0.05 + (0.8 * (size - 1) / 72 if single else 0), detail, ha="center",
                        va="baseline" if single else "top", fontsize=size - 1, linespacing=1.15)
            if k:
                ax.add_patch(FancyArrowPatch((lefts[k - 1] + box_w, middle), (lefts[k], middle), arrowstyle="-|>",
                                             mutation_scale=6, linewidth=0.8, color=INK, shrinkA=1.5, shrinkB=1))
        if feedback:
            _check_keys(f"diagram row {r + 1} feedback", set(feedback), {"from", "to", "text"}, {"from", "to", "text"})
            start, end = feedback["from"] - 1, feedback["to"] - 1
            if not (0 <= end < start < len(steps)):
                raise SpecError("diagram feedback: 'from' must be a later step than 'to' (steps count from 1)")
            x1, x0, y = lefts[start] + box_w / 2, lefts[end] + box_w / 2, top - 0.13
            ax.plot([x1, x1, x0], [top, y, y], color=INK, linewidth=0.8, solid_joinstyle="miter")
            ax.add_patch(FancyArrowPatch((x0, y), (x0, top), arrowstyle="-|>", mutation_scale=6, linewidth=0.8,
                                         color=INK, shrinkA=0, shrinkB=1))
            ax.text((x0 + x1) / 2, y - 0.03, feedback["text"], ha="center", va="bottom", fontsize=size - 1)


# ---- plots -------------------------------------------------------------------

def _lines(ax: Any, spec: dict[str, Any], size: float) -> None:
    n = 0
    for k, series in enumerate(spec["series"]):
        _interval(f"lines series {k + 1}", series, "y")
        _same_length(f"lines series {k + 1}", x=spec["x"], y=series["y"])
        color = _color(series, n)
        if "low" in series:
            ax.fill_between(spec["x"], series["low"], series["high"], color=color, alpha=0.16, linewidth=0)
        ax.plot(spec["x"], series["y"], label=series["name"], color=color, linestyle=DASHES[k % 5],
                marker=MARKERS[k % 5] if len(spec["x"]) <= 12 else None, markersize=3.4, linewidth=1.3,
                markeredgecolor="#FFFFFF", markeredgewidth=0.5)
        n += series.get("role") != "reference"
    if "reference" in spec:
        ax.axhline(spec["reference"], color=INK, linewidth=0.8, linestyle=(0, (4, 2)))
    _axes(ax)
    _legend(ax, len(spec["series"]))


def _intervals(ax: Any, spec: dict[str, Any], size: float) -> None:
    """Estimates with intervals. Prefer this to bars when zero is not a natural baseline."""
    names, groups = spec["categories"], spec["series"]
    step = min(0.22, 0.7 / len(groups))
    n = 0
    for k, series in enumerate(groups):
        _interval(f"intervals series {k + 1}", series, "value")
        _same_length(f"intervals series {k + 1}", categories=names, value=series["value"])
        color = _color(series, n)
        n += series.get("role") != "reference"
        y = [i + (k - (len(groups) - 1) / 2) * step for i in range(len(names))]
        if "low" in series:
            ax.hlines(y, series["low"], series["high"], color=color, linewidth=1.2)
        ax.plot(series["value"], y, linestyle="none", marker=MARKERS[k % 5], markersize=4.2, color=color,
                markeredgecolor="#FFFFFF", markeredgewidth=0.4, label=series["name"])
    if "reference" in spec:
        ax.axvline(spec["reference"], color=INK, linewidth=0.8, linestyle=(0, (4, 2)))
    ax.set_yticks(range(len(names)), names)
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.tick_params(axis="y", length=0)
    _axes(ax, "x")
    _legend(ax, len(groups))


def _scatter(ax: Any, spec: dict[str, Any], size: float) -> None:
    _same_length("scatter", x=spec["x"], y=spec["y"])
    ax.scatter(spec["x"], spec["y"], s=11, color=COLORS[0], alpha=0.65, linewidths=0)
    if spec.get("lim"):
        _inside("scatter, lim", spec["lim"], spec["x"], spec["y"])
        ax.set_xlim(*spec["lim"])
        ax.set_ylim(*spec["lim"])
    if spec.get("one_to_one"):
        low, high = spec.get("lim") or (min(spec["x"] + spec["y"]), max(spec["x"] + spec["y"]))
        ax.plot([low, high], [low, high], color=INK, linewidth=0.8, linestyle=(0, (4, 2)))
        ax.annotate("1:1", (high, high), xytext=(2, 0), textcoords="offset points", ha="left", va="center", fontsize=size - 1)
        ax.set_xlim(low, high)
        ax.set_ylim(low, high)
        ax.set_aspect("equal")
    if "ticks" in spec:
        ax.set_xticks(spec["ticks"])
        ax.set_yticks(spec["ticks"])
    _axes(ax, None)


def _hydrograph(ax: Any, spec: dict[str, Any], size: float) -> None:
    """Precipitation has its own panel above discharge, so the two scales never overlap."""
    x = spec["x"]
    _same_length("hydrograph", x=x, observed=spec["observed"], simulated=spec["simulated"], precipitation=spec["precipitation"])
    names = spec.get("names", ["Observed", "Simulated"])
    top = ax.inset_axes([0, 0.74, 1, 0.26])
    rain_top = max(spec["precipitation"]) * 1.1 or 1
    top.bar(x, spec["precipitation"], width=(x[1] - x[0]) * 0.8, color=PALETTE["slate"], linewidth=0)
    top.set_ylim(rain_top, 0)
    top.set_xlim(x[0] - 0.5, x[-1] + 0.5)
    top.xaxis.set_visible(False)
    top.set_ylabel(spec["plabel"])
    top.yaxis.set_major_locator(MaxNLocator(nbins=2, steps=[1, 2, 5, 10]))
    for side in ("bottom", "right"):
        top.spines[side].set_visible(False)
    main = ax.inset_axes([0, 0, 1, 0.68])
    main.plot(x, spec["observed"], color=INK, linewidth=1.2, label=names[0])
    main.plot(x, spec["simulated"], color=COLORS[1], linewidth=1.2, linestyle=(0, (5, 2)), label=names[1])
    main.set_xlim(x[0] - 0.5, x[-1] + 0.5)
    if "ylim" in spec:
        _inside("hydrograph", spec["ylim"], spec["observed"], spec["simulated"])
    main.set_ylim(*(spec.get("ylim") or (0, None)))
    main.set_xlabel(spec["xlabel"])
    main.set_ylabel(spec["ylabel"])
    _round_ticks(main.yaxis, 4)
    if "xticks" in spec:
        main.set_xticks(spec["xticks"], spec.get("xticklabels"))
    _axes(main)
    handles, labels = main.get_legend_handles_labels()
    top.legend(handles, labels, loc="lower left", bbox_to_anchor=(0, 1.06), ncol=2, frameon=False, borderaxespad=0, handlelength=1.8)
    ax.axis("off")
    ax.figure.align_ylabels([top, main])


def _heatmap(ax: Any, spec: dict[str, Any], size: float) -> None:
    values = spec["values"]
    if len(values) != len(spec["rows"]) or any(len(row) != len(spec["columns"]) for row in values):
        raise SpecError("heatmap: values must have one list per row and one number per column")
    flat = [v for row in values for v in row]
    if "center" in spec:
        reach = max(abs(v - spec["center"]) for v in flat) or 1
        low, high = spec["center"] - reach, spec["center"] + reach
        cmap = LinearSegmentedColormap.from_list("div", [PALETTE["blue"], "#F7F7F7", PALETTE["vermilion"]])
    else:
        low, high = min(flat), max(flat)
        cmap = LinearSegmentedColormap.from_list("seq", ["#F3F8FC", PALETTE["blue"]])
    image = ax.imshow(values, cmap=cmap, vmin=low, vmax=high, aspect="auto")
    decimals = spec.get("decimals", 2)
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            r, g, b, _ = image.cmap(image.norm(value))
            ax.text(j, i, f"{value:.{decimals}f}", ha="center", va="center", fontsize=size - 1,
                    color=INK if 0.299 * r + 0.587 * g + 0.114 * b > 0.5 else "#FFFFFF")
    ax.set_xticks(range(len(spec["columns"])), spec["columns"])
    ax.set_yticks(range(len(spec["rows"])), spec["rows"])
    ax.tick_params(length=0)
    ax.set_xticks([k - 0.5 for k in range(1, len(spec["columns"]))], minor=True)
    ax.set_yticks([k - 0.5 for k in range(1, len(spec["rows"]))], minor=True)
    ax.grid(which="minor", color="#FFFFFF", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = ax.figure.colorbar(image, ax=ax, fraction=0.05, pad=0.03)
    bar.set_label(spec["clabel"])
    bar.outline.set_visible(False)
    _round_ticks(bar.ax.yaxis, 4)


DRAW = {"diagram": _diagram, "lines": _lines, "intervals": _intervals, "scatter": _scatter,
        "hydrograph": _hydrograph, "heatmap": _heatmap}


def draw_figure(spec: dict[str, Any], style: dict[str, Any], out: Path) -> list[Path]:
    where = spec["id"]
    panels = spec.get("panels") or [{k: v for k, v in spec.items() if k not in FIGURE_KEYS or k in PANEL_COMMON}]
    if "panels" in spec:
        _check_keys(where, set(spec), {"panels"}, FIGURE_KEYS)
    size = float(style.get("font_size", 8))
    width = spec.get("width", "single")
    if not isinstance(width, (int, float)) and width not in WIDTHS:
        raise SpecError(f"{where}: width must be a number of inches or one of {sorted(WIDTHS)}")
    width = WIDTHS.get(width, width)
    height = float(spec.get("height", 2.3))
    fonts = _LOCALE_FONTS.get(str(style.get("locale", "en")).lower())
    if fonts is None:
        raise SpecError(f"style.locale must be one of {sorted(_LOCALE_FONTS)}")
    if fonts is _LOCALE_FONTS["en"]:
        fonts = ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"]
    settings = {
        "font.family": "sans-serif", "font.sans-serif": style.get("fonts", fonts), "font.size": size,
        "axes.labelsize": size, "axes.titlesize": size, "xtick.labelsize": size, "ytick.labelsize": size,
        "legend.fontsize": size, "axes.linewidth": 0.7, "xtick.major.width": 0.7, "ytick.major.width": 0.7,
        "xtick.major.size": 2.5, "ytick.major.size": 2.5, "axes.labelpad": 3, "axes.unicode_minus": False,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": INK,
        "pdf.fonttype": 42, "ps.fonttype": 42, "figure.dpi": 100, "savefig.facecolor": "#FFFFFF",
        "savefig.bbox": None,  # an active style may crop, which changes the printed width
    }
    with plt.rc_context(settings):
        diagrams = all(p.get("kind") == "diagram" for p in panels)
        fig, axes = plt.subplots(1, len(panels), figsize=(width, height), squeeze=False,
                                 layout=None if diagrams else "constrained", width_ratios=spec.get("ratios"))
        if diagrams:
            tag_room = size * 2 / 72 / height if len(panels) > 1 else 0
            fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.99 - tag_room)
        try:
            legends = any(len(p.get("series", [])) > 1 for p in panels)
            raised = 1.02 + (size * 1.8 / 72 / (height * 0.68) if legends else 0)
            for k, (ax, panel) in enumerate(zip(axes[0], panels)):
                kind = panel.get("kind")
                if kind not in DRAW:
                    raise SpecError(f"{where}: kind must be one of {sorted([*DRAW, 'table'])}, got {kind!r}")
                required, optional = KEYS[kind]
                _check_keys(f"{where} ({kind})", set(panel), required | {"kind"}, required | optional | PANEL_COMMON)
                DRAW[kind](ax, panel, size)
                if kind not in ("diagram", "hydrograph"):
                    if "xlabel" in panel:
                        ax.set_xlabel(panel["xlabel"])
                    if "ylabel" in panel:
                        ax.set_ylabel(panel["ylabel"])
                    if kind == "lines":
                        _round_ticks(ax.yaxis)
                    if kind == "intervals":
                        _round_ticks(ax.xaxis)
                    if kind == "lines" and "xlim" in panel:
                        _inside(f"{where}, xlim", panel["xlim"], panel["x"])
                    for name, key in (("ylim", "y"), ("xlim", "value")):
                        if name in panel and kind in ("lines", "intervals") and (kind == "lines") == (name == "ylim"):
                            _inside(f"{where}, {name}", panel[name], *(item[field] for item in panel["series"]
                                                                      for field in (key, "low", "high") if field in item))
                    for name, setter in (("ylim", ax.set_ylim), ("xlim", ax.set_xlim), ("yticks", ax.set_yticks)):
                        if name in panel:
                            setter(panel[name])
                    if "xticks" in panel:
                        ax.set_xticks(panel["xticks"], panel.get("xticklabels"))
                if len(panels) > 1:
                    # Tag above any legend so that both stay outside the data area.
                    ax.text(0, raised, f"({chr(97 + k)}) {panel.get('title', '')}".rstrip(),
                            transform=ax.transAxes, ha="left", va="bottom", fontsize=size)
            paths = [out / f"{where}.pdf", out / f"{where}.png"]
            # No tight cropping: it would change the printed width and therefore the font size.
            fig.savefig(paths[0])
            fig.savefig(paths[1], dpi=300)
        finally:
            plt.close(fig)
    return paths


# ---- tables ------------------------------------------------------------------

def _tex(text: str) -> str:
    out = re.sub(r"([&%#_$])", r"\\\1", str(text)).replace("±", r"$\pm$").replace("≤", r"$\leq$").replace("≥", r"$\geq$")
    out = out.replace("↑", r"$\uparrow$").replace("↓", r"$\downarrow$")
    return re.sub(r"(?<![\w.])-(?=\d)", r"$-$", out)


def _number(cell: Any) -> float | None:
    """Leading number of a cell. A superscript counts only as a power of ten, not as a footnote mark."""
    match = re.match(r"\s*([-+−]?(?:(?:\d+(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+))"
                     r"(?:[eE]([-+−]?\d+)|\s*[×x]\s*10(?:\^\{?([-+−]?\d+)\}?|([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)))?", str(cell))
    if not match:
        return None
    plain = str.maketrans("−⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹", "--+0123456789")
    power = match[2] or match[3] or match[4] or "0"
    return float(f"{match[1].replace(',', '')}e{power}".translate(plain))


def draw_table(spec: dict[str, Any], out: Path) -> list[Path]:
    """Three-rule table. "best" maps a column name to "high" or "low" and bolds ties too."""
    where, columns, rows = spec["id"], spec["columns"], spec["rows"]
    if any(len(row) != len(columns) for row in rows):
        raise SpecError(f"{where}: every row needs {len(columns)} cells")
    bold: set[tuple[int, int]] = set()
    for name, better in spec.get("best", {}).items():
        if name not in columns or better not in ("high", "low"):
            raise SpecError(f"{where}: best must map a column name to 'high' or 'low'")
        c = columns.index(name)
        numbers = [_number(row[c]) for row in rows]
        usable = [v for v in numbers if v is not None]
        target = (max if better == "high" else min)(usable) if usable else None
        bold |= {(r, c) for r, v in enumerate(numbers) if v is not None and v == target}
    align = ["l" if c == 0 or not all(_number(row[c]) is not None or str(row[c]).strip() in ("", "–", "NA") for row in rows)
             else "c" for c in range(len(columns))]
    tex = ["% \\usepackage{booktabs}", "\\begin{table}[t]", "  \\centering", f"  \\caption{{{_tex(spec.get('caption', ''))}}}",
           f"  \\label{{tab:{where}}}", f"  \\begin{{tabular}}{{{''.join(align)}}}", "    \\toprule",
           "    " + " & ".join(map(_tex, columns)) + r" \\", "    \\midrule"]
    markdown = ["| " + " | ".join(columns) + " |", "|" + "|".join(":--" if a == "l" else ":-:" for a in align) + "|"]
    for r, row in enumerate(rows):
        tex.append("    " + " & ".join(f"\\textbf{{{_tex(v)}}}" if (r, c) in bold else _tex(v) for c, v in enumerate(row)) + r" \\")
        markdown.append("| " + " | ".join(f"**{v}**" if (r, c) in bold else str(v) for c, v in enumerate(row)) + " |")
    tex += ["    \\bottomrule", "  \\end{tabular}"]
    if spec.get("note"):
        tex.append(f"  \\par\\smallskip{{\\footnotesize {_tex(spec['note'])}}}")
        markdown += ["", spec["note"]]
    tex.append("\\end{table}")
    paths = [out / f"{where}.tex", out / f"{where}.md"]
    paths[0].write_text("\n".join(tex) + "\n", encoding="utf-8")
    paths[1].write_text("\n".join(markdown) + "\n", encoding="utf-8")
    return paths


def run(spec_path: Path, out: Path, only: set[str] | None = None) -> list[Path]:
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SpecError(f"{spec_path.name}: line {exc.lineno}: {exc.msg}") from None
    _check_keys(spec_path.name, set(spec), {"figures", "data_status"}, {"figures", "data_status", "style", "about"})
    if spec["data_status"] not in ("illustrative", "real"):
        raise SpecError("data_status must be 'illustrative' or 'real'")
    style = spec.get("style", {})
    _check_keys("style", set(style), set(), {"font_size", "locale", "fonts"})
    ids = [f.get("id", "") for f in spec["figures"]]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"[A-Za-z0-9_-]+", i) for i in ids):
        raise SpecError("every figure needs a unique id made of letters, digits, - or _")
    if only and only - set(ids):
        raise SpecError(f"no figure named {sorted(only - set(ids))}; available: {ids}")
    out.mkdir(parents=True, exist_ok=True)
    paths, captions = [], []
    illustrative = spec["data_status"] == "illustrative"
    for figure in spec["figures"]:
        if only and figure["id"] not in only:
            continue
        figure = _resolve(figure, spec_path.resolve().parent)
        if figure.get("kind") == "table":
            _check_keys(figure["id"], set(figure), {"id", "kind", "columns", "rows"}, TABLE_KEYS)
            paths += draw_table(figure, out)
        else:
            paths += draw_figure(figure, style, out)
        captions.append(f"## {figure['id']}\n\n" + ("[EXAMPLE DATA, REPLACE BEFORE USE] " if illustrative else "")
                        + figure.get("caption", "[Write a caption that can be read without the main text.]"))
    note = out / "captions.md"
    if only and note.is_file():   # keep the captions of figures that were not redrawn
        kept = {m[1]: m[0].strip() for m in re.finditer(r"^## (\S+)\n.*?(?=^## |\Z)", note.read_text(encoding="utf-8"), re.M | re.S)}
        kept.update({c.split("\n", 1)[0][3:]: c for c in captions})
        captions = [kept[i] for i in ids if i in kept]
    note.write_text("\n\n".join(captions) + "\n", encoding="utf-8")
    return [*paths, note]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--out", type=Path, default=Path("figures"))
    parser.add_argument("--only", nargs="+", metavar="ID", help="draw only these figure ids")
    args = parser.parse_args(argv)
    try:
        paths = run(args.spec, args.out, set(args.only) if args.only else None)
    except (SpecError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for path in paths:
        print(path)
    if json.loads(args.spec.read_text(encoding="utf-8-sig"))["data_status"] == "illustrative":
        print("EXAMPLE DATA: these numbers are invented. Replace them, then set data_status to \"real\".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
