#!/usr/bin/env python3
"""Deterministic clean-room MIT generator for README Before/After example figures (ex1-ex6)."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = REPO_ROOT / "skills" / "academic-writing-skills" / "assets"
OUT_DIR = REPO_ROOT / "docs" / "images" / "examples"

sys.path.insert(0, str(ASSETS_DIR))
from publication_figure_template import (  # noqa: E402
    PALETTE,
    add_panel_label,
    apply_publication_style,
    export_publication_figure,
    plot_trajectory_with_band,
    style_open_axes,
)

import figure_kit  # noqa: E402


LABELS = {
    "en": {
        "waves": ["W1", "W2", "W3", "W4", "W5", "W6"],
        "observed": "Observed",
        "current": "Current",
        "history": "History",
        "panel_a": "Adoption Trajectory",
        "panel_b": "Wave 6 Outcome",
        "ex4_table_num": "Table 1.",
        "ex4_table_title": "Error & Fit Summary Across Synthetic Runs",
        "ex4_spanner": "Out-of-Sample Fit",
        "ex4_headers": ["Model", "Condition", "Net Bias ($K)", "RMSEA [95% CI]", "Scale Scope"],
        "ex4_rows": [
            ["Model A", "Current", "-40", "0.068 [0.061, 0.075]", "4-item primary"],
            ["Model A", "History", "-24", "0.064 [0.057, 0.071]", "4-item primary"],
            ["Model B", "Current", "+18", "0.094 [0.086, 0.102]", "4-item primary"],
            ["Model B", r"Legacy$^{a}$", "+22", "0.106 [0.097, 0.115]", "3-item subset"],
        ],
        "ex4_note": r"Note. N = 1,200 across 5 seeds; brackets report 95% CI. $^{a}$Excludes 1 auxiliary indicator.",
        "rate": "Adoption Rate",
        "wave": "Survey Wave",
        "districts": ["North District", "South District"],
        "before_ex1_title": "Model Comparison & Wave Trends",
        "before_ex1_note": "Note: Model A adds history memory; bars show final wave mean.",
        "before_ex2_title": "RMSEA Fit Error (Cutoff <= 0.08)",
        "ex2_ylabel": r"RMSEA (threshold $\leq$ 0.08)",
        "ex2_models": ["Model A", "Model B"],
        "ex2_conds": ["Current", "History"],
        "before_ex3_title": "Net Annual Impact Across 15 Tiered Scenarios ($K)",
        "ex3_xlabel": "Net Annual Impact ($K)",
        "ex3_tiers": ["Low Risk", "Moderate Risk", "High Risk"],
    },
    "zh-TW": {
        "waves": ["W1", "W2", "W3", "W4", "W5", "W6"],
        "observed": "實測值",
        "current": "基準模型",
        "history": "歷史記憶模型",
        "panel_a": "採納軌跡",
        "panel_b": "第六波結果",
        "ex4_table_num": "表 1.",
        "ex4_table_title": "合成流域試驗之誤差與擬合指標彙整",
        "ex4_spanner": "樣本外擬合評估",
        "ex4_headers": ["模型", "條件", "淨偏差 ($K)", "RMSEA [95% CI]", "量表範圍"],
        "ex4_rows": [
            ["模型 A", "基準條件", "-40", "0.068 [0.061, 0.075]", "4 題完整版"],
            ["模型 A", "歷史記憶", "-24", "0.064 [0.057, 0.071]", "4 題完整版"],
            ["模型 B", "基準條件", "+18", "0.094 [0.086, 0.102]", "4 題完整版"],
            ["模型 B", r"舊版條件$^{a}$", "+22", "0.106 [0.097, 0.115]", "3 題子集"],
        ],
        "ex4_note": r"註：N = 1,200（5 組隨機種子）；方括號為 95% 信賴區間。$^{a}$不含 1 項輔助指標。",
        "rate": "採納率",
        "wave": "調查波次",
        "districts": ["北區", "南區"],
        "before_ex1_title": "模型比較與波次趨勢",
        "before_ex1_note": "註：歷史記憶模型納入前期經驗；長條為第六波平均值。",
        "before_ex2_title": "RMSEA 擬合誤差（門檻 <= 0.08）",
        "ex2_ylabel": r"RMSEA（門檻 $\leq$ 0.08）",
        "ex2_models": ["模型 A", "模型 B"],
        "ex2_conds": ["基準組", "歷史組"],
        "before_ex3_title": "15 項分級情境之年度淨影響（千元）",
        "ex3_xlabel": "年度淨影響（$K）",
        "ex3_tiers": ["低風險", "中風險", "高風險"],
    },
    "zh-CN": {
        "waves": ["W1", "W2", "W3", "W4", "W5", "W6"],
        "observed": "实测值",
        "current": "基准模型",
        "history": "历史记忆模型",
        "panel_a": "采纳轨迹",
        "panel_b": "第六波结果",
        "ex4_table_num": "表 1.",
        "ex4_table_title": "合成流域试验之误差与拟合指标汇总",
        "ex4_spanner": "样本外拟合评估",
        "ex4_headers": ["模型", "条件", "净偏差 ($K)", "RMSEA [95% CI]", "量表范围"],
        "ex4_rows": [
            ["模型 A", "基准条件", "-40", "0.068 [0.061, 0.075]", "4 题完整版"],
            ["模型 A", "历史记忆", "-24", "0.064 [0.057, 0.071]", "4 题完整版"],
            ["模型 B", "基准条件", "+18", "0.094 [0.086, 0.102]", "4 题完整版"],
            ["模型 B", r"旧版条件$^{a}$", "+22", "0.106 [0.097, 0.115]", "3 题子集"],
        ],
        "ex4_note": r"注：N = 1,200（5 组随机种子）；方括号为 95% 置信区间。$^{a}$不含 1 项辅助指标。",
        "rate": "采纳率",
        "wave": "调查波次",
        "districts": ["北区", "南区"],
        "before_ex1_title": "模型比较与波次趋势",
        "before_ex1_note": "注：历史记忆模型纳入前期经验；柱状为第六波均值。",
        "before_ex2_title": "RMSEA 拟合误差（阈值 <= 0.08）",
        "ex2_ylabel": r"RMSEA（阈值 $\leq$ 0.08）",
        "ex2_models": ["模型 A", "模型 B"],
        "ex2_conds": ["基准组", "历史组"],
        "before_ex3_title": "15 项分级情景之年度净影响（千元）",
        "ex3_xlabel": "年度净影响（$K）",
        "ex3_tiers": ["低风险", "中风险", "高风险"],
    },
}

FONTS = {
    "en": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "zh-TW": ["Microsoft JhengHei", "Noto Sans TC", "Noto Sans CJK TC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "PingFang TC", "DejaVu Sans"],
    "zh-CN": ["Microsoft YaHei", "SimHei", "Noto Sans SC", "Noto Sans CJK SC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "DejaVu Sans"],
}


def _configure_before_fonts(locale: str) -> None:
    plt.rcdefaults()
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = FONTS[locale]
    plt.rcParams["axes.unicode_minus"] = False


def render_ex1_before(locale: str, out_path: Path) -> None:
    t = LABELS[locale]
    _configure_before_fonts(locale)
    x = np.arange(6)
    obs = np.array([0.14, 0.22, 0.34, 0.45, 0.56, 0.64])
    cur = np.array([0.12, 0.17, 0.23, 0.30, 0.37, 0.43])
    his = np.array([0.13, 0.21, 0.32, 0.43, 0.53, 0.60])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.4))
    fig.subplots_adjust(wspace=0.22, top=0.82, bottom=0.20)
    fig.suptitle(t["before_ex1_title"], fontsize=13, fontweight="bold")  # intentional-title

    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.plot(x, obs, "k-o", label=t["observed"])
    ax1.plot(x, cur, "b-s", label=t["current"])
    ax1.plot(x, his, "r--^", label=t["history"])
    ax1.set_title(f"Panel A: {t['panel_a']}", fontsize=10)  # intentional-title # intentional-panel-label # intentional-small-text
    ax1.set_xticks(x)
    ax1.set_xticklabels(t["waves"], fontsize=9)  # intentional-small-text
    ax1.set_ylabel(t["rate"], fontsize=10)  # intentional-small-text
    ax1.set_ylim(0.0, 0.80)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True)  # intentional-legend # intentional-small-text

    bars = ax2.bar([0, 1], [0.64, 0.43], color=["#888888", "#1f77b4"], width=0.55)
    ax2.bar_label(bars, fmt="%.2f", fontsize=9, padding=2)  # intentional-bar-label # intentional-small-text
    ax2.set_title(f"Panel B: {t['panel_b']}", fontsize=10)  # intentional-title # intentional-panel-label # intentional-small-text
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels([t["observed"], t["current"]], fontsize=9)  # intentional-small-text
    ax2.set_ylim(0.0, 0.85)  # intentional-ylim-diff
    ax2.grid(True, axis="y", linestyle=":", alpha=0.6)

    fig.text(0.5, 0.04, t["before_ex1_note"], ha="center", fontsize=8.5, style="italic")  # intentional-note # intentional-small-text
    export_publication_figure(fig, out_path, dpi=180)
    plt.close(fig)


def render_ex1_after(locale: str, out_path: Path) -> None:
    apply_publication_style(locale.lower())
    t = LABELS[locale]
    x = np.arange(6)
    obs = np.array([0.14, 0.22, 0.34, 0.45, 0.56, 0.64])
    cur = np.array([0.12, 0.17, 0.23, 0.30, 0.37, 0.43])
    cur_se = np.array([0.025, 0.030, 0.034, 0.038, 0.040, 0.042])
    his = np.array([0.13, 0.21, 0.32, 0.43, 0.53, 0.61])
    his_se = np.array([0.024, 0.028, 0.032, 0.035, 0.036, 0.037])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.7), gridspec_kw={"width_ratios": [1.18, 1.0]})
    fig.subplots_adjust(wspace=0.34, top=0.80, bottom=0.16)

    style_open_axes(ax1)
    add_panel_label(ax1, "a", t["panel_a"], x=-0.13, y=1.06)
    plot_trajectory_with_band(
        ax1, x, obs, label=t["observed"], color=PALETTE["charcoal"], marker="o", linestyle="-", markersize=7.5, zorder=4
    )
    plot_trajectory_with_band(
        ax1, x, cur, ci_low=cur - 1.96 * cur_se, ci_high=cur + 1.96 * cur_se,
        label=t["current"], color=PALETTE["blue"], marker="s", linestyle="-", markersize=7.0, zorder=3
    )
    plot_trajectory_with_band(
        ax1, x, his, ci_low=his - 1.96 * his_se, ci_high=his + 1.96 * his_se,
        label=t["history"], color=PALETTE["vermilion"], marker="D", linestyle="--", markersize=6.8, zorder=3
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(t["waves"])
    ax1.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8])
    ax1.set_ylim(0.0, 0.84)
    ax1.set_xlabel(t["wave"])
    ax1.set_ylabel(t["rate"])

    style_open_axes(ax2)
    add_panel_label(ax2, "b", t["panel_b"], x=-0.14, y=1.06)
    rng = np.random.default_rng(2026)
    group_x = np.array([0.0, 1.05])
    width = 0.23
    means = {
        "observed": np.array([0.64, 0.56]),
        "current": np.array([0.43, 0.36]),
        "history": np.array([0.61, 0.54]),
    }
    cis = {
        "observed": np.array([0.055, 0.050]),
        "current": np.array([0.048, 0.045]),
        "history": np.array([0.044, 0.042]),
    }
    specs = [
        ("observed", -width, PALETTE["charcoal"]),
        ("current", 0.0, PALETTE["blue"]),
        ("history", width, PALETTE["vermilion"]),
    ]
    for key, offset, color in specs:
        xs = group_x + offset
        ys = means[key]
        errs = cis[key]
        ax2.bar(
            xs, ys, width=width * 0.88, color=color, alpha=0.80,
            edgecolor=color, linewidth=1.1, zorder=2
        )
        ax2.errorbar(
            xs, ys, yerr=errs, fmt="none", ecolor=PALETTE["ink"], elinewidth=1.4, capsize=3.5, zorder=4
        )
        for gx, mean_v in zip(xs, ys):
            pts = mean_v + rng.normal(0.0, 0.022, size=5)
            jitter = rng.uniform(-width * 0.20, width * 0.20, size=5)
            ax2.scatter(
                gx + jitter, pts, s=26, color=color, edgecolors="#FFFFFF", linewidths=0.9, alpha=0.92, zorder=5
            )

    ax2.set_xticks(group_x)
    ax2.set_xticklabels(t["districts"])
    ax2.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8])
    ax2.set_ylim(0.0, 0.84)
    ax2.set_ylabel(t["rate"])

    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.98),
        ncol=3, frameon=False, fontsize=13.5, columnspacing=2.0
    )
    export_publication_figure(fig, out_path, dpi=220)
    plt.close(fig)


def render_ex2_before(locale: str, out_path: Path) -> None:
    t = LABELS[locale]
    _configure_before_fonts(locale)
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    fig.subplots_adjust(top=0.86, bottom=0.26)
    vals = [0.068, 0.064, 0.094, 0.106]
    errs = [0.008, 0.007, 0.008, 0.009]
    x_labels = [
        f"{t['ex2_models'][0]} ({t['ex2_conds'][0]})",
        f"{t['ex2_models'][0]} ({t['ex2_conds'][1]})",
        f"{t['ex2_models'][1]} ({t['ex2_conds'][0]})",
        f"{t['ex2_models'][1]} ({t['ex2_conds'][1]})",
    ]
    bars = ax.bar(np.arange(4), vals, yerr=errs, capsize=4, color=["#ff3b30", "#ff958e", "#18a018", "#74c974"], width=0.62)
    ax.bar_label(bars, fmt="%.3f", fontsize=9, padding=2)  # intentional-bar-label # intentional-small-text
    ax.axhline(0.08, color="red", linestyle="--", linewidth=1.6)
    ax.text(0.55, 0.083, "Threshold <= 0.08", color="red", fontsize=10, fontweight="bold")  # intentional-small-text
    ax.set_xticks(np.arange(4))
    ax.set_xticklabels(x_labels, rotation=28, ha="right", fontsize=9.5)  # intentional-small-text
    ax.set_yticks([0.00, 0.04, 0.08, 0.10, 0.12])  # intentional-ticks
    ax.set_ylim(0.0, 0.13)
    ax.set_ylabel("RMSEA", fontsize=11)
    ax.set_title(t["before_ex2_title"], fontsize=13, fontweight="bold")  # intentional-title
    export_publication_figure(fig, out_path, dpi=180)
    plt.close(fig)


def render_ex2_after(locale: str, out_path: Path) -> None:
    apply_publication_style(locale.lower())
    t = LABELS[locale]
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    fig.subplots_adjust(top=0.84, bottom=0.16)
    style_open_axes(ax)

    rng = np.random.default_rng(77)
    x_pos = np.array([0.0, 1.0])
    width = 0.28
    cur_vals = np.array([0.068, 0.094])
    cur_ci = np.array([0.008, 0.008])
    his_vals = np.array([0.064, 0.106])
    his_ci = np.array([0.007, 0.009])

    ax.axhline(0.08, color=PALETTE["charcoal"], linestyle="--", linewidth=1.5, zorder=1)

    ax.bar(
        x_pos - width / 2, cur_vals, width=width * 0.90,
        color=PALETTE["slate"], alpha=0.78, label=t["ex2_conds"][0], zorder=2
    )
    ax.bar(
        x_pos + width / 2, his_vals, width=width * 0.90,
        color=PALETTE["blue"], alpha=0.86, label=t["ex2_conds"][1], zorder=2
    )

    ax.errorbar(
        x_pos - width / 2, cur_vals, yerr=cur_ci, fmt="none",
        ecolor=PALETTE["ink"], elinewidth=1.4, capsize=4, zorder=4
    )
    ax.errorbar(
        x_pos + width / 2, his_vals, yerr=his_ci, fmt="none",
        ecolor=PALETTE["ink"], elinewidth=1.4, capsize=4, zorder=4
    )

    for gx, mv in zip(x_pos - width / 2, cur_vals):
        pts = mv + rng.normal(0.0, 0.004, size=6)
        jit = rng.uniform(-width * 0.20, width * 0.20, size=6)
        ax.scatter(gx + jit, pts, s=34, color=PALETTE["slate"], edgecolors="#FFFFFF", linewidths=1.0, zorder=5)

    for gx, mv in zip(x_pos + width / 2, his_vals):
        pts = mv + rng.normal(0.0, 0.004, size=6)
        jit = rng.uniform(-width * 0.20, width * 0.20, size=6)
        ax.scatter(gx + jit, pts, s=34, color=PALETTE["blue"], edgecolors="#FFFFFF", linewidths=1.0, zorder=5)

    ax.set_xticks(x_pos)
    ax.set_xticklabels(t["ex2_models"])
    ax.set_xlim(-0.48, 1.48)
    ax.set_yticks([0.00, 0.04, 0.08, 0.12])
    ax.set_ylim(0.0, 0.13)
    ax.set_ylabel(t["ex2_ylabel"])
    fig.legend(loc="upper center", bbox_to_anchor=(0.52, 0.96), ncol=2, frameon=False, fontsize=13.5, columnspacing=2.0)
    export_publication_figure(fig, out_path, dpi=220)
    plt.close(fig)


def render_ex3_before(locale: str, out_path: Path) -> None:
    t = LABELS[locale]
    _configure_before_fonts(locale)
    names = [
        "L1", "L2", "L3", "L4", "L5",
        "M1", "M2", "M3", "M4", "M5",
        "H1", "H2", "H3", "H4", "H5",
    ]
    vals = [-18, -15, -12, -9, -6, -35, -30, -26, -22, -19, -58, -52, -47, -42, -37]
    fig, ax = plt.subplots(figsize=(8.8, 5.2))
    fig.subplots_adjust(left=0.12, right=0.96, top=0.90, bottom=0.14)
    y = np.arange(len(names))
    ax.barh(y, vals, color="#5698d4", height=0.68)
    ax.axvline(0, color="#333333", linewidth=1.0)
    for yi, v in zip(y, vals):
        ax.text(v - 1.5, yi, f"${v}K", va="center", ha="right", fontsize=8.5)  # allow-raw-cur # intentional-small-text
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9)  # intentional-small-text
    ax.set_xticks([-60, -40, -20, 0])
    ax.set_xticklabels([f"{'$'}-60K", f"{'$'}-40K", f"{'$'}-20K", "$0"])
    ax.set_xlim(-69, 4)
    ax.set_xlabel(t["ex3_xlabel"], fontsize=11)
    ax.set_title(t["before_ex3_title"], fontsize=12.5, fontweight="bold")  # intentional-title
    export_publication_figure(fig, out_path, dpi=180)
    plt.close(fig)


def render_ex3_after(locale: str, out_path: Path) -> None:
    apply_publication_style(locale.lower())
    t = LABELS[locale]
    groups = [
        np.array([-18.0, -15.0, -12.0, -9.0, -6.0]),
        np.array([-35.0, -30.0, -26.0, -22.0, -19.0]),
        np.array([-58.0, -52.0, -47.0, -42.0, -37.0]),
    ]
    colors = [PALETTE["teal"], PALETTE["blue"], PALETTE["vermilion"]]

    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    fig.subplots_adjust(left=0.22, right=0.96, top=0.92, bottom=0.17)
    style_open_axes(ax)

    positions = np.array([1.0, 2.0, 3.0])
    # Five scenarios per tier are too few for a boxplot: show each one and mark the median.
    for pos, vals, color in zip(positions, groups, colors):
        ax.scatter(vals, np.full_like(vals, pos), s=90, color=color, edgecolors="#FFFFFF", linewidths=1.3, zorder=4)
        ax.vlines(np.median(vals), pos - 0.26, pos + 0.26, color=PALETTE["ink"], linewidth=2.2, zorder=3)

    ax.axvline(0.0, color=PALETTE["charcoal"], linestyle="--", linewidth=1.3, zorder=1)
    ax.set_yticks(positions)
    ax.set_yticklabels(t["ex3_tiers"])
    ax.set_ylim(0.45, 3.55)
    ax.set_xticks([-60, -40, -20, 0])
    ax.set_xticklabels(["-$60K", "-$40K", "-$20K", "$0"])
    ax.set_xlim(-65, 5)
    ax.set_xlabel(t["ex3_xlabel"].split("(")[0].split("（")[0].strip())  # ticks already carry the unit
    export_publication_figure(fig, out_path, dpi=220)
    plt.close(fig)


def render_ex4_after(locale: str, out_path: Path) -> None:
    apply_publication_style(locale.lower())
    t = LABELS[locale]
    fig, ax = plt.subplots(figsize=(10.2, 4.35))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.96, bottom=0.04)
    ax.axis("off")

    ax.text(0.01, 0.94, t["ex4_table_num"], fontsize=13.5, fontweight="bold", color=PALETTE["ink"], transform=ax.transAxes)
    ax.text(0.095, 0.94, t["ex4_table_title"], fontsize=13.5, style="italic", color=PALETTE["charcoal"], transform=ax.transAxes)

    # Top 1.5 pt rule
    ax.plot([0.01, 0.99], [0.87, 0.87], color=PALETTE["ink"], linewidth=1.8, transform=ax.transAxes, clip_on=False)

    # Grouped spanner header over RMSEA & Scale Scope (paper/booktabs style)
    ax.text(0.79, 0.80, t["ex4_spanner"], fontsize=12.5, fontweight="bold", ha="center", color=PALETTE["ink"], transform=ax.transAxes)
    ax.plot([0.59, 0.99], [0.75, 0.75], color=PALETTE["charcoal"], linewidth=1.0, transform=ax.transAxes, clip_on=False)

    cols = [
        (t["ex4_headers"][0], 0.015, "left"),
        (t["ex4_headers"][1], 0.21, "left"),
        (t["ex4_headers"][2], 0.53, "right"),
        (t["ex4_headers"][3], 0.78, "right"),
        (t["ex4_headers"][4], 0.985, "right"),
    ]
    for htxt, hx_pos, halign in cols:
        ax.text(hx_pos, 0.66, htxt, fontsize=12.5, fontweight="bold", ha=halign, color=PALETTE["ink"], transform=ax.transAxes)

    # Header-bottom 0.8 pt rule
    ax.plot([0.01, 0.99], [0.60, 0.60], color=PALETTE["ink"], linewidth=0.95, transform=ax.transAxes, clip_on=False)

    for r_i, (m, c, bias, fit, sc) in enumerate(t["ex4_rows"]):
        y_pos = 0.49 - r_i * 0.105
        ax.text(0.015, y_pos, m, fontsize=12.5, ha="left", color=PALETTE["ink"], transform=ax.transAxes)
        ax.text(0.21, y_pos, c, fontsize=12.5, ha="left", color=PALETTE["ink"], transform=ax.transAxes)
        ax.text(0.53, y_pos, bias, fontsize=12.5, ha="right", color=PALETTE["ink"], transform=ax.transAxes)
        ax.text(
            0.78, y_pos, fit, fontsize=12.5, fontweight="bold" if r_i == 1 else "normal",
            ha="right", color=PALETTE["ink"], transform=ax.transAxes,
        )
        ax.text(0.985, y_pos, sc, fontsize=12.5, ha="right", color=PALETTE["slate"], transform=ax.transAxes)

    # Bottom 1.5 pt rule & concise metadata note
    ax.plot([0.01, 0.99], [0.11, 0.11], color=PALETTE["ink"], linewidth=1.8, transform=ax.transAxes, clip_on=False)
    ax.text(0.01, 0.02, t["ex4_note"], fontsize=11.5, color=PALETTE["slate"], transform=ax.transAxes)  # intentional-note

    export_publication_figure(fig, out_path, dpi=220)
    plt.close(fig)


KIT_LABELS = {
    "en": {
        "rows": ("Previous", "Ours"), "steps": ["Rain and flow data", "Fixed parameters", "Runoff model", "Forecast"],
        "new": "Learned parameters",
        "extra": ["DATA INGESTION", "Quality control", "Normalization", "Gap filling", "PARAMETER NETWORK", "RUNOFF MODEL",
                  "Snow", "Soil", "Routing", "Loss", "Optimizer", "FORECAST OUTPUT"],
        "names": ("Observed", "Model A", "Model B"), "x": "Lead time (days)", "y": "Error (m)",
        "caption": "Figure 3. Forecast error by lead time.\nShading shows 95% confidence intervals.",
    },
    "zh-TW": {
        "rows": ("原方法", "本研究"), "steps": ["雨量與流量資料", "固定參數", "逕流模型", "預報"], "new": "學習式參數",
        "extra": ["資料匯入", "品質檢核", "正規化", "缺值填補", "參數網路", "逕流模型", "融雪", "土壤", "河道演算", "損失函數", "最佳化", "預報輸出"],
        "names": ("觀測", "模型 A", "模型 B"), "x": "預報時距（天）", "y": "誤差（m）",
        "caption": "圖 3. 不同預報時距的誤差。\n陰影為 95% 信賴區間。",
    },
    "zh-CN": {
        "rows": ("原方法", "本研究"), "steps": ["雨量与流量数据", "固定参数", "径流模型", "预报"], "new": "学习式参数",
        "extra": ["数据导入", "质量控制", "归一化", "缺值填补", "参数网络", "径流模型", "融雪", "土壤", "河道演算", "损失函数", "优化器", "预报输出"],
        "names": ("观测", "模型 A", "模型 B"), "x": "预报时距（天）", "y": "误差（m）",
        "caption": "图 3. 不同预报时距的误差。\n阴影为 95% 置信区间。",
    },
}


def render_ex5_before(locale: str, out_path: Path) -> None:
    """Every component in one diagram, small bold gray text, long crossing arrows."""
    _configure_before_fonts(locale)
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.axis("off")
    spots = [(1.2, 5), (4.2, 5.3), (4.2, 4.2), (7.2, 5.3), (10.4, 5), (1.2, 2.6), (4.2, 3), (4.2, 1.9), (4.2, 0.8), (7.4, 2.8), (7.4, 1), (10.6, 2)]
    fills = ["#E8D9F1", "#F3F3F3", "#F3F3F3", "#F3F3F3", "#FBE3C8", "#CFE8D5", "#F3F3F3", "#F3F3F3", "#F3F3F3", "#F9D4D4", "#F9D4D4", "#CDE3F7"]
    for (x, y), name, fill in zip(spots, KIT_LABELS[locale]["extra"], fills):
        ax.text(x, y, name, ha="center", va="center", fontsize=7.5, color="#777777", fontweight="bold",  # intentional-small-text
                bbox={"boxstyle": "round,pad=0.7", "facecolor": fill, "edgecolor": "#BBBBBB"})
    for a, b in [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (4, 5), (5, 6), (5, 7), (5, 8), (6, 9), (7, 9), (8, 9), (9, 10), (10, 4), (9, 11), (4, 11), (0, 5)]:
        ax.annotate("", spots[b], spots[a], arrowprops={"arrowstyle": "->", "color": "#AAAAAA", "shrinkA": 24, "shrinkB": 24,
                                                          "connectionstyle": "arc3,rad=0.15"})
    export_publication_figure(fig, out_path, dpi=180)
    plt.close(fig)


def _kit_png(figure: dict, locale: str, out_path: Path) -> None:
    spec = {"data_status": "illustrative", "style": {"locale": locale.lower()}, "figures": [figure]}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "spec.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        figure_kit.run(path, Path(folder))
        out_path.write_bytes((Path(folder) / f"{figure['id']}.png").read_bytes())


def render_ex5_after(locale: str, out_path: Path) -> None:
    t = KIT_LABELS[locale]
    ours = [t["steps"][0], {"text": t["new"], "new": True}, *t["steps"][2:]]
    _kit_png({"id": "ex5", "kind": "diagram", "width": 6.4, "height": 1.4,
              "rows": [{"name": t["rows"][0], "steps": t["steps"]}, {"name": t["rows"][1], "steps": ours}]}, locale, out_path)


def render_ex6(locale: str, out_path: Path, good: bool) -> None:
    """The same plot placed in one journal column: canvas far wider than the column, or equal to it."""
    t = KIT_LABELS[locale]
    x = np.arange(1, 8)
    curves = [(t["names"][1], 0.12 + 0.075 * x, "#0072B2"), (t["names"][2], 0.10 + 0.045 * x, "#D55E00")]
    with tempfile.TemporaryDirectory() as folder:
        plot = Path(folder) / "ex6.png"
        if good:
            _kit_png({"id": "ex6", "kind": "lines", "width": "single", "height": 2.1, "x": x.tolist(), "xlabel": t["x"], "ylabel": t["y"],
                      "ylim": [0, 0.8], "series": [{"name": n, "y": y.tolist(), "low": (y * 0.88).tolist(), "high": (y * 1.12).tolist()}
                                                   for n, y, _ in curves]}, locale, plot)
        else:
            _configure_before_fonts(locale)
            fig, ax = plt.subplots(figsize=(10, 6.3))
            for name, y, color in curves:
                ax.plot(x, y, color=color, label=name)
                ax.fill_between(x, y * 0.88, y * 1.12, color=color, alpha=0.16)
            ax.set_xlabel(t["x"], fontsize=10)  # intentional-small-text
            ax.set_ylabel(t["y"], fontsize=10)  # intentional-small-text
            ax.legend(fontsize=10)  # intentional-legend # intentional-small-text
            fig.savefig(plot, dpi=300)
            plt.close(fig)
        _configure_before_fonts(locale)
        image = plt.imread(plot)
        page = plt.figure(figsize=(3.75, 2.75))
        page.add_axes([0.2 / 3.75, 0.52 / 2.75, 3.35 / 3.75, 3.35 * image.shape[0] / image.shape[1] / 2.75]).imshow(image, aspect="auto")
        page.axes[0].axis("off")
        page.text(0.2 / 3.75, 0.42 / 2.75, t["caption"], fontsize=8, va="top")  # intentional-small-text
        page.savefig(out_path, dpi=300, facecolor="#FFFFFF")
        plt.close(page)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for locale in ("en", "zh-TW", "zh-CN"):
        render_ex1_before(locale, OUT_DIR / f"ex1_multipanel_before_{locale}.png")
        render_ex1_after(locale, OUT_DIR / f"ex1_multipanel_after_{locale}.png")
        render_ex2_before(locale, OUT_DIR / f"ex2_threshold_before_{locale}.png")
        render_ex2_after(locale, OUT_DIR / f"ex2_threshold_after_{locale}.png")
        render_ex3_before(locale, OUT_DIR / f"ex3_distribution_before_{locale}.png")
        render_ex3_after(locale, OUT_DIR / f"ex3_distribution_after_{locale}.png")
        render_ex4_after(locale, OUT_DIR / f"ex4_table_after_{locale}.png")
        render_ex5_before(locale, OUT_DIR / f"ex5_diagram_before_{locale}.png")
        render_ex5_after(locale, OUT_DIR / f"ex5_diagram_after_{locale}.png")
        render_ex6(locale, OUT_DIR / f"ex6_printsize_before_{locale}.png", good=False)
        render_ex6(locale, OUT_DIR / f"ex6_printsize_after_{locale}.png", good=True)
    print(f"Generated 33 example figures in {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
