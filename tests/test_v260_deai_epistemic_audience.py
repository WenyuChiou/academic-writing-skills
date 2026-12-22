from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "academic-writing-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import audit_analysis_report as aar  # noqa: E402
import audit_epistemic_diff as aed  # noqa: E402
import audit_prose_patterns as app  # noqa: E402


def test_cjk_sentence_splitting_and_prose027():
    text = (
        "本研究利用面板数据分析城市洪涝损失变化。样本覆盖全国二十四个沿海重点城市地区。"
        "回归结果显示排水设施投入能够降低灾害风险。同时气候异常因素显著提高了极端降雨频率。"
        "综合来看城市防洪规划需要兼顾工程与制度。"
    )
    sents = app.split_sentences_unified(text)
    assert len(sents) == 5
    findings = app.audit_text(text, "zh-sample", {})
    assert any(f["code"] == "PROSE027" for f in findings)


def test_grant_headings_exempt_from_cjk_stock_phrases():
    text = "## 研究意义\n\n现状防洪图将 4,100 户住宅划在百年一遇洪泛区之外。"
    findings = app.audit_text(text, "grant", {})
    assert not any(f["code"] == "PROSE003" for f in findings)


def test_beyond_transition_bucket_and_prose023_to_026():
    beyond = "Beyond precipitation, we examine housing age. Beyond income, we compare lease status. Beyond distance, we check elevation. Floods hit low blocks hardest."
    f_b = app.audit_text(beyond, "b", {})
    p19 = [f for f in f_b if f["code"] == "PROSE019"]
    assert p19 and p19[0]["metrics"]["bucket_counts"].get("transition", 0) >= 3

    concess = "While prior surveys measure attitudes, they miss timing.\n\nAlthough models track rainfall, they omit moving.\n\nWe test relocation."
    assert any(f["code"] == "PROSE023" for f in app.audit_text(concess, "c", {}))

    hollow = "Homeowners bought more coverage than renters. These findings provide valuable insights into flood resilience planning."
    assert any(f["code"] == "PROSE024" for f in app.audit_text(hollow, "h", {}))

    tricolon = (
        "The model is accurate, scalable, and interpretable. "
        "It enables planning, monitoring, and adaptation. "
        "Outputs stay transparent, flexible, and actionable."
    )
    assert any(f["code"] == "PROSE025" for f in app.audit_text(tricolon, "t", {}))

    p = "Urban drainage systems regulate surface runoff during convective storms across neighborhoods. Engineers inspect inlet grates before summer peaks to prevent sudden ponding. Maintenance logs record clearing frequency alongside historical complaint calls."
    uniform = "\n\n".join([p] * 5)
    assert any(f["code"] == "PROSE026" for f in app.audit_text(uniform, "u", {}))


def test_prose017_suppressed_with_explanation_and_diagnostic():
    explained = "Table 1 shows higher uptake among homeowners because mortgages require coverage (p = 0.01)."
    assert not any(f["code"] == "PROSE017" for f in app.audit_text(explained, "e", {}))
    bare = "Table 1 lists group means. Group A differed from Group B (p = 0.01)."
    hits = [f for f in app.audit_text(bare, "b", {}) if f["code"] == "PROSE017"]
    assert hits and hits[0].get("severity") == "diagnostic"


def test_epistemic_diff_catches_drift_and_allows_deai():
    assert any(f["code"] == "EPIST001" for f in aed.compare_epistemic_stance(
        "Flood exposure was associated with relocation.",
        "Flood exposure caused relocation.",
    )["findings"])
    assert any(f["code"] == "EPIST002" for f in aed.compare_epistemic_stance(
        "Drainage upgrades may reduce peak depth.",
        "Drainage upgrades will reduce peak depth.",
    )["findings"])
    assert any(f["code"] == "EPIST003" for f in aed.compare_epistemic_stance(
        "模型未偵測到顯著的長期趨勢。",
        "模型偵測到顯著的長期趨勢。",
    )["findings"])
    assert any(f["code"] == "EPIST004" for f in aed.compare_epistemic_stance(
        "Group A outperformed Group B (Smith, 2021).",
        "Group B outperformed Group A (Smith, 2021).",
    )["findings"])
    clean = aed.compare_epistemic_stance(
        "It is important to note that flood exposure was associated with relocation.",
        "Flood exposure was associated with relocation.",
    )
    assert clean["status"] == "PASS"


def test_epistemic_diff_catches_all_mf1_counterexamples_and_mf2_empty_cli():
    # MF1 regression vectors from Opus 5.6 xhigh Round 1
    traps = [
        ("Renters: 12%; homeowners: 31%.", "Renters: 31%; homeowners: 12%."),
        ("β = -0.41", "β = 0.41"),
        ("p < .05", "p < .01"),
        ("p < 0.05", "p > 0.05"),
        ("差異不顯著。", "差異顯著。"),
        ("Results cannot be extrapolated.", "Results can be extrapolated."),
        ("X was associated with Y. Rain caused Z.", "X caused Y. Rain caused Z."),
        ("A rose while B fell.", "A fell while B rose."),
        ("Smith (2020) found an effect.", "Jones (2020) found an effect."),
        ("Smith et al. (2020) reported a drop.", "Jones et al. (2020) reported a drop."),
        ("An increasing trend was observed.", "A decreasing trend was observed."),
        ("此效應並非由收入導致。", "此效應由收入導致。"),
        ("Prior work [@smith2020] agrees.", "Prior work [@jones2020] agrees."),
    ]
    for before, after in traps:
        res = aed.compare_epistemic_stance(before, after)
        assert res["findings"], f"missed drift: {before!r} -> {after!r}"

    # "not only X but also Y" simplification must NOT raise EPIST003
    no_conflict = aed.compare_epistemic_stance(
        "Flooding is not only costly but also recurring.",
        "Flooding is costly and recurring.",
    )
    assert not any(f["code"] == "EPIST003" for f in no_conflict["findings"])

    # --allow-semantic-change relaxes EPIST001/002 only, still catches numeric drift
    relaxed = aed.compare_epistemic_stance(
        "Exposure was associated with 12% loss.",
        "Exposure caused 19% loss.",
        allow_semantic_change=True,
    )
    codes = {f["code"] for f in relaxed["findings"]}
    assert "EPIST001" not in codes and "EPIST004" in codes

    # MF2: missing CLI args must exit 2
    import subprocess
    rc = subprocess.run([sys.executable, str(SCRIPTS / "audit_epistemic_diff.py")], capture_output=True).returncode
    assert rc == 2


def test_analysis007_blocks_waiver_over_failing_audit(tmp_path: Path):
    (tmp_path / ".research").mkdir()
    (tmp_path / ".research" / "analysis_audit.json").write_text(
        json.dumps({
            "schema_version": "analysis_verifier.v1",
            "ok": False,
            "verdict": "FAIL",
            "project_id": "p",
            "project_scopes": ["."],
            "inputs_manifest": [],
            "inputs_digest": "0" * 64,
            "discovery": [],
            "findings": [],
        }),
        encoding="utf-8",
    )
    findings, meta = aar.evaluate_analysis_audit(
        explicit_project_root=tmp_path,
        stage="submission",
        analysis_waiver="not-applicable: qualitative study",
    )
    assert meta["status"] == "blocked"
    assert any(f["code"] == "ANALYSIS007" for f in findings)
