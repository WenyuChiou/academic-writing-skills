"""Regression tests for v2.2.0 publication figure stylesheet, template, and lints."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "skills" / "academic-writing-skills" / "assets"
SCRIPTS_DIR = ROOT / "skills" / "academic-writing-skills" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_figure_style import lint_pdf_file, lint_png_file, lint_python_script  # noqa: E402


def test_publication_assets_exist_and_avoid_hash_comments_in_hex_values() -> None:
    mplstyle = ASSETS_DIR / "publication_clean.mplstyle"
    template = ASSETS_DIR / "publication_figure_template.py"
    assert mplstyle.is_file()
    assert template.is_file()
    text = mplstyle.read_text(encoding="utf-8")
    for required in (
        "axes.spines.top: False",
        "axes.spines.right: False",
        "axes.grid: False",
        "axes.unicode_minus: False",
        "legend.frameon: False",
        "pdf.fonttype: 42",
        "ps.fonttype: 42",
        "svg.fonttype: path",
    ):
        assert required in text
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert "#" not in stripped, f"unquoted '#' in mplstyle value gets truncated as comment: {raw_line!r}"
    assert lint_python_script(template) == []


def test_v230_pdf_and_mathtext_lints_without_matplotlib(tmp_path: Path) -> None:
    bad_pdf = tmp_path / "bad_type3.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Font /Subtype /Type3 >> endobj\n")
    assert [f["code"] for f in lint_pdf_file(bad_pdf)] == ["FIG010"]

    trunc_pdf = tmp_path / "truncated.pdf"
    trunc_pdf.write_bytes(b"%PDF-1.4\n")
    assert [f["code"] for f in lint_pdf_file(trunc_pdf)] == ["FIG010"]

    padded = "$-40" + (" " * 30) + "K"
    sci_math = tmp_path / "sci_math.py"
    sci_math.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.rcParams['axes.unicode_minus'] = False\n"
        "fig, ax = plt.subplots()\n"
        "ax.set_xlabel(r'$-1.5\\times 10^{-3}$')\n"
        "ax.set_ylabel(r'$-0.5 \\leq x$')\n"
        "bad = '$-40K'\n"
        f"padded = {padded!r}\n",
        encoding="utf-8",
    )
    hits = lint_python_script(sci_math)
    assert [(h["line"], h["code"]) for h in hits] == [(6, "FIG003"), (7, "FIG003")]


def test_v230_panel_defaults_with_matplotlib() -> None:
    pytest.importorskip("matplotlib")
    if str(ASSETS_DIR) not in sys.path:
        sys.path.insert(0, str(ASSETS_DIR))
    from publication_figure_template import axis_label_with_direction, format_panel_tag

    assert format_panel_tag("a") == "(a)"
    assert format_panel_tag(1) == "(b)"
    assert format_panel_tag("a", domain="nature") == "a"
    assert format_panel_tag("a", domain="science-cell") == "A"
    with pytest.raises(ValueError, match="nature"):
        format_panel_tag("a", domain="nature-science-cell")
    assert axis_label_with_direction("Latency", "ms", better="low") == "Latency (ms) \u2193"


def test_v230_pdf_fig008_small_text_and_superscripts(tmp_path: Path) -> None:
    matplotlib = pytest.importorskip("matplotlib")
    pytest.importorskip("pymupdf")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if str(ASSETS_DIR) not in sys.path:
        sys.path.insert(0, str(ASSETS_DIR))
    from publication_figure_template import (
        add_panel_label,
        apply_publication_style,
        export_publication_figure,
        style_open_axes,
    )

    apply_publication_style("en")
    fig, ax = plt.subplots(figsize=(5.0, 4.0))
    style_open_axes(ax)
    add_panel_label(ax, "a", "North District")
    ax.plot([0, 1], [0, 1])
    ax.set_xlabel(r"Discharge ($10^{-3}$ m$^3$/s)")
    ax.set_ylabel(r"Flux ($10^{-4}$ kg m$^{-2}$ s$^{-1}$)")
    ax.text(0.5, 0.5, r"Item$^{a}$", fontsize=13)
    clean_pdf = export_publication_figure(fig, tmp_path / "clean_fig.pdf")
    plt.close(fig)
    assert lint_pdf_file(clean_pdf) == []

    apply_publication_style("en")
    fig, ax = plt.subplots(figsize=(5.0, 4.0))
    style_open_axes(ax)
    ax.plot([0, 1], [0, 1])
    ax.text(0.2, 0.2, "6pt micro", fontsize=6)
    small_pdf = export_publication_figure(fig, tmp_path / "small_fig.pdf")
    plt.close(fig)
    assert [f["code"] for f in lint_pdf_file(small_pdf)] == ["FIG008"]


def test_fig008_and_fig009_ast_lint_and_escapes(tmp_path: Path) -> None:
    script = tmp_path / "sample_fig.py"
    script.write_text(
        "from assets.publication_figure_template import apply_publication_style\n"
        "import numpy as np\n"
        "import matplotlib.pyplot as plt\n"
        "apply_publication_style('en')\n"
        "vals = np.random.normal(0.0, 1.0, size=5)\n"
        "fig, ax = plt.subplots()\n"
        "ax.tick_params(size=4.5, labelsize=13)\n"
        "bars = ax.bar([0, 1], [0.5, 0.7])\n"
        "ax.bar_label(bars, fmt='%.2f', fontsize=9)\n"
        "ax.text(0.1, 0.2, 'hi', size=10)\n"
        "ax.set_xticklabels(['A', 'B'], size=9)\n"
        "ax.tick_params(labelsize='x-small')\n"
        "plt.rcParams['axes.labelsize'] = 10.5\n"
        "plt.rcParams.update({'legend.fontsize': 9.5})\n",
        encoding="utf-8",
    )
    findings = lint_python_script(script)
    codes = [f["code"] for f in findings]
    assert codes.count("FIG008") == 6
    assert codes.count("FIG009") == 1
    assert "FIG003" not in codes

    escaped = tmp_path / "escaped_fig.py"
    escaped.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.rcParams['axes.unicode_minus'] = False\n"
        "fig, ax = plt.subplots()\n"
        "bars = ax.bar([0, 1], [0.5, 0.7])\n"
        "ax.bar_label(bars, fontsize=9)  # intentional-bar-label # intentional-small-text\n"
        "ax.set_xlabel('X', fontsize=14)\n",
        encoding="utf-8",
    )
    assert lint_python_script(escaped) == []

    comment_only = tmp_path / "comment_only.py"
    comment_only.write_text(
        "# TODO: mirror publication_clean.mplstyle defaults later\n"
        "import matplotlib.pyplot as plt\n"
        "fig, ax = plt.subplots()\n",
        encoding="utf-8",
    )
    assert [f["code"] for f in lint_python_script(comment_only)] == ["FIG003"]

    style_use = tmp_path / "style_use.py"
    style_use.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.style.use('publication_clean.mplstyle')\n"
        "fig, ax = plt.subplots()\n",
        encoding="utf-8",
    )
    assert lint_python_script(style_use) == []


_LOCALE_TEXT = {
    "en": ("North District", "Current", r"RMSEA (threshold $\leq$ 0.08)"),
    "zh-tw": ("北區", "基準模型", r"RMSEA（門檻 $\leq$ 0.08）"),
    "zh-cn": ("北区", "基准模型", r"RMSEA（阈值 $\leq$ 0.08）"),
}


@pytest.mark.parametrize("locale", ["en", "zh-tw", "zh-cn"])
def test_publication_template_live_render(tmp_path: Path, locale: str) -> None:
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if str(ASSETS_DIR) not in sys.path:
        sys.path.insert(0, str(ASSETS_DIR))
    from publication_figure_template import (
        PALETTE,
        add_panel_label,
        apply_publication_style,
        export_publication_figure,
        plot_trajectory_with_band,
        style_open_axes,
    )

    facet_label, series_label, y_label = _LOCALE_TEXT[locale]
    out_path = tmp_path / f"render_{locale}.png"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        apply_publication_style(locale)
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        style_open_axes(ax)
        assert not ax.spines["top"].get_visible()
        assert not ax.spines["right"].get_visible()
        assert ax.spines["bottom"].get_visible()
        assert ax.spines["left"].get_visible()
        add_panel_label(ax, "A", facet_label)
        plot_trajectory_with_band(
            ax,
            [1, 2, 3],
            [0.2, 0.4, 0.6],
            ci_low=[0.15, 0.34, 0.52],
            ci_high=[0.25, 0.46, 0.68],
            color=PALETTE["blue"],
            label=series_label,
        )
        ax.set_ylabel(y_label)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.02), frameon=False)
        out = export_publication_figure(fig, out_path, dpi=220)
        plt.close(fig)
    glyph_warnings = [str(w.message) for w in caught if "missing from font" in str(w.message).lower()]
    assert not glyph_warnings, f"Missing glyphs for locale {locale}: {glyph_warnings}"
    assert out.is_file()
    assert lint_png_file(out, min_width=900) == []
