"""Regression and unit tests for Defect 1.6: target-aware .paper memory ranking and quota reservation."""

from __future__ import annotations

import builtins
import importlib.util
import json
from pathlib import Path
import re
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "academic-writing-skills" / "scripts"

BCE_SPEC = importlib.util.spec_from_file_location(
    "build_context_envelope_ranking_mod",
    SCRIPTS_DIR / "build_context_envelope.py",
)
assert BCE_SPEC is not None and BCE_SPEC.loader is not None
bce = importlib.util.module_from_spec(BCE_SPEC)
BCE_SPEC.loader.exec_module(bce)

VDN_SPEC = importlib.util.spec_from_file_location(
    "verify_delegate_numbers_ranking_mod",
    SCRIPTS_DIR / "verify_delegate_numbers.py",
)
assert VDN_SPEC is not None and VDN_SPEC.loader is not None
vdn = importlib.util.module_from_spec(VDN_SPEC)
VDN_SPEC.loader.exec_module(vdn)


def _extract_section_4(envelope_text: str) -> str:
    m = re.search(
        r"4\. PROJECT STATE & \.PAPER MEMORY LOCKS \(READ-ONLY\):\n(.*?)(?=\n\d+\. )",
        envelope_text,
        flags=re.DOTALL,
    )
    assert m is not None, f"Section 4 missing from envelope:\n{envelope_text}"
    return m.group(1)


