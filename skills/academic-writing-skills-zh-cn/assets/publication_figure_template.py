"""Clean-room MIT publication plotting helpers for academic-writing-skills.

Provides minimalist Open L-axes styling, colorblind-safe palette defaults,
trilingual font stack configuration, default ``(a)`` / ``(b)`` panel tags with
domain overrides (``nature`` -> ``a``, ``science-cell`` -> ``A``), translucent
uncertainty bands with white-haloed markers, and tight Type-42 vector export.

Methodological inspirations: garrettj403/SciencePlots (MIT), ChenLiu-1996/figures4papers
(CC BY-NC 4.0), and xzx34/PaperDraw (Apache-2.0). For complex multi-domain plots,
tables, and 4-step hybrid concept/architecture diagrams, pair with
WenyuChiou/technical-visual-explainer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import matplotlib.pyplot as plt

STYLE_PATH = Path(__file__).with_name("publication_clean.mplstyle")

PALETTE: dict[str, str] = {
    "charcoal": "#2D3136",
    "ink": "#1A1D21",
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "teal": "#009E73",
    "purple": "#7A5195",
    "slate": "#6C757D",
    "muted": "#9AA3AD",
    "light_grid": "#E6E9ED",
}

DOMAIN_PANEL_STYLES: dict[str, str] = {
    "earth-hydro-engineering": "paren_lower",
    "cs-ai-ml": "paren_lower",
    "social-psychometrics-apa": "paren_lower",
    "nature": "bold_lower",
    "nature-mi": "bold_lower",
    "science": "bold_upper",
    "cell": "bold_upper",
    "pnas": "bold_upper",
    "science-cell": "bold_upper",
}

_LOCALE_FONTS: dict[str, list[str]] = {
    "en": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "zh-tw": ["Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "PingFang TC", "DejaVu Sans"],
    "zh-cn": ["Microsoft YaHei", "SimHei", "Noto Sans SC", "Noto Sans CJK SC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "DejaVu Sans"],
}


def apply_publication_style(locale: str = "en") -> None:
    """Apply ``publication_clean.mplstyle`` plus safe font stack for *locale*."""
    plt.style.use(str(STYLE_PATH))
    key = locale.strip().lower().replace("_", "-")
    fonts = _LOCALE_FONTS.get(key, _LOCALE_FONTS["en"])
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = fonts
    plt.rcParams["axes.unicode_minus"] = False


def style_open_axes(ax: Any, *, spine_color: str = PALETTE["charcoal"], tick_labelsize: float = 13.0) -> Any:
    """Enforce Open L-axes (no top/right spines, outward ticks, no background grid)."""
    ax.grid(False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("bottom", "left"):
        ax.spines[side].set_visible(True)
        ax.spines[side].set_linewidth(1.2)
        ax.spines[side].set_color(spine_color)
    ax.tick_params(
        axis="both",
        which="major",
        direction="out",
        top=False,
        right=False,
        length=4.5,
        width=1.2,
        colors=spine_color,
        labelsize=tick_labelsize,
    )
    ax.xaxis.label.set_color(PALETTE["ink"])
    ax.yaxis.label.set_color(PALETTE["ink"])
    return ax


def format_panel_tag(tag: str | int, *, style: str = "paren_lower", domain: str | None = None) -> str:
    """Format a panel identifier cleanly; defaults to ``(a)``, ``(b)``, ``(c)``."""
    if domain is not None:
        if domain == "nature-science-cell":
            raise ValueError(
                "Ambiguous domain 'nature-science-cell': pass 'nature' for lowercase a/b or 'science-cell' for uppercase A/B"
            )
        if domain not in DOMAIN_PANEL_STYLES:
            raise ValueError(f"Unsupported domain {domain!r}; expected one of {sorted(DOMAIN_PANEL_STYLES)}")
        style = DOMAIN_PANEL_STYLES[domain]
    if isinstance(tag, int):
        if tag < 0 or tag > 25:
            raise ValueError(f"Panel index out of range: {tag}")
        letter = chr(ord("a") + tag)
    else:
        cleaned = tag.strip().strip("()")
        if len(cleaned) != 1 or not cleaned.isalpha():
            return tag.strip()
        letter = cleaned
    if style == "paren_lower":
        return f"({letter.lower()})"
    if style == "bold_lower":
        return letter.lower()
    if style == "bold_upper":
        return letter.upper()
    raise ValueError(f"Unsupported panel style {style!r}")


def axis_label_with_direction(name: str, unit: str | None = None, better: str | None = None) -> str:
    """Build clean axis labels like ``Discharge (m^3/s)`` or ``Latency (ms) ↓``."""
    base = f"{name} ({unit})" if unit else name
    if better == "high":
        return f"{base} \u2191"
    if better == "low":
        return f"{base} \u2193"
    if better is not None:
        raise ValueError(f"Unsupported better direction {better!r}; expected 'high', 'low', or None")
    return base


def add_panel_label(
    ax: Any,
    tag: str | int,
    label: str | None = None,
    *,
    style: str | None = None,
    domain: str | None = None,
    x: float = -0.11,
    y: float = 1.07,
    fontsize: float = 15.0,
) -> Any:
    """Place a formatted panel tag (default ``(a)``, ``(b)``) with optional group/facet label above-left."""
    if style is not None:
        eff_style = style
    elif domain is not None:
        if domain not in DOMAIN_PANEL_STYLES:
            raise ValueError(f"Unsupported domain {domain!r}; expected one of {sorted(DOMAIN_PANEL_STYLES)}")
        eff_style = DOMAIN_PANEL_STYLES[domain]
    else:
        eff_style = "paren_lower"
    formatted = format_panel_tag(tag, style=eff_style)
    text = f"{formatted} {label}" if label else formatted
    return ax.text(
        x,
        y,
        text,
        transform=ax.transAxes,
        fontsize=fontsize,
        fontweight="bold",
        color=PALETTE["ink"],
        va="bottom",
        ha="left",
    )


def plot_trajectory_with_band(
    ax: Any,
    x: Sequence[float],
    y: Sequence[float],
    *,
    ci_low: Sequence[float] | None = None,
    ci_high: Sequence[float] | None = None,
    label: str | None = None,
    color: str = PALETTE["blue"],
    marker: str = "o",
    linestyle: str = "-",
    linewidth: float = 2.4,
    markersize: float = 7.5,
    band_alpha: float = 0.16,
    zorder: int = 3,
) -> Any:
    """Plot a trajectory line with crisp white-haloed markers and optional CI band."""
    if ci_low is not None and ci_high is not None:
        ax.fill_between(
            x,
            ci_low,
            ci_high,
            color=color,
            alpha=band_alpha,
            linewidth=0,
            zorder=max(zorder - 1, 1),
        )
    (line,) = ax.plot(
        x,
        y,
        label=label,
        color=color,
        marker=marker,
        linestyle=linestyle,
        linewidth=linewidth,
        markersize=markersize,
        markerfacecolor=color,
        markeredgecolor="#FFFFFF",
        markeredgewidth=1.4,
        zorder=zorder,
    )
    return line


def export_publication_figure(
    fig: Any,
    path: str | Path,
    *,
    dpi: int = 300,
    pad_inches: float = 0.14,
) -> Path:
    """Save figure to *path* with clean tight margins and pure white canvas."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        out,
        dpi=dpi,
        bbox_inches="tight",
        pad_inches=pad_inches,
        facecolor="#FFFFFF",
    )
    return out
