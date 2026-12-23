"""Defects found by an independent audit and by running the tools on published papers."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "academic-writing-skills" / "scripts"))

from audit_citations import audit_citations  # noqa: E402
from audit_companion_limits import check_text_formatting  # noqa: E402
from audit_prose_patterns import audit_text  # noqa: E402
import audit_epistemic_diff as epistemic  # noqa: E402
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


@pytest.mark.parametrize("before,after,same", [
    ("Uptake rose (Smith and Jones, 2020).", "Uptake rose (Brown and Jones, 2020).", False),
    ("Smith and Jones (2020) report it.", "It was reported (Smith & Jones, 2020).", True),
    ("王大明與李四（2020）指出。", "張三與李四（2020）指出。", False),
    ("王大明與李四（2020）指出。", "根據王大明與李四（2020）。", True),
])
def test_lead_author_is_part_of_the_citation(before, after, same):
    kinds = [d["kind"] for d in epistemic.meaning_drift(before, after)]
    assert ("citation" not in kinds) is same


def test_input_files_are_compared_in_place(tmp_path):
    for name, count in (("a", "three"), ("b", "four")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "main.tex").write_text("\\section{Results}\n\\input{results}\n")
        (tmp_path / name / "results.tex").write_text(
            f"We find {count} clear clusters.\n\nSites spread over the three clusters.\n\\input{{main}}\n")
    result = arc.compare(arc.read_manuscript(tmp_path / "a/main.tex"), arc.read_manuscript(tmp_path / "b/main.tex"))
    assert "COHER003" in [c["code"] for c in result["cues"]]


@pytest.mark.parametrize("cell,value", [("1e-5", 1e-5), (2e-6, 2e-6), ("2.5×10⁻³", 0.0025), ("1,234.5", 1234.5),
                                        ("−3.2 ± 0.1", -3.2), ("9¹", 9), ("2 x 10^{-3}", 0.002), (".05", 0.05), ("-.25", -0.25), ("NA", None)])
def test_table_numbers_include_exponents(cell, value):
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(ROOT / "skills" / "academic-writing-skills" / "assets"))
    import figure_kit
    assert figure_kit._number(cell) == pytest.approx(value)


BEFORE = ("The release-aware network and the baseline are compared.\n\nThe test period has two drought years.\n\n"
          "In 2015 and 2018 the release-aware network had an error of 5.7. The release-aware network missed the peak.")


def test_partial_rename_is_located():
    after = BEFORE.replace("In 2015 and 2018 the release-aware network", "In 2015 and 2018 the dam-informed model").replace(
        "The release-aware network missed", "The dam-informed model missed")
    cues = [c for c in arc.compare(BEFORE, after)["cues"] if c["code"] == "COHER010"]
    assert len(cues) == 1 and "release-aware network" in cues[0]["message"] and cues[0]["at"]["paragraph"] == 1
    everywhere = BEFORE.replace("release-aware network", "dam-informed model")
    assert "COHER010" not in [c["code"] for c in arc.compare(BEFORE, everywhere)["cues"]]


def test_added_year_locates_the_old_count():
    after = BEFORE.replace("In 2015 and 2018", "In 2015, 2018, and 2019")
    cues = [c for c in arc.compare(BEFORE, after)["cues"] if c["code"] == "COHER003"]
    assert [c["at"]["paragraph"] for c in cues] == [2]


def test_results_swapped_between_groups_are_flagged():
    text = "Group A was tested first. The effect was {}significant. Group B was tested second. The effect was {}significant."
    assert epistemic.compare_epistemic_stance(text.format("", "not "), text.format("not ", ""))["status"] == "FINDINGS"


def test_text_after_a_subfile_is_read(tmp_path):
    (tmp_path / "results.tex").write_text(
        "\\documentclass[main]{subfiles}\n\\begin{document}\nFlow rose.\n\\end{document}\n")
    main = tmp_path / "main.tex"
    main.write_text("\\begin{document}\n\\subfile{results}\n\\section{Conclusion}\nStorage fell.\n\\end{document}\n")
    text = arc.read_manuscript(main)
    assert "Flow rose." in text and "Storage fell." in text


@pytest.mark.parametrize("before,after,same", [
    ("Demand rose (World Bank, 2022).", "Demand rose (Asian Bank, 2022).", False),
    ("Recently, Smith (2020) showed it.", "It was shown (Smith, 2020).", True),
    ("Uptake rose (Smith, 2020a, 2020b).", "Uptake rose (Smith, 2020a, 2020c).", False),
    ("Uptake rose (Smith, 2020a,b).", "Uptake rose (Smith, 2020a,c).", False),
    ("Uptake rose (Smith, 2020a,b).", "Smith (2020a, 2020b) saw it rise.", True),
    ("流量上升（張三，2020a、2020b）。", "流量上升（張三，2020a、2020c）。", False),
    ("As Smith (2020), a survey, shows.", "Smith (2020), a survey, shows it.", True),
    ("王大明（2020）指出流量上升。", "李大明（2020）指出流量上升。", False),
    ("根據王大明（2020），流量上升。", "王大明（2020）指出流量上升。", True),
    ("王大明與李四（2020）指出。", "李大明與李四（2020）指出。", False),
    ("Consult Smith (2020) for details.", "See Smith (2020) for details.", True),
    ("我們與張三（2020）的研究使用相同資料。", "本研究與張三（2020）的研究使用相同資料。", True),
    ("In Smith (2020) it rose.", "It rose (Smith, 2020).", True),
])
def test_group_authors_are_compared_in_full(before, after, same):
    assert ("citation" not in [d["kind"] for d in epistemic.meaning_drift(before, after)]) is same


@pytest.mark.parametrize("before,after", [
    ("# Results\n\nFlow rose in spring.", "# Limitations\n\nFlow rose in spring."),
    ("Flow rose in spring.\n\nStorage fell in autumn.", "Flow rose in spring. Storage fell in autumn."),
])
def test_layout_changes_are_reported(before, after):
    result = arc.compare(before, after)
    assert result["status"] == "CHECK_LOCATIONS" and [c["code"] for c in result["cues"]] == ["COHER011"]


def test_appendix_after_references_is_read():
    text = "# Results\n\nFlow rose.\n\n# References\n\nSmith, J. (2020). A title.\n\n# Appendix A\n\nStorage was {}."
    result = arc.compare(text.format("low"), text.format("high"))
    assert result["changed_paragraphs"] == [2] and result["sentences"]["after"] == 2


def test_included_text_reaches_the_prose_checks(tmp_path):
    (tmp_path / "main.tex").write_text("\\begin{document}\n\\input{results}\n\\end{document}\n")
    (tmp_path / "results.tex").write_text("It is worth noting that flow rose in spring at every gauge.\n")
    report = run_manuscript_check(tmp_path / "main.tex")
    assert "worth noting" in str(report["blocking_findings"] + report["diagnostic_findings"]).lower()


def _kit():
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(ROOT / "skills" / "academic-writing-skills" / "assets"))
    import figure_kit
    return figure_kit


def _spec(tmp_path, *figures):
    import json
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"data_status": "illustrative", "figures": list(figures)}))
    return path


def test_points_outside_requested_limits_are_refused(tmp_path):
    kit = _kit()
    axes = {"xlabel": "x", "ylabel": "y"}
    scatter = {"id": "s", "kind": "scatter", "x": [0.2, 3], "y": [0.1, 0.4], "lim": [0, 1], "caption": "c", **axes}
    lines = {"id": "l", "kind": "lines", "x": [1, 2, 3], "xlim": [1, 2], "series": [{"name": "a", "y": [1, 2, 3]}], "caption": "c", **axes}
    for figure in (scatter, lines):
        with pytest.raises(kit.SpecError, match="outside"):
            kit.run(_spec(tmp_path, figure), tmp_path / "out")


def test_redrawing_one_figure_keeps_other_captions(tmp_path):
    kit = _kit()
    tables = [{"id": i, "kind": "table", "columns": ["a"], "rows": [["1"]], "caption": f"Caption {i}."} for i in ("A", "B")]
    spec = _spec(tmp_path, *tables)
    kit.run(spec, tmp_path / "out")
    kit.run(spec, tmp_path / "out", {"A"})
    text = (tmp_path / "out" / "captions.md").read_text()
    assert text.count("## ") == 2 and "Caption B." in text


@pytest.mark.parametrize("after", [
    "Group A was not significant. Group B was significant.",
    "Group A was not significant; Group B was significant.",
])
def test_strict_proofread_rejects_a_negation_moved_between_groups(after):
    before = "Group A was significant. Group B was not significant."
    assert any("negation" in d["kind"] for d in epistemic.meaning_drift(before, after))


def test_one_word_condition_label_is_followed_after_a_rename():
    text = ("Under Baseline, agents see today. In the {0} condition, agents also see earlier storms.\n\n"
            "Agents store more water under {0} than under Baseline in dry years.\n\n"
            "Costs rose under History while storage stayed flat.")
    cues = arc.compare(text.format("History"), text.format("Cumulative"))["cues"]
    assert any(cue["code"] == "COHER010" and "'History'" in cue["message"] for cue in cues)


def test_added_year_questions_the_wave_count_but_not_another_study():
    text = ("Lee et al. (2021) surveyed farmers across three waves.\n\nWe surveyed farmers in 2005, 2007{}.\n\n"
            "We averaged the three-wave scores for each farm.")
    cues = arc.compare(text.format(", and 2009"), text.format(", 2009, and 2011"))["cues"]
    assert [cue["at"]["paragraph"] for cue in cues if cue["code"] == "COHER003"] == [3]


@pytest.mark.parametrize("count, flagged", [("two", True), ("three", False)])
def test_announced_questions_match_their_labels(count, flagged):
    text = f"We ask {count} research questions.\n\nRQ1. Who stores?\n\nRQ2. When?\n\nRQ3. Why?\n\nWe study farms."
    assert any(cue["code"] == "COHER005" for cue in arc.structure_cues(text)) is flagged


def test_citations_without_a_reference_list_are_reported(tmp_path):
    draft = tmp_path / "intro.md"
    draft.write_text("Storage fell (Lee, 2020). Chen et al. (2021) saw the same in dry years.\n", encoding="utf-8")
    report = run_manuscript_check(draft)
    assert any(item["code"] == "TEXT003" for item in report["diagnostic_findings"])


@pytest.mark.parametrize("before, after, changed", [
    ("The effect held only in rural counties. The effect held in urban counties.",
     "The effect held in rural counties. The effect held only in urban counties.", True),
    ("The effect was tested in A. The effect was significant. We then tested B. The effect was not significant.",
     "The effect was tested in A. The effect was not significant. We then tested B. The effect was significant.", True),
    ("甲組顯著上升。乙組未顯著上升。", "甲組未顯著上升。乙組顯著上升。", True),
    ("Flow remained stable during summer.", "Flow increased during summer.", True),
    ("流量在夏季維持穩定。", "流量在夏季增加。", True),
    ("Flow increased during summer.", "Flow remained stable during summer.", True),
    ("Treatment never worked. Placebo worked.", "Treatment worked. Placebo never worked.", True),
    ("甲組未上升。乙組上升。", "甲組上升。乙組未上升。", True),
    ("Treatment did not work. Placebo worked.", "Treatment worked. Placebo did not work.", True),
    ("The treatment did not reduce flow. The control reduced flow.",
     "The control did not reduce flow. The treatment reduced flow.", True),
    ("Flow remained stable during summer.", "Flow climbed during summer.", True),
    ("Rainfall increased; streamflow remained stable.", "Rainfall increased; streamflow increased.", True),
    ("Rainfall increased; streamflow remained stable.", "Rainfall remained stable; streamflow increased.", True),
    ("The temperature remained stable. The pressure increased.", "The pressure was steady. Temperature increased.", True),
    ("Flow did not rise. Rainfall rose.", "Flow rose. Rainfall did not rise.", True),
    ("Flow did not fall in May. Rainfall fell in May.", "Flow fell in May. Rainfall did not fall in May.", True),
    ("Mean annual flow at the lower gauge did not rise after the dam was built. Mean annual rainfall over the basin rose.",
     "Mean annual flow at the lower gauge rose after the dam was built. Mean annual rainfall over the basin did not rise.", True),
    ("Samples were collected at the same station every day throughout the trial. "
     "The treatment did not reduce flow, and rainfall increased during winter.",
     "Samples were collected at the same station every day throughout the trial. "
     "The treatment reduced streamflow, and precipitation did not increase during winter.", True),
    ("In May, group A did not differ but group B did differ.", "Group A did differ but in May group B did not differ.", True),
    # Harmless edits
    ("The treatment did not reduce flow. The control reduced flow.",
     "The control reduced flow. The treatment did not reduce flow.", False),
    ("Rainfall increased; streamflow remained stable.", "Streamflow remained stable; rainfall increased.", False),
    ("The effect held only in the participating rural counties.",
     "The effect held in the participating rural counties only.", False),
    ("This raises a question about storage.", "This prompts a question about storage.", False),
    ("The value falls within the range.", "The value lies within the range.", False),
    ("The effects were not significant in either of the two treatment groups.",
     "The effects in either of the two treatment groups were not significant.", False),
    ("We cut the samples into thin sections.", "We sliced the samples into thin sections.", False),
    ("The samples were cut into sections.", "The samples were sliced into sections.", False),
    ("Model A outperforms Model B.", "Model A performs better than Model B.", False),
    ("More than half of respondents agreed.", "Over half of respondents agreed.", False),
    ("The method works only for small samples and does not scale.",
     "The method works for small samples only and does not scale.", False),
    ("There was no change in flow in any of the monitored sites during the entire study period. Rainfall did not increase.",
     "Rainfall did not increase. There was no change in flow at any of the monitored sites during the entire study period.", False),
    ("The temperature remained stable. The pressure increased.", "The pressure increased. Temperature was steady.", False),
    ("我們在田間，2020、2021 年均使用相同方法。", "我們在農田，2020、2021 年均使用相同方法。", False),
    ("In urban counties, flow did not rise. Rainfall rose.", "Flow did not rise in urban counties. Rainfall rose.", False),
    ("We sampled in May. Flow did not rise, and rainfall rose.", "We sampled in May, and flow did not rise. Rainfall rose.", False),
    ("The treatment did not affect flow, and rainfall varied seasonally.",
     "Rainfall varied by season, and the treatment did not affect flow.", False),
    ("We sampled in May. The flow did not rise, and rainfall rose.",
     "We sampled during May, and the flow did not rise. Rainfall rose.", False),
    ("We sampled more than 50 sites.", "We sampled over 50 sites.", False),
    ("我們在冬季取樣，2020和2021年都採用相同流程。", "我們在冬季採樣，2020和2021年都採用相同流程。", False),
    ("Flow increased. We collected additional samples.", "Flow increased. We collected more samples.", False),
    ("The gap narrowed during summer.", "The gap decreased during summer.", False),
    ("Flow rose in summer.", "Flow was higher in summer.", False),
    ("The effect held only in rural counties.", "The effect held in rural counties only.", False),
    ("We compared two groups. Excluding Group A, which was not sampled in May, the gap closed.",
     "We compared two groups, excluding Group A, which was not sampled in May. The gap closed.", False),
    ("In urban counties, flow did not rise.", "Flow did not rise in urban counties.", False),
    ("Flow did not significantly rise.", "Flow did not rise significantly.", False),
    ("Storage only rose in rural counties.", "Storage rose only in rural counties.", False),
    ("Flow climbed during summer.", "Flow increased during summer.", False),
    ("Flow rose in May. It then increased again.", "Flow rose in May and then increased again.", False),
])
def test_strict_proofread_follows_the_claim_not_the_sentence_number(before, after, changed):
    kinds = {d["kind"] for d in epistemic.meaning_drift(before, after)}
    assert bool(kinds) is changed, kinds


def test_author_of_a_chinese_multi_year_citation_is_compared():
    drift = epistemic.meaning_drift("流量上升（張三，2020a、2020b）。", "流量上升（李四，2020a、2020b）。")
    assert [d["kind"] for d in drift] == ["citation"]
    assert epistemic.meaning_drift("流量上升（參見張三，2020、2021）。", "流量上升（參見李四，2020、2021）。")
    assert epistemic.meaning_drift("流量上升（見張三（2020）；李四，2021、2022）。", "流量上升（見張三（2020）；王五，2021、2022）。")
    assert epistemic.meaning_drift("張三，2020、2021 都指出流量上升。", "李四，2020、2021 都指出流量上升。")
    assert epistemic.meaning_drift("流量上升[張三，2020、2021]。", "流量上升[李四，2020、2021]。")
    assert epistemic.meaning_drift("張三（2020、2021 年）指出流量上升。", "李四（2020、2021 年）指出流量上升。")
    assert epistemic.meaning_drift("流量上升（張三，2020、2021 年）。", "流量上升（李四，2020、2021 年）。")
    assert epistemic.meaning_drift("根據張三，2020、2021 年的研究，流量上升。", "根據李四，2020、2021 年的研究，流量上升。")
    assert epistemic.meaning_drift("流量上升（ 張三，2020、2021）。", "流量上升（ 李四，2020、2021）。")
    assert not epistemic.meaning_drift("流量上升（張三，2020、2021）。", "流量上升（ 張三，2020、2021）。")