def _write_fixture_project(
    tmp_path: Path,
    *,
    extra_methods_padding: int = 0,
) -> tuple[Path, Path, Path]:
    """Build a synthetic project with 12 state_locks, 28 claims (C25:gap on target), and 8 figures (F7 cited)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    methods_lines = [
        "Bootstrap confidence intervals use 2,000 household resamples across 50 fixed simulation seeds."
    ]
    for idx in range(extra_methods_padding):
        methods_lines.append(
            f"Auxiliary calibration equation ({idx + 1}) constrains hydrological boundary resistance "
            f"alpha_{idx + 1} = 0.{idx + 10} under stationary floodplain roughness assumptions."
        )
    methods_body = "\n\n".join(methods_lines)

    manuscript = tmp_path / "manuscript.md"
    manuscript.write_text(
        "# Coupled Floodplain Subsidy and Elevation Adaptation\n\n"
        "## Abstract\n\n"
        "Bundled elevation subsidies altered structural uptake by -14.2% among coastal renters.\n\n"
        "## 1. Introduction\n\n"
        "However, prior flood-insurance models leave open whether renter cohorts diverge from homeowners. "
        "RQ1: How do bundled elevation subsidies shift coastal renter uptake?\n\n"
        "## 2. Methods\n\n"
        f"{methods_body}\n\n"
        "## 3. Results\n\n"
        "### 3.1 Aggregate Baseline Trajectory\n\n"
        "Figure 2 shows aggregate municipal adoption plateaued at 18.4% in year five.\n\n"
        "### 3.2 Coastal Renter Subgroup Contrasts\n\n"
        "As shown in Figure 7, coastal renter elevation uptake fell by -14.2% (95% CI [-18.5%, -9.9%]), "
        "whereas homeowner insurance retention increased by +8.6%.\n\n"
        "## 4. Discussion\n\n"
        "The -14.2% coastal renter contraction in Section 3.2 bounds equitable flood protection.\n",
        encoding="utf-8",
    )

    # 12 state_locks: 9 early unrelated/other-scope locks + 2 target-relevant locks + 1 supplement-scoped lock
    semantic_locks = [
        {
            "id": f"L{i}",
            "kind": "lock",
            "canonical": f"Upstream archival survey protocol invariant {i} for pre-1995 census tracts",
            "required_roles": ["methods"] if i <= 3 else [],
        }
        for i in range(1, 10)
    ]
    semantic_locks.append(
        {
            "id": "L10_RES",
            "kind": "metric",
            "canonical": "Report coastal renter subgroup shifts as percentage-point changes",
            "forbidden_variants": ["relative odds shift"],
            "required_roles": ["results"],
        }
    )
    terminology = [
        {
            "id": "renter_cohort",
            "preferred": "coastal renter",
            "prohibited": ["tenant archetype"],
        }
    ]
    facts = [
        {
            "id": "F_SUPP_ONLY",
            "value": "Archival pilot N = 410",
            "scope_roles": ["supplement"],
        }
    ]
    state_path = tmp_path / "manuscript_state.json"
    state_path.write_text(
        json.dumps(
            {
                "semantic_locks": semantic_locks,
                "terminology": terminology,
                "facts": facts,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    paper_dir = tmp_path / ".paper"
    paper_dir.mkdir(exist_ok=True)

    # 28 claims: C1..C20 are early Intro/Methods/3.1 claims; C22 is a supported 3.2 claim;
    # C25 (past old [:20] cutoff!) is a status: gap claim targeting Section 3.2 / -14.2% / F7.
    claim_lines = ["claims:"]
    for i in range(1, 29):
        if i == 22:
            claim_lines.extend(
                [
                    f"  - id: C{i}",
                    '    text: "Homeowner insurance retention rose by +8.6% under bundled subsidies."',
                    '    section: "results"',
                    '    manuscript_anchors: ["Result section 3.2"]',
                    '    status: "supported"',
                ]
            )
        elif i == 25:
            claim_lines.extend(
                [
                    "  - id: C25",
                    '    text: "Coastal renter elevation uptake fell by -14.2% due to liquidity constraints."',
                    '    section: "results"',
                    '    manuscript_anchors: ["Result section 3.2"]',
                    '    figure_or_table: ["F7"]',
                    '    status: "gap"',
                    '    gap_reason: "Liquidity mechanism lacks direct household cash-flow log output."',
                ]
            )
        else:
            role = "introduction" if i <= 10 else ("methods" if i <= 20 else "discussion")
            claim_lines.extend(
                [
                    f"  - id: C{i}",
                    f'    text: "Background hydrological calibration statement number {i} across regional gauges."',
                    f'    section: "{role}"',
                    '    status: "supported"',
                ]
            )
    (paper_dir / "claims.yml").write_text("\n".join(claim_lines) + "\n", encoding="utf-8")

    # 8 figures: F1..F6 and F8 are uncited in 3.2; F7 is cited as "Figure 7" in Section 3.2.
    fig_lines = ["figures:"]
    for j in range(1, 9):
        if j == 7:
            fig_lines.extend(
                [
                    "  - id: F7",
                    '    key_numbers: "coastal renter -14.2% [-18.5%, -9.9%]; homeowner +8.6%"',
                    '    caption_in_manuscript: "Figure 7. Coastal renter vs. homeowner subgroup trajectories."',
                    '    supports_claims: ["C22", "C25"]',
                ]
            )
        else:
            fig_lines.extend(
                [
                    f"  - id: F{j}",
                    f'    key_numbers: "regional catchment gauge baseline index {j * 11}.0"',
                    f'    caption_in_manuscript: "Figure {j}. Regional catchment map {j}."',
                ]
            )
    (paper_dir / "figures.yml").write_text("\n".join(fig_lines) + "\n", encoding="utf-8")

    return manuscript, state_path, paper_dir


def test_target_paper_memory_survives_12_state_locks_28_claims_8_figures_normal_and_ultra_compact(
    tmp_path: Path,
) -> None:
    manuscript, state_path, paper_dir = _write_fixture_project(tmp_path)
    blocks, spine = bce.load_or_build_spine(manuscript, state_path=state_path, paper_dir=paper_dir)

    ext = spine["external_memory"]
    assert len(ext["state_locks"]) == 12
    assert len(ext["paper_claims"]) == 28
    assert len(ext["paper_claim_records"]) == 28
    assert len(ext["paper_figures"]) == 8
    assert len(ext["paper_figure_records"]) == 8

    # 1. Normal mode (max_tokens=4500 -> cap=10: state=5, claims=3, figures=2)
    env_normal, meta_normal = bce.build_scoped_context_envelope(
        blocks,
        spine,
        target_locator="3.2",
        max_tokens=4500,
    )
    assert meta_normal["within_budget"] is True
    assert meta_normal["est_tokens"] <= 4500

    sec4_normal = _extract_section_4(env_normal)
    sec4_normal_bullets = [ln for ln in sec4_normal.splitlines() if ln.startswith("  - ")]
    # 10 selected locks/claims/figures + 1 budget omission [Note]
    assert len(sec4_normal_bullets) == 11
    assert "[C25:gap]" in sec4_normal
    assert "[C22:supported]" in sec4_normal
    assert "[F7]" in sec4_normal
    assert "[L10_RES:metric]" in sec4_normal
    assert "[TERM:renter_cohort]" in sec4_normal
    # Out-of-scope supplement lock must not crowd out target locks
    assert "[FACT:F_SUPP_ONLY]" not in sec4_normal
    assert "[Note] +38 lower-relevance locks/claims/figures omitted for budget (" in sec4_normal
    assert ", ...)" in sec4_normal

    # 2. ultra_compact mode under default max_tokens=4500 ceiling (rich upstream RQs/highlights push tiers 0..4 > 4500 tokens,
    #    forcing trim_schedule's ultra_compact=True tier while fitting cleanly <= 4500 tokens)
    dense_ms, dense_state, dense_paper = _write_fixture_project(
        tmp_path / "dense_case",
        extra_methods_padding=14,
    )
    extra_highlights = "\n\n".join(
        f"Highlight {k}: Multi-decadal floodplain governance simulation {k} demonstrates heterogeneous household "
        f"capital capitalization trajectories across coastal, riverine, and estuarine elevation subsidy tiers "
        f"under coupled socio-hydrological feedback scenarios and municipal zoning constraints."
        for k in range(1, 26)
    )
    extra_rqs = " ".join(
        f"RQ{k}: How does regional flood-insurance premium re-rating schedule {k} interact with liquidity-constrained "
        f"coastal household retrofit timing across multi-hazard storm-surge return periods?"
        for k in range(2, 18)
    )
    dense_text = dense_ms.read_text(encoding="utf-8")
    dense_text = dense_text.replace(
        "## Abstract\n\n",
        f"## Highlights\n\n{extra_highlights}\n\n## Abstract\n\n",
    ).replace(
        "RQ1: How do bundled elevation subsidies shift coastal renter uptake?",
        f"RQ1: How do bundled elevation subsidies shift coastal renter uptake? {extra_rqs}",
    )
    dense_ms.write_text(dense_text, encoding="utf-8")
    dense_blocks, dense_spine = bce.load_or_build_spine(
        dense_ms,
        state_path=dense_state,
        paper_dir=dense_paper,
    )
    env_ultra, meta_ultra = bce.build_scoped_context_envelope(
        dense_blocks,
        dense_spine,
        target_locator="3.2",
        max_tokens=4500,
    )
    assert meta_ultra["within_budget"] is True
    assert meta_ultra["est_tokens"] <= 4500

    sec4_ultra = _extract_section_4(env_ultra)
    sec4_ultra_bullets = [ln for ln in sec4_ultra.splitlines() if ln.startswith("  - ")]
    # 4 selected items (state=2, claims=1, figures=1) + 1 budget omission [Note]
    assert len(sec4_ultra_bullets) == 5
    # C25:gap MUST beat peer supported claim C22:supported for the single ultra_compact claim slot!
    assert "[C25:gap]" in sec4_ultra
    assert "[F7]" in sec4_ultra
    assert "[L10_RES:metric]" in sec4_ultra
    assert "[TERM:renter_cohort]" in sec4_ultra
    assert "[Note] +44 lower-relevance locks/claims/figures omitted for budget (" in sec4_ultra
    # Runner-up target-relevant claim C22 should surface right at the front of the omitted IDs preview
    note_line = next(ln for ln in sec4_ultra_bullets if "[Note]" in ln)
    assert "C22" in note_line


def test_quota_backfill_priority_order_and_no_note_when_under_cap() -> None:
    target_blocks = [
        {
            "id": "P010",
            "text": "Figure 3 shows treatment survival improved by 42.5% across urban hospitals.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.1 Urban Hospital Outcomes",
        }
    ]
    # 0 state_locks, 7 claims, 1 figure -> normal cap=10 keeps all 8 without a [Note] line
    ext_under = {
        "state_locks": [],
        "paper_claims": [f"[C{i}:supported] Claim {i} text." for i in range(1, 8)],
        "paper_figures": ["[F3] urban hospital +42.5%"],
    }
    sel_under, omit_under = bce._select_target_external_memory(
        ext_under,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        ultra_compact=False,
    )
    assert len(sel_under) == 8
    assert omit_under == []

    # 1 state_lock, 9 claims, 4 figures -> normal cap=10 reserves (1, 3, 2) = 6, backfills 4 unused state slots into claims first!
    ext_backfill = {
        "state_locks": ["[L1:lock] [scope: results] Urban hospital denominator lock"],
        "paper_claims": [f"[C{i}:supported] Urban hospital claim {i}." for i in range(1, 10)],
        "paper_figures": [f"[F{j}] Figure {j} summary" for j in range(1, 5)],
    }
    sel_bf, omit_bf = bce._select_target_external_memory(
        ext_backfill,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        ultra_compact=False,
    )
    assert len(sel_bf) == 10
    assert len(omit_bf) == 4
    # 1 state lock + (3 + 4 backfilled = 7) claims + 2 figures = 10
    assert sum(line.startswith("[L") for line in sel_bf) == 1
    assert sum(line.startswith("[C") for line in sel_bf) == 7
    assert sum(line.startswith("[F") for line in sel_bf) == 2
    assert any(line.startswith("[F3]") for line in sel_bf)


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_ingestion_loads_up_to_250_records_and_invalidates_legacy_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    block_yaml: bool,
) -> None:
    if block_yaml:
        monkeypatch.setitem(sys.modules, "yaml", None)
        real_import = builtins.__import__

        def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "yaml" or name.startswith("yaml."):
                raise ImportError("blocked for stdlib fallback test")
            return real_import(name, globals, locals, fromlist, level)

        monkeypatch.setattr(builtins, "__import__", guarded_import)
    else:
        pytest.importorskip("yaml")

    ms = tmp_path / "paper.md"
    ms.write_text(
        "# Title\n\n## 1. Introduction\n\nRQ1: Test?\n\n## 2. Results\n\n### 2.4 Late Block\n\n"
        "Figure 44 demonstrates late-stage latency dropped by 37.9%.\n",
        encoding="utf-8",
    )
    pdir = tmp_path / ".paper"
    pdir.mkdir()

    claims_txt = ["claims:"]
    for i in range(1, 261):
        if i == 245:
            claims_txt.append(
                '  - id: C245\n    text: "Late-stage latency dropped by 37.9% in Section 2.4."\n'
                '    figure_or_table: ["F44"]\n    status: "gap"'
            )
        else:
            claims_txt.append(f'  - id: C{i}\n    text: "Filler claim {i}."\n    status: "supported"')
    (pdir / "claims.yml").write_text("\n".join(claims_txt) + "\n", encoding="utf-8")

    figs_txt = ["figures:"]
    for j in range(1, 60):
        if j == 44:
            figs_txt.append('  - id: F44\n    key_numbers: "latency -37.9%"')
        else:
            figs_txt.append(f'  - id: F{j}\n    key_numbers: "baseline {j}"')
    (pdir / "figures.yml").write_text("\n".join(figs_txt) + "\n", encoding="utf-8")

    cache_file = tmp_path / "spine_cache.json"
    blocks, spine = bce.load_or_build_spine(ms, paper_dir=pdir, cache_file=cache_file)
    assert len(spine["external_memory"]["paper_claims"]) == 250
    assert len(spine["external_memory"]["paper_figures"]) == 59

    env, meta = bce.build_scoped_context_envelope(blocks, spine, target_locator="2.4")
    assert meta["within_budget"] is True
    sec4 = _extract_section_4(env)
    assert "[C245:gap]" in sec4
    assert "[F44]" in sec4

    # Simulate a pre-v2.1.1 cached spine missing paper_claim_records: load_or_build_spine must rebuild it
    stale_cached = json.loads(cache_file.read_text(encoding="utf-8"))
    stale_cached["external_memory"].pop("paper_claim_records", None)
    stale_cached["external_memory"]["paper_claims"] = stale_cached["external_memory"]["paper_claims"][:20]
    cache_file.write_text(json.dumps(stale_cached), encoding="utf-8")

    _, rebuilt_spine = bce.load_or_build_spine(ms, paper_dir=pdir, cache_file=cache_file)
    assert "paper_claim_records" in rebuilt_spine["external_memory"]
    assert len(rebuilt_spine["external_memory"]["paper_claims"]) == 250


def test_budget_omission_note_count_does_not_leak_into_numeric_provenance(tmp_path: Path) -> None:
    manuscript, state_path, paper_dir = _write_fixture_project(tmp_path)
    blocks, spine = bce.load_or_build_spine(manuscript, state_path=state_path, paper_dir=paper_dir)
    env_normal, _ = bce.build_scoped_context_envelope(blocks, spine, target_locator="3.2")
    assert "[Note] +38 lower-relevance locks/claims/figures omitted for budget" in env_normal

    # Passing the rendered plain-text envelope to verify_curated_salience must NOT authorize "38"
    verdict = vdn.verify_curated_salience(
        after_text="As shown in Figure 7, coastal renter uptake fell by -14.2% across 38 municipalities.",
        source_texts=[env_normal],
    )
    assert verdict["status"] == "FAIL"
    assert any(
        f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" and "38" in str(f)
        for f in verdict["findings"]
    )


def test_legacy_spine_without_structured_records_falls_back_cleanly(tmp_path: Path) -> None:
    manuscript, state_path, paper_dir = _write_fixture_project(tmp_path)
    blocks, spine = bce.load_or_build_spine(manuscript, state_path=state_path, paper_dir=paper_dir)
    # Strip new structured record keys to emulate an older pre-built spine dict passed by an external caller
    legacy_spine = json.loads(json.dumps(spine))
    legacy_spine["external_memory"].pop("paper_claim_records", None)
    legacy_spine["external_memory"].pop("paper_figure_records", None)

    env, meta = bce.build_scoped_context_envelope(blocks, legacy_spine, target_locator="3.2", max_tokens=4500)
    assert meta["within_budget"] is True
    sec4 = _extract_section_4(env)
    assert "[C25:gap]" in sec4
    assert "[F7]" in sec4
    assert "[Note] +38 lower-relevance locks/claims/figures omitted for budget (" in sec4


def test_p1_supplementary_display_ids_and_embedded_table_t01_tokens() -> None:
    assert bce._canonical_display_tokens_from_id("TabS5") == {"TAB:S5"}
    assert bce._canonical_display_tokens_from_id("[TabS5]") == {"TAB:S5"}
    assert bce._canonical_display_tokens_from_id("Tabs. S5") == {"TAB:S5"}
    assert bce._canonical_display_tokens_from_id("FigS1") == {"FIG:S1"}
    assert bce._canonical_display_tokens_from_id("(FigS1B)") == {"FIG:S1B", "FIG:S1"}
    assert bce._canonical_display_tokens_from_id("Figs. S1") == {"FIG:S1"}
    assert bce._canonical_display_tokens_from_id("EqS1") == {"EQ:S1"}
    assert bce._canonical_display_tokens_from_id("Eqs. (S1)") == {"EQ:S1"}
    assert bce._canonical_display_tokens_from_id("Table (T01)") == {"TAB:T01", "TAB:1"}

    target_blocks = [
        {
            "id": "P020",
            "text": "Supplementary Table S5 and Figure S1 confirm robustness across arid basins.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.3 Robustness Checks",
        }
    ]
    ext = {
        "state_locks": ["[L1:lock] Lock 1", "[L2:lock] Lock 2", "[L3:lock] Lock 3"],
        "paper_claim_records": [
            {
                "id": "C_MAIN5",
                "status": "supported",
                "formatted": "[C_MAIN5:supported] Main Table 5 baseline summary.",
                "text": "Main Table 5 baseline summary.",
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": ["Tab5"],
            },
            {
                "id": "C_SUPP5",
                "status": "supported",
                "formatted": "[C_SUPP5:supported] Supplementary sensitivity summary.",
                "text": "Supplementary sensitivity summary.",
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": ["TabS5"],
            },
        ],
        "paper_figure_records": [
            {
                "id": "Tab5",
                "status": "",
                "formatted": "[Tab5] main table 5 values",
                "text": "main table 5 values",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
            {
                "id": "Fig1",
                "status": "",
                "formatted": "[Fig1] main figure 1 values",
                "text": "main figure 1 values",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
            {
                "id": "TabS5",
                "status": "",
                "formatted": "[TabS5] arid basin robustness table",
                "text": "arid basin robustness table",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
        ],
    }
    selected_ultra, _ = bce._select_target_external_memory(
        ext,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        ultra_compact=True,
    )
    assert any(line.startswith("[C_SUPP5:supported]") for line in selected_ultra)
    assert not any(line.startswith("[C_MAIN5:supported]") for line in selected_ultra)
    assert "[TabS5] arid basin robustness table" in selected_ultra
    assert "[Tab5] main table 5 values" not in selected_ultra


def test_p1_crlf_envelope_budget_note_does_not_leak_into_numeric_provenance(tmp_path: Path) -> None:
    manuscript, state_path, paper_dir = _write_fixture_project(tmp_path)
    blocks, spine = bce.load_or_build_spine(manuscript, state_path=state_path, paper_dir=paper_dir)
    env_normal, _ = bce.build_scoped_context_envelope(blocks, spine, target_locator="3.2")
    env_crlf = env_normal.replace("\r\n", "\n").replace("\n", "\r\n")
    assert "\r\n  - [Note] +38 lower-relevance locks/claims/figures omitted for budget" in env_crlf

    verdict = vdn.verify_curated_salience(
        after_text="As shown in Figure 7, coastal renter uptake fell by -14.2% across 38 municipalities.",
        source_texts=[env_crlf],
    )
    assert verdict["status"] == "FAIL"
    assert any(
        f["code"] == "UNVERIFIED_NUMBER_IN_PROSE" and "38" in str(f)
        for f in verdict["findings"]
    )


def test_p1_deduplicates_locks_claims_figures_and_omitted_ids_preview() -> None:
    target_blocks = [
        {
            "id": "P015",
            "text": "Figure 7 shows coastal renter uptake fell by -14.2%.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.2 Coastal Renter Subgroup Contrasts",
        }
    ]
    ext = {
        "state_locks": [
            "[L1:lock] [scope: results] Coastal renter subgroup lock",
            "[L1:lock] [scope: results] Coastal renter subgroup lock",
            "[L2:lock] Global lock two",
            "[LOCK:lock] Unnamed omitted lock variant A",
            "[LOCK:lock] Unnamed omitted lock variant B",
        ],
        "paper_claim_records": [
            # Two identical-formatted C25 records carrying complementary metadata: must merge into 1 slot!
            {
                "id": "C25",
                "status": "gap",
                "formatted": "[C25:gap] Coastal renter uptake fell by -14.2%.",
                "text": "Coastal renter uptake fell by -14.2%.",
                "sentence": "",
                "anchors": ["Result section 3.2"],
                "section": [],
                "displays": [],
            },
            {
                "id": "C25",
                "status": "gap",
                "formatted": "[C25:gap] Coastal renter uptake fell by -14.2%.",
                "text": "Coastal renter uptake fell by -14.2%.",
                "sentence": "",
                "anchors": [],
                "section": ["results"],
                "displays": ["F7"],
            },
            {
                "id": "C26",
                "status": "supported",
                "formatted": "[C26:supported] Secondary coastal renter claim.",
                "text": "Secondary coastal renter claim.",
                "sentence": "",
                "anchors": ["Result section 3.2"],
                "section": ["results"],
                "displays": [],
            },
            # Malformed distinct-text record reusing already-selected ID C25: must not list C25 in omitted_ids!
            {
                "id": "C25",
                "status": "draft",
                "formatted": "[C25:draft] Stale unrelated background draft text.",
                "text": "Stale unrelated background draft text.",
                "sentence": "",
                "anchors": [],
                "section": ["introduction"],
                "displays": [],
            },
            {
                "id": "C99",
                "status": "supported",
                "formatted": "[C99:supported] Unrelated intro claim.",
                "text": "Unrelated intro claim.",
                "sentence": "",
                "anchors": [],
                "section": ["introduction"],
                "displays": [],
            },
        ],
        "paper_figure_records": [
            {
                "id": "F7",
                "status": "",
                "formatted": "[F7] coastal renter -14.2%",
                "text": "coastal renter -14.2%",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": ["C25"],
            },
            {
                "id": "F7",
                "status": "",
                "formatted": "[F7] coastal renter -14.2%",
                "text": "coastal renter -14.2%",
                "caption": "Figure 7. Trajectory.",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": ["C26"],
            },
            {
                "id": "F1",
                "status": "",
                "formatted": "[F1] study area map",
                "text": "study area map",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
        ],
    }

    selected_ultra, omitted_ultra = bce._select_target_external_memory(
        ext,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        target_locator="3.2",
        ultra_compact=True,
    )
    # 2 unique locks (L1, L2) + 1 claim (C25) + 1 figure (F7) = 4 unique items
    assert len(selected_ultra) == 4
    assert sum(line.startswith("[L1:") for line in selected_ultra) == 1
    assert sum(line.startswith("[C25:gap]") for line in selected_ultra) == 1
    assert sum(line.startswith("[F7]") for line in selected_ultra) == 1
    # Selected ID C25 must NEVER appear in omitted_ids, and duplicate omitted ID LOCK appears only once
    assert "C25" not in omitted_ultra
    assert omitted_ultra.count("LOCK") == 1
    assert "C26" in omitted_ultra


def test_p1_generic_results_heading_and_sibling_subsection_gap_ranking() -> None:
    # P2 check: negative percentage emits 1 canonical magnitude token, not 3
    assert len(bce._extract_ext_memory_numbers("coastal renter uptake fell by -14.2%")) == 1

    # Case A: Targeting subsection 3.2 must NOT boost a sibling 3.1 status:gap claim over a 3.2 claim
    blocks_32 = [
        {
            "id": "P030",
            "text": "Homeowner retention shifted across inland floodplains.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.2 Inland Floodplain Contrasts",
        }
    ]
    ext_sibling = {
        "state_locks": [],
        "paper_claim_records": [
            {
                "id": "C_SIBLING_GAP",
                "status": "gap",
                "formatted": "[C_SIBLING_GAP:gap] Unrelated coastal estuary calibration gap.",
                "text": "Unrelated coastal estuary calibration gap.",
                "sentence": "",
                "anchors": ["Result section 3.1"],
                "section": ["results"],
                "displays": [],
            },
            {
                "id": "C_TARGET_SUP",
                "status": "supported",
                "formatted": "[C_TARGET_SUP:supported] Homeowner retention shifted in inland settings.",
                "text": "Homeowner retention shifted in inland settings.",
                "sentence": "",
                "anchors": [],
                "section": ["results"],
                "displays": [],
            },
        ],
        "paper_figure_records": [],
    }
    sel_32, _ = bce._select_target_external_memory(
        ext_sibling,
        target_block_objs=blocks_32,
        target_roles=["results"],
        target_text=blocks_32[0]["text"],
        target_locator="3.2",
        ultra_compact=False,
    )
    assert sel_32[0].startswith("[C_TARGET_SUP:supported]")

    # Case B: Generic heading "3. Results" must NOT enter target_heading_phrases and grant +8 exact_unit_match to all Results claims
    blocks_generic = [
        {
            "id": "P040",
            "text": "Elevation retrofits reduced structural damage by -22.4%.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3. Results",
        }
    ]
    ext_generic = {
        "state_locks": [],
        "paper_claim_records": [
            {
                "id": "C_GENERIC_RES",
                "status": "supported",
                "formatted": "[C_GENERIC_RES:supported] Unrelated qualitative interviewee quote.",
                "text": "Unrelated qualitative interviewee quote.",
                "sentence": "",
                "anchors": ["Results"],
                "section": ["results"],
                "displays": [],
            },
            {
                "id": "C_NUM_MATCH",
                "status": "supported",
                "formatted": "[C_NUM_MATCH:supported] Elevation retrofits cut damage by -22.4%.",
                "text": "Elevation retrofits cut damage by -22.4%.",
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": [],
            },
        ],
        "paper_figure_records": [],
    }
    sel_gen, _ = bce._select_target_external_memory(
        ext_generic,
        target_block_objs=blocks_generic,
        target_roles=["results"],
        target_text=blocks_generic[0]["text"],
        target_locator="P040",
        ultra_compact=False,
    )
    assert sel_gen[0].startswith("[C_NUM_MATCH:supported]")


def test_r2_roman_numeral_heading_stripper_preserves_initial_roman_letters() -> None:
    assert bce._normalize_heading_phrase_for_anchor("## Methods") == "methods"
    assert bce._normalize_heading_phrase_for_anchor("## Limitations") == "limitations"
    assert bce._normalize_heading_phrase_for_anchor("## II. Methods") == "methods"
    assert bce._normalize_heading_phrase_for_anchor("### C-Reactive Protein") == "c-reactive protein"
    assert bce._normalize_heading_phrase_for_anchor("### Coastal Renter Contrasts") == "coastal renter contrasts"

    # Unnumbered "## Methods" and "## Limitations" must NOT mangle into "ethods"/"tations" and grant +8 exact_unit_match
    for heading_text, role_name, anchor_word in (
        ("## Methods", "methods", "Methods"),
        ("## Limitations", "limitations", "Limitations"),
    ):
        blocks_unnum = [
            {
                "id": "P050",
                "text": "Bootstrap calibration held sample retention at 91.4%.",
                "is_heading": False,
                "section_role": role_name,
                "section_heading": heading_text,
            }
        ]
        ext_unnum = {
            "state_locks": [],
            "paper_claim_records": [
                {
                    "id": "C_GENERIC_ANCHOR",
                    "status": "supported",
                    "formatted": "[C_GENERIC_ANCHOR:supported] Unrelated archival documentation note.",
                    "text": "Unrelated archival documentation note.",
                    "sentence": "",
                    "anchors": [f"{anchor_word} overview"],
                    "section": [role_name],
                    "displays": [],
                },
                {
                    "id": "C_EXACT_NUM",
                    "status": "supported",
                    "formatted": "[C_EXACT_NUM:supported] Bootstrap calibration held sample retention at 91.4%.",
                    "text": "Bootstrap calibration held sample retention at 91.4%.",
                    "sentence": "",
                    "anchors": [],
                    "section": [],
                    "displays": [],
                },
            ],
            "paper_figure_records": [],
        }
        selected, _ = bce._select_target_external_memory(
            ext_unnum,
            target_block_objs=blocks_unnum,
            target_roles=[role_name],
            target_text=blocks_unnum[0]["text"],
            target_locator="P050",
            ultra_compact=False,
        )
        assert selected[0].startswith("[C_EXACT_NUM:supported]"), (heading_text, selected)

    # "### C-Reactive Protein" must stay intact ("c-reactive protein") and match claims anchored to "C-Reactive Protein"
    blocks_crp = [
        {
            "id": "P060",
            "text": "Biomarker trajectories diverged in wave two.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "### C-Reactive Protein",
        }
    ]
    ext_crp = {
        "state_locks": [],
        "paper_claim_records": [
            {
                "id": "C_REACTIVE_DECOY",
                "status": "supported",
                "formatted": "[C_REACTIVE_DECOY:supported] Generic reactive polymer kinetics.",
                "text": "Generic reactive polymer kinetics.",
                "sentence": "",
                "anchors": ["Reactive Protein Polymer Appendix"],
                "section": ["results"],
                "displays": [],
            },
            {
                "id": "C_CRP_TARGET",
                "status": "supported",
                "formatted": "[C_CRP_TARGET:supported] Serum inflammation shifted across cohorts.",
                "text": "Serum inflammation shifted across cohorts.",
                "sentence": "",
                "anchors": ["Subsection C-Reactive Protein"],
                "section": ["results"],
                "displays": [],
            },
        ],
        "paper_figure_records": [],
    }
    sel_crp, _ = bce._select_target_external_memory(
        ext_crp,
        target_block_objs=blocks_crp,
        target_roles=["results"],
        target_text=blocks_crp[0]["text"],
        target_locator="P060",
        ultra_compact=False,
    )
    assert sel_crp[0].startswith("[C_CRP_TARGET:supported]")


def test_pr66_non_authoritative_figure_status_filtered_and_supported_suffix_preserved(
    tmp_path: Path,
) -> None:
    ms = tmp_path / "ms.md"
    ms.write_text(
        "# Title\n\n## 1. Introduction\n\nRQ1: Question?\n\n## 2. Results\n\n### 2.1 Main\n\n"
        "Figure 7 shows retention changed by -14.2%.\n",
        encoding="utf-8",
    )
    pdir = tmp_path / ".paper"
    pdir.mkdir()
    (pdir / "figures.yml").write_text(
        "figures:\n"
        "  - id: F_ONLY_MS_CAP\n"
        '    caption_in_manuscript: "Figure 9. Unverified draft manuscript caption 99.1%."\n'
        "  - id: F_DRAFT\n"
        '    status: "draft"\n'
        '    key_numbers: "unverified draft figure value 77.3%"\n'
        "  - id: F_GAP\n"
        '    status: "gap"\n'
        '    key_numbers: "unresolved gap figure value 66.4%"\n'
        "  - id: Fig7\n"
        '    status: "supported"\n'
        '    key_numbers: "verified retention -14.2%"\n',
        encoding="utf-8",
    )

    _, spine = bce.load_or_build_spine(ms, paper_dir=pdir)
    pfigs = spine["external_memory"]["paper_figures"]
    # caption_in_manuscript alone (without key_numbers/caption/summary) must not enter authoritative paper_figures
    assert not any("F_ONLY_MS_CAP" in entry for entry in pfigs)
    assert "[F_DRAFT:draft] unverified draft figure value 77.3%" in pfigs
    assert "[F_GAP:gap] unresolved gap figure value 66.4%" in pfigs
    assert "[Fig7:supported] verified retention -14.2%" in pfigs

    auth_texts = "\n".join(vdn.extract_authoritative_spine_texts(spine))
    assert "77.3%" not in auth_texts
    assert "66.4%" not in auth_texts
    assert "-14.2%" in auth_texts

    avail_displays = vdn.build_available_displays(spine=spine)
    assert "F_DRAFT" not in avail_displays
    assert "F_GAP" not in avail_displays
    assert "Fig7" in avail_displays
    assert "Figure 7" in avail_displays
    assert "Fig7:supported" not in avail_displays


def test_pr66_caption_cross_references_do_not_pollute_figure_identity_tokens() -> None:
    target_blocks = [
        {
            "id": "P020",
            "text": "As shown in Figure 7, coastal subgroup retention dropped.",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.2 Subgroup Retention",
        }
    ]
    ext = {
        "state_locks": ["[L1:lock] Lock 1", "[L2:lock] Lock 2"],
        "paper_claim_records": [
            {
                "id": "C1",
                "status": "supported",
                "formatted": "[C1:supported] Subgroup retention dropped.",
                "text": "Subgroup retention dropped.",
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": [],
            }
        ],
        "paper_figure_records": [
            {
                "id": "F1",
                "status": "supported",
                "formatted": "[F1:supported] overview map",
                "text": "overview map",
                "caption": "Figure 1. Study area overview (see Figure 7 for subgroup breakdowns).",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
            {
                "id": "F7",
                "status": "supported",
                "formatted": "[F7:supported] subgroup trajectories",
                "text": "subgroup trajectories",
                "caption": "Figure 7. Subgroup trajectories.",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
        ],
    }
    selected_ultra, _ = bce._select_target_external_memory(
        ext,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        ultra_compact=True,
    )
    assert "[F7:supported] subgroup trajectories" in selected_ultra
    assert "[F1:supported] overview map" not in selected_ultra


def test_pr66_f1_score_and_macro_micro_f1_do_not_trigger_figure_1_match() -> None:
    target_blocks = [
        {
            "id": "P025",
            "text": "Classifier macro-F1, macro F1, micro–F1, weighted F1, and F1-score improved across folds (Figure 4).",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.4 Classifier Evaluation",
        }
    ]
    ext = {
        "state_locks": ["[L1:lock] Lock 1", "[L2:lock] Lock 2"],
        "paper_claim_records": [
            {
                "id": "C1",
                "status": "supported",
                "formatted": "[C1:supported] Architecture claim.",
                "text": "Architecture claim.",
                "sentence": "",
                "anchors": [],
                "section": [],
                "displays": [],
            }
        ],
        "paper_figure_records": [
            {
                "id": "F1",
                "status": "supported",
                "formatted": "[F1:supported] conceptual framework diagram",
                "text": "conceptual framework diagram",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
            {
                "id": "F4",
                "status": "supported",
                "formatted": "[F4:supported] fold evaluation distribution",
                "text": "fold evaluation distribution",
                "caption": "",
                "anchors": [],
                "section": [],
                "displays": [],
                "supports_claims": [],
            },
        ],
    }
    selected_ultra, _ = bce._select_target_external_memory(
        ext,
        target_block_objs=target_blocks,
        target_roles=["results"],
        target_text=target_blocks[0]["text"],
        ultra_compact=True,
    )
    assert "[F4:supported] fold evaluation distribution" in selected_ultra
    assert "[F1:supported] conceptual framework diagram" not in selected_ultra

    # Mixed mention: "macro F1" metric + explicit "[F1]" figure reference MUST still detect F1
    mixed_blocks = [
        {
            "id": "P026",
            "text": "Classifier macro F1 reached 0.88 across folds (see [F1] for architecture).",
            "is_heading": False,
            "section_role": "results",
            "section_heading": "3.4 Classifier Evaluation",
        }
    ]
    selected_mixed, _ = bce._select_target_external_memory(
        ext,
        target_block_objs=mixed_blocks,
        target_roles=["results"],
        target_text=mixed_blocks[0]["text"],
        ultra_compact=True,
    )
    assert "[F1:supported] conceptual framework diagram" in selected_mixed


def test_pr66_oversized_section_4_trims_to_fit_max_tokens_budget(tmp_path: Path) -> None:
    ms = tmp_path / "ms_budget.md"
    ms.write_text(
        "# Study\n\n## 1. Introduction\n\nRQ1: Test?\n\n## 2. Results\n\n### 2.1 Core\n\n"
        "Figure 1 reports -8.4% shift.\n",
        encoding="utf-8",
    )
    long_tail = " ".join(f"terminology_clause_{k}" for k in range(700))
    state_path = tmp_path / "state.json"
    state_path.write_text(
        json.dumps(
            {
                "semantic_locks": [
                    {"id": f"L{i}", "kind": "lock", "canonical": f"Oversized lock {i} {long_tail}"}
                    for i in range(1, 7)
                ]
            }
        ),
        encoding="utf-8",
    )
    pdir = tmp_path / ".paper"
    pdir.mkdir()
    (pdir / "claims.yml").write_text(
        "claims:\n"
        + "\n".join(
            f'  - id: C{i}\n    text: "Oversized claim {i} -8.4% {long_tail}"\n    status: "supported"'
            for i in range(1, 5)
        )
        + "\n",
        encoding="utf-8",
    )
    (pdir / "figures.yml").write_text(
        "figures:\n"
        + "\n".join(
            f'  - id: F{j}\n    key_numbers: "Oversized figure {j} -8.4% {long_tail}"'
            for j in range(1, 3)
        )
        + "\n",
        encoding="utf-8",
    )

    blocks, spine = bce.load_or_build_spine(ms, state_path=state_path, paper_dir=pdir)
    env_4500, meta_4500 = bce.build_scoped_context_envelope(
        blocks,
        spine,
        target_locator="2.1",
        max_tokens=4500,
    )
    assert meta_4500["within_budget"] is True
    assert meta_4500["est_tokens"] <= 4500
    sec4_4500 = _extract_section_4(env_4500)
    assert "[Note] +" in sec4_4500
    assert "-8.4%" in sec4_4500 or "lower-relevance" in sec4_4500

    # Tight ceiling forcing (0, None, "count") and extreme floor forcing ("none" -> metadata only):
    env_floor, meta_floor = bce.build_scoped_context_envelope(
        blocks,
        spine,
        target_locator="2.1",
        max_tokens=1,
    )
    assert len(meta_floor["omitted_external_memory_ids"]) == 12
    assert "4. PROJECT STATE" not in env_floor
    tight_cap = meta_floor["est_tokens"] + 50
    env_tight, meta_tight = bce.build_scoped_context_envelope(
        blocks,
        spine,
        target_locator="2.1",
        max_tokens=tight_cap,
    )
    assert meta_tight["within_budget"] is True
    assert meta_tight["est_tokens"] <= tight_cap < 4500
    assert len(meta_tight["omitted_external_memory_ids"]) == 12
    sec4_tight = _extract_section_4(env_tight)
    sec4_tight_bullets = [ln for ln in sec4_tight.splitlines() if ln.startswith("  - ")]
    assert len(sec4_tight_bullets) == 1
    assert "[Note] +12 lower-relevance locks/claims/figures omitted for budget" in sec4_tight


def test_pr66_round2_supp_ranges_balanced_limit2_and_no_split_numbers(tmp_path: Path):
    # 1. Supplementary range Figures S1–S3 includes interior FIG:S2
    tokens = bce._extract_ext_display_tokens_from_prose(
        "Figures S1–S3 report cohort estimates (91.4%)."
    )
    assert {"FIG:S1", "FIG:S2", "FIG:S3"} <= tokens

    # 2. Balanced cap=2 prioritizes target claim + cited figure ahead of state locks, and drops >max_item_chars whole
    ext = {
        "state_locks": [
            "[TERM:lock1] Preferred term one",
            "[TERM:lock2] Preferred term two",
        ],
        "paper_claim_records": [
            {
                "id": "C_OVERSIZE",
                "status": "supported",
                "formatted": f"[C_OVERSIZE:supported] {'word ' * 130}12.34% effect",
                "text": "12.34% effect",
                "sentence": "",
                "anchors": ["2.1"],
                "section": ["results"],
                "displays": [],
            },
            {
                "id": "C_TARGET",
                "status": "gap",
                "formatted": "[C_TARGET:gap] Short target gap 91.4% aligned with FS2",
                "text": "Short target gap 91.4% aligned with FS2",
                "sentence": "",
                "anchors": ["2.1"],
                "section": ["results"],
                "displays": ["FigS2"],
            },
        ],
        "paper_figure_records": [
            {
                "id": "FS1",
                "status": "supported",
                "formatted": "[FS1:supported] Unrelated baseline",
                "text": "Unrelated baseline",
                "caption": "Figure S1 baseline",
                "anchors": [],
                "section": [],
                "displays": ["FigS1"],
                "supports_claims": [],
            },
            {
                "id": "FS2",
                "status": "supported",
                "formatted": "[FS2:supported] Interior supp estimate 91.4%",
                "text": "Interior supp estimate 91.4%",
                "caption": "Figure S2 cohort",
                "anchors": [],
                "section": [],
                "displays": ["FigS2"],
                "supports_claims": ["C_TARGET"],
            },
        ],
    }
    sel2, om2 = bce._select_target_external_memory(
        ext,
        target_block_objs=[{"id": "B2", "section_heading": "2.1 Results", "section_role": "results", "text": "Figures S1–S3 report cohort estimates (91.4%)."}],
        target_roles=["results"],
        target_text="Figures S1–S3 report cohort estimates (91.4%).",
        ultra_compact=True,
        max_items_override=2,
        max_item_chars=200,
    )
    joined = "\n".join(sel2)
    assert "[C_TARGET:gap]" in joined
    assert "[FS2:supported]" in joined
    assert "12.3 ..." not in joined
    assert "C_OVERSIZE" in om2


def test_pr66_greptile_whole_record_fits_above_600_chars_under_remaining_budget(tmp_path: Path):
    ms = tmp_path / "ms_budget_700.md"
    ms.write_text(
        "# Study\n\n## 1. Introduction\n\nRQ1: Test?\n\n## 2. Results\n\n### 2.1 Core\n\n"
        "See Table 1 reporting 77.7% gain.\n",
        encoding="utf-8",
    )
    target_text = f"Target effect 77.7% {'x ' * 330}tail"
    assert len(target_text) > 650
    paper_dir = tmp_path / ".paper"
    paper_dir.mkdir(parents=True)
    claims_rows = [
        {
            "id": "C_700",
            "status": "supported",
            "text": target_text,
            "anchors": ["2.1"],
            "section": "results",
            "displays": ["Table 1"],
        }
    ]
    for i in range(6):
        claims_rows.append(
            {
                "id": f"C_FILL_{i}",
                "status": "supported",
                "text": f"Secondary filler {i} {'y ' * 420}end",
                "anchors": ["2.1"],
                "section": "results",
            }
        )
    (paper_dir / "claims.yml").write_text(
        "".join(
            f'  - id: {r["id"]}\n    status: "{r["status"]}"\n    text: "{r["text"]}"\n    anchors: ["2.1"]\n    section: "results"\n'
            for r in claims_rows
        ).join(["claims:\n", ""]),
        encoding="utf-8",
    )
    blocks, spine = bce.load_or_build_spine(ms, paper_dir=paper_dir)
    _, meta_floor = bce.build_scoped_context_envelope(blocks, spine, target_locator="2.1", max_tokens=1)
    # Budget fits the 700-char whole target claim + omit note, while 4 huge 900-char items overflow.
    budget = meta_floor["est_tokens"] + 320
    env, meta = bce.build_scoped_context_envelope(blocks, spine, target_locator="2.1", max_tokens=budget)
    assert meta["within_budget"] is True
    assert "[C_700:supported]" in env
    assert "77.7%" in env
    assert "C_700" not in meta["omitted_external_memory_ids"]


def test_v212_supp_display_range_span_blanking_no_bare_endpoint_leak() -> None:
    # 1. Figures S1–3 emits FIG:S1..S3 and NEVER leaks bare FIG:3
    tokens_fig_s = bce._extract_ext_display_tokens_from_prose(
        "Figures S1–3 summarize sensitivity curves."
    )
    assert tokens_fig_s == {"FIG:S1", "FIG:S2", "FIG:S3"}
    assert "FIG:3" not in tokens_fig_s

    # 2. Tables S2–4 and Tables S2-4 emit TAB:S2..S4 and NEVER leak bare TAB:4
    for dash in ("–", "-"):
        tokens_tab_s = bce._extract_ext_display_tokens_from_prose(
            f"Tables S2{dash}4 report subgroup regressions."
        )
        assert tokens_tab_s == {"TAB:S2", "TAB:S3", "TAB:S4"}
        assert "TAB:4" not in tokens_tab_s

    # 3. Main-text numeric ranges (Figures 1–3 and Figures 1 to 3) still emit FIG:1..3
    for phrase in ("Figures 1–3 show baseline trends.", "Figures 1 to 3 show baseline trends."):
        tokens_main = bce._extract_ext_display_tokens_from_prose(phrase)
        assert tokens_main == {"FIG:1", "FIG:2", "FIG:3"}

    # 4. Mixed range + standalone item: Figures S1–3 and 5 emits FIG:S1..S3 and FIG:5 without FIG:3
    tokens_mixed = bce._extract_ext_display_tokens_from_prose(
        "Figures S1–3 and 5 contrast seasonal dynamics."
    )
    assert tokens_mixed == {"FIG:S1", "FIG:S2", "FIG:S3", "FIG:5"}
    assert "FIG:3" not in tokens_mixed

    # 4b. Large supplementary range (>12 span cap): Figures S1–14 emits endpoints FIG:S1 and FIG:S14 without bare FIG:14
    tokens_large_supp = bce._extract_ext_display_tokens_from_prose(
        "Figures S1–14 archive full sensitivity runs."
    )
    assert tokens_large_supp == {"FIG:S1", "FIG:S14"}
    assert "FIG:14" not in tokens_large_supp

    # 5. End-to-end ranking check: Figures S1–3 must NOT boost decoy Figure 3 over interior Figure S2
    ext = {
        "state_locks": [],
        "paper_claim_records": [],
        "paper_figure_records": [
            {
                "id": "F3",
                "status": "supported",
                "formatted": "[F3:supported] Unrelated main Figure 3",
                "text": "Unrelated main Figure 3",
                "caption": "Figure 3. Main experiment.",
                "anchors": [],
                "section": [],
                "displays": ["Figure 3"],
                "supports_claims": [],
            },
            {
                "id": "FS2",
                "status": "supported",
                "formatted": "[FS2:supported] Supplement S2 sensitivity",
                "text": "Supplement S2 sensitivity",
                "caption": "Figure S2. Sensitivity.",
                "anchors": [],
                "section": [],
                "displays": ["Figure S2"],
                "supports_claims": [],
            },
        ],
    }
    selected, _ = bce._select_target_external_memory(
        ext,
        target_block_objs=[
            {
                "id": "B10",
                "section_heading": "3.1 Sensitivity",
                "section_role": "results",
                "text": "Figures S1–3 summarize sensitivity curves.",
            }
        ],
        target_roles=["results"],
        target_text="Figures S1–3 summarize sensitivity curves.",
        ultra_compact=True,
        max_items_override=1,
    )
    assert selected == ["[FS2:supported] Supplement S2 sensitivity"]
