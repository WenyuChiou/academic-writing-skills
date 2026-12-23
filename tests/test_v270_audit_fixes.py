"""Defects found by an independent audit and by running the tools on published papers."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "academic-writing-skills" / "scripts"))

from audit_citations import audit_citations  # noqa: E402
from audit_companion_limits import check_text_formatting  # noqa: E402
from audit_prose_patterns import audit_text  # noqa: E402
import audit_revision_coherence as arc  # noqa: E402
from build_context_envelope import classify_section_role  # noqa: E402
from manuscript_check import run_manuscript_check  # noqa: E402
from verify_delegate_numbers import verify_strict_preservation  # noqa: E402


@pytest.mark.parametrize("before,after", [
    ("The groups did not differ significantly (p = 0.12).", "The groups differed significantly (p = 0.12)."),
    ("Outreach was associated with uptake.", "Outreach caused uptake."),
    ("Outreach coincided with uptake.", "Outreach led to uptake."),
    ("Uptake rose (Smith, 2019).", "Uptake rose (Jones, 2019)."),
    ("Uptake was higher in Ward A.", "Uptake was lower in Ward A."),
    ("The effect held only in rural counties.", "The effect held in rural counties."),
    ("Storage may explain the lag.", "Storage explains the lag."),
    ("兩組差異不顯著。", "兩組差異顯著。"),
    ("遮蔽與水溫相關。", "遮蔽導致水溫變化。"),
    ("甲站流量高於乙站。", "甲站流量低於乙站。"),
    ("流量增加 12%。", "流量減少 12%。"),
    ("此現象僅見於枯水期。", "此現象見於枯水期。"),
    ("王大明（2019）提出此法。", "李小華（2019）提出此法。"),
])
def test_proofread_verifier_rejects_changed_meaning(before, after):
    report = verify_strict_preservation(before, after)
    assert report["status"] == "FAIL", report


@pytest.mark.parametrize("before,after", [
    ("The method reduced error in all of the cases.", "The method cut error in all cases."),
    ("The difference was not significant.", "The difference was nonsignificant."),
    ("Floods were surveyed (Smith, 2020; World Bank, 2022a).", "Smith (2020) and World Bank (2022a) surveyed floods."),
    ("從上面的結果可以看得出來，流量增加了 12%。", "結果顯示，流量增加 12%。"),
    ("The trial ran in May 2020.", "The trial ran during May 2020."),
])
def test_proofread_verifier_accepts_harmless_rewording(before, after):
    report = verify_strict_preservation(before, after)
    assert report["status"] == "PASS", report


@pytest.mark.parametrize("before,after", [
    ("Table 1 shows that k rose from 41 to 46 days.", "Table 1 shows that k fell from 41 to 26 days."),
    ("表 1 顯示基流由 41 日增至 46 日。", "表 1 顯示基流由 41 日減至 26 日。"),
])
def test_prose_that_opens_with_a_table_is_compared(before, after):
    assert arc.compare(before, after)["changed_paragraphs"] == [1]
    assert arc.paragraphs_of("Table 1. Baseflow by site.\n\nText.")[0]["text"] == "Text."


@pytest.mark.parametrize("before,after,stale", [
    ("We find three clear clusters.\n\nSites spread over the three UMAP clusters.",
     "We find four clear clusters.\n\nSites spread over the three UMAP clusters.", 1),
    ("模型分出三個集群。\n\n測站分布於三個集群之中。", "模型分出四個集群。\n\n測站分布於三個集群之中。", 1),
    ("We find three clear clusters.\n\nWe use three models.", "We find four clear clusters.\n\nWe use three models.", 0),
])
def test_stale_spelled_count(before, after, stale):
    assert [c["code"] for c in arc.compare(before, after)["cues"]].count("COHER003") == stale


def test_bracketed_list_is_not_a_definition():
    text = "The complex modules (MSA, large-kernel conv) have fewer channels.\n\nMSA is costly."
    assert arc.structure_cues("MSA is used.\n\n" + text) == []
    assert [c["code"] for c in arc.structure_cues("MSA is used.\n\nWe use multi-head self-attention (MSA) here.")] == ["COHER004"]


def test_renumbered_citations_are_not_edits():
    assert arc.compare("We follow Swin [42] here.", "We follow Swin [45] here.")["status"] == "NO_CHANGE"


def _check(tmp_path, name, text, stage="submission"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return run_manuscript_check(path, stage=stage)


def _codes(report, kind="blocking_findings"):
    return {item["code"] for item in report[kind]}


@pytest.mark.parametrize("name", ["a.md", "a.tex"])
def test_placeholders_block_submission_only(tmp_path, name):
    text = "Accuracy rose by XX\\% [CITE]. TODO explain the outlier."
    assert "TEXT001" in _codes(_check(tmp_path, name, text))
    assert "TEXT001" in _codes(_check(tmp_path, name, text, "draft"), "diagnostic_findings")
    assert "TEXT001" not in _codes(_check(tmp_path, name, "Accuracy rose by 4 points in all tests."))


def test_empty_file_is_an_error(tmp_path):
    assert _check(tmp_path, "a.md", "")["status"] == "ERROR"


def test_latex_references_are_checked_across_files(tmp_path):
    (tmp_path / "refs.bib").write_text("@article{known, title={A}}\n@article{spare, title={B}}\n", encoding="utf-8")
    (tmp_path / "intro.tex").write_text("We extend \\cite{known} and \\cite{missingkey}. See \\ref{tab:none}.", encoding="utf-8")
    report = _check(tmp_path, "a.tex", "\\begin{document}\\input{intro}\\bibliography{refs}\\end{document}")
    assert {item.get("key") or item["match"] for item in report["blocking_findings"]} == {"missingkey", "tab:none"}
    assert "COMP008" in _codes(report, "diagnostic_findings")   # unused entry, reported once
    lone = _check(tmp_path, "b.tex", "We extend \\cite{known} here.")
    assert "TEX002" in _codes(lone, "diagnostic_findings")


def test_missing_display_is_reported(tmp_path):
    text = "Table 7 shows the result. See Figure 1.\n\n**Figure 1.** Flow by site."
    found = [f for f in _check(tmp_path, "a.md", text)["diagnostic_findings"] if f["code"] == "TEXT002"]
    assert [f["match"] for f in found] == ["table 7"]


def test_given_name_first_references_match(tmp_path):
    path = tmp_path / "a.md"
    path.write_text(
        "Pre-training helps (Dai and Le, 2015; Peters et al., 2018a; Devlin et al., 2018). See Graves (2012), "
        "Hugging Face (2021), and Ghost (2020).\n\n# References\n\n"
        "Andrew M Dai and Quoc V Le. 2015. Semi-supervised sequence learning. In NeurIPS, pages 3079-3087.\n\n"
        "Matthew Peters, Mark Neumann, and Luke Zettlemoyer. 2018a. Deep word representations. In NAACL.\n\n"
        "Jacob Devlin, Ming-Wei Chang, and Kristina Toutanova. BERT: Pre-training. arXiv preprint arXiv:1810.04805, 2018.\n\n"
        "Alex Graves. 2012. Supervised sequence labelling. Springer.\n\nHugging Face. 2021. Model hub.\n", encoding="utf-8")
    assert [(f["code"], f["key"]) for f in audit_citations(path)["findings"]] == [("CIT001", "ghost (2020)")]


def test_copernicus_references_match(tmp_path):
    path = tmp_path / "a.md"
    path.write_text(
        "Equifinality matters (Beven and Freer, 2001; Kirchner, 2006), as Ghost (2001) said.\n\n# References\n\n"
        "Beven, K. and Freer, J.: Equifinality in mechanistic modelling, Journal of Hydrology, 249, 11-29, 2001.\n\n"
        "Kirchner, J. W.: Getting the right answers: Linking models, Water Resources Research, 42, 2006.\n", encoding="utf-8")
    assert [(f["code"], f["key"]) for f in audit_citations(path)["findings"]] == [("CIT001", "ghost (2001)")]


def test_chinese_organizations_groups_and_gbt_references_match(tmp_path):
    path = tmp_path / "a.md"
    path.write_text(
        "經濟部水利署（2021）提出規劃。王大明等人（2018）分析旱災（李四光等，2016）。根據周大同（2017）與陳志明（2031）的結果一致。\n\n"
        "# 參考文獻\n\n經濟部水利署（2021）。水資源規劃。\n\n王大明、周大同、林小華（2018）。旱災分析。水利，12(3)，1-10。\n\n"
        "周大同. 洪水研究[J]. 水利学报, 2017, 12(3): 1-10.\n\n李四光, 周大同, 郑重. 地下水研究[J]. 水利学报, 2016, 12(3): 1-10.\n",
        encoding="utf-8")
    assert [(f["code"], f["key"]) for f in audit_citations(path)["findings"]] == [("CIT001", "陳志明 (2031)")]


def test_markdown_math_minus_is_not_a_currency_typo(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("The slope ranged from $-4$ to $-2$. The cost was $-40 per unit.", encoding="utf-8")
    assert len(check_text_formatting(path)) == 1


def test_chinese_repetition_and_phrase_variants():
    line = "本研究分析五個測站的水溫變化與河岸遮蔽的關係。"
    assert "PROSE001" in {f["code"] for f in audit_text(f"{line}\n\n{line}", "a", {})}
    assert "PROSE003" in {f["code"] for f in audit_text("這為後續工作奠定了堅實的基礎。", "a", {})}
    closed_loop = [f for f in audit_text("閉環控制系統維持水位。", "a", {}) if f["code"] == "PROSE003"]
    assert all(f["severity"] == "diagnostic" for f in closed_loop)


@pytest.mark.parametrize("heading,role", [
    ("## 摘要", "abstract"), ("## 一、前言", "introduction"), ("# 第二章 研究方法", "methods"), ("3.1 结果", "results"),
    ("## 四、討論", "discussion"), ("## 五、研究限制", "limitations"), ("## 六、結論與建議", "conclusion"),
])
def test_chinese_headings_have_roles(heading, role):
    assert classify_section_role(heading) == role
