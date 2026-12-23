"""Problems met while writing, revising and reviewing three invented papers from outline to final check."""

import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile
from xml.etree import ElementTree as ET

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "academic-writing-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import apply_verified_pass as avp  # noqa: E402
import audit_companion_limits as acl  # noqa: E402
import audit_revision_coherence as arc  # noqa: E402
from audit_epistemic_diff import compare_epistemic_stance  # noqa: E402
from audit_prose_patterns import audit_text  # noqa: E402
from audit_text_consistency import expand_text_macros, extract_text  # noqa: E402
import build_context_envelope as bce  # noqa: E402
from manuscript_check import _format_human_summary, _missing_display_captions, run_manuscript_check  # noqa: E402

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

PAPER = """# Paper

## 1 Results

Table 1 compares the two groups. The loss was 4.6 points in the dry group.

Table 1. Mean loss by group.

| Group | Loss |
|---|---|
| Dry group | 4.6 |
| Wet group | 2.1 |

Figure 1. Loss at three waves.

$$ a > b $$

## References

Archer, B. (2019). Wells. *Water Notes*, 2, 1-9.
"""


def cues(before, after, code):
    return [c for c in arc.compare(before, after)["cues"] if c["code"] == code]


def test_changed_table_value_points_to_the_sentence_that_keeps_the_old_one():
    result = arc.compare(PAPER, PAPER.replace("| 4.6 |", "| 4.4 |"))
    assert result["status"] == "CHECK_LOCATIONS"
    (cue,) = [c for c in result["cues"] if c["code"] == "COHER012"]
    assert cue["at"]["section"] == "Table 1" and "4.4" in cue["message"] and "P1 s2 (4.6)" in cue["message"]


def test_changed_text_value_points_to_the_table_that_keeps_the_old_one():
    found = cues(PAPER, PAPER.replace("was 4.6 points", "was 4.4 points"), "COHER003")
    assert any(c["at"]["section"] == "Table 1" for c in found)


@pytest.mark.parametrize("old, new, kind", [
    ("at three waves", "at two waves", "figure captions"),
    ("a > b", "a < b", "displayed equations"),
    ("(2019). Wells", "(2020). Wells", "references"),
])
def test_text_outside_the_sentences_is_never_called_unchanged(old, new, kind):
    result = arc.compare(PAPER, PAPER.replace(old, new))
    assert result["status"] == "CHECK_LOCATIONS"
    assert any(c["code"] == "COHER013" and kind in c["message"] for c in result["cues"])


def test_identical_and_reordered_tables():
    assert arc.compare(PAPER, PAPER)["status"] == "NO_CHANGE"
    second = "Table 2. Wells by group.\n\n| Group | Wells |\n|---|---|\n| Dry group | 14 |\n"
    assert not cues(PAPER + "\n## A\n\n" + second, PAPER.replace("## 1 Results", "## 1 Results\n\n" + second), "COHER012")


def test_removed_column_and_unrelated_kept_label():
    after = PAPER.replace("| Wet group | 2.1 |\n", "")
    (cue,) = cues(PAPER.replace("dry group.", "Dry group."), after.replace("dry group.", "Dry group."), "COHER012")
    assert "Wet group" in cue["message"] and "Dry group" not in cue["message"]


def test_rename_reaches_tables():
    before = ("# P\n\nTenants joined Self-Guided in May. The Self-Guided group had 206 tenants.\n\n"
              "Table 1. Tenants.\n\n| Group | n |\n|---|---|\n| Self-Guided | 206 |\n")
    after = before.replace("joined Self-Guided", "joined Guide-Only").replace("The Self-Guided", "The Guide-Only")
    (cue,) = cues(before, after, "COHER010")
    assert "Table 1" in cue["message"]


def test_bracketed_expansion_is_a_definition_in_both_languages():
    zh = "本研究以水位降幅（drawdown, DD）表示變化。\n\n模型以 DD 為應變數。\n"
    assert cues(zh, zh.replace("drawdown, DD", "water-level decline, WLD"), "COHER004")
    en = "We use the seasonal fall (drawdown, DD) here.\n\nThe model predicts DD.\n"
    assert cues(en, en.replace(" (drawdown, DD)", ""), "COHER004")


QUESTIONS = """# 題

## 1 引言

本研究回答三個研究問題：

- 研究問題一（RQ1）：降幅多大？
- 研究問題二（RQ2）：位置是否有影響？
- 研究問題三（RQ3）：多久恢復？

## 2 結果

研究問題三的答案取決於位置。
"""


def test_dropped_question_leaves_a_wrong_count_and_label():
    after = QUESTIONS.replace("- 研究問題二（RQ2）：位置是否有影響？\n", "").replace("研究問題三（RQ3）", "研究問題二（RQ2）")
    assert not cues(QUESTIONS, QUESTIONS.replace("降幅多大", "降幅有多大"), "COHER005")
    assert cues(QUESTIONS, after, "COHER005") and cues(QUESTIONS, after, "COHER009")
    assert {"COHER005", "COHER009"} <= {c["code"] for c in arc.outline(after)["cues"]}


def test_question_label_in_a_heading_counts_as_answered():
    text = "# P\n\n## 1 Introduction\n\nRQ1 asks about belonging. RQ2 asks about trust.\n\n## 2 Belonging\n\nRQ1 has a clear answer.\n\n## 3 Trust (RQ2)\n\nTrust did not differ.\n"
    assert not [c for c in arc.outline(text)["cues"] if c["code"] == "COHER009"]
    assert [c for c in arc.outline(text.replace(" (RQ2)", ""))["cues"] if c["code"] == "COHER009"]


def test_changed_period_and_two_digit_values():
    before = "資料涵蓋 2012 至 2021 年。平均需要 72 天恢復。\n\n各井在十年間重複觀測。\n\n水位平均需要 72 天恢復，共 72 口井。\n"
    after = before.replace("2012 至 2021 年。平均需要 72 天", "2013 至 2021 年。平均需要 75 天", 1)
    found = [c["at"]["search"] for c in cues(before, after, "COHER003")]
    assert any("十年間" in s for s in found) and any("共 72 口" in s for s in found)
    assert not cues("共有 72 天資料。\n\n研究區有 72 口井。\n", "共有 75 天資料。\n\n研究區有 72 口井。\n", "COHER003")


def test_drafting_the_next_section_is_quiet():
    before = "# P\n\n## 1 Introduction\n\nSection 2 describes the wells. Section 3 reports losses. Section 4 discusses them.\n\n## 2 Data\n\nWe used wells.\n"
    after = before + "\n## 3 Results\n\nLosses were small.\n"
    assert not cues(before, after, "COHER011")
    assert len([c for c in arc.outline(before)["cues"] if c["code"] == "COHER006"]) == 1


@pytest.mark.parametrize("old, new", [("近渠組的降幅較大。", "近渠組的降幅較小。"), ("近渠組恢復較快。", "近渠組恢復較慢。"),
                                      ("Recovery was faster near the canal.", "Recovery was slower near the canal.")])
def test_reversed_comparison_is_a_direction_change(old, new):
    assert "EPIST004" in {f["code"] for f in compare_epistemic_stance(old, new)["findings"]}


def test_chinese_caption_forms():
    assert _missing_display_captions("如表2所示。\n\n表2 各組平均降幅（公尺）\n") == []
    assert _missing_display_captions("見圖1。\n\n圖1 恢復日數。長條為標準誤。\n") == []
    assert _missing_display_captions("表2 列出各組的平均降幅。\n") == ["table 2"]
    assert _missing_display_captions("這些樣本代表 3 個地區，地圖 2 處有誤，發表 2 篇。\n") == []


def test_duplicate_chinese_captions(tmp_path):
    paper = tmp_path / "p.md"
    paper.write_text("表1 各組樣本數\n\n表1 列出樣本數。\n\n表1 各組降幅\n", encoding="utf-8")
    assert len(acl.check_caption_duplicates_and_order(acl.extract_caption_occurrences(paper))) == 1


def test_long_chinese_abstract_is_a_hint(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("水位下降。" * 200, encoding="utf-8")
    (finding,) = acl.check_abstract(path)
    assert finding["severity"] == "diagnostic" and finding["character_count"] == 800


# --- LaTeX projects

@pytest.fixture
def project(tmp_path):
    (tmp_path / "sections").mkdir()
    (tmp_path / "main.tex").write_text(
        "\\documentclass{article}\n\\newcommand{\\method}{HaltRank}\n\\newcommand{\\speedup}{2.4}\n\\begin{document}\n"
        "\\begin{abstract}\n\\input{sections/abstract}\n\\end{abstract}\n\\input{sections/results}\n\\bibliography{refs}\n\\end{document}\n",
        encoding="utf-8")
    (tmp_path / "sections" / "abstract.tex").write_text("\\method is \\speedup times faster than full scoring.\n", encoding="utf-8")
    (tmp_path / "sections" / "results.tex").write_text(
        "\\section{Results}\nThe rule saves time \\cite{a2020}.\nIt loses little quality.\n\n"
        "It costs \\$-40K a year.\n\nThe rule reads ten items.\nIt then stops.\n\n"
        "\\begin{equation}\ns > u\n\\end{equation}\n"
        "\\begin{table}\n\\caption{Quality of \\method{}.}\n\\begin{tabular}{l|c}\n\\hline\\hline\nName & Score \\\\\nFull & 0.579 \\\\\n\\end{tabular}\n\\end{table}\n",
        encoding="utf-8")
    (tmp_path / "refs.bib").write_text("@article{a2020, title={A}, author={A, B}, year={2020}}\n", encoding="utf-8")
    return tmp_path


def test_macros_keep_their_meaning(project):
    text = arc.read_manuscript(project / "main.tex")
    assert "HaltRank is 2.4 times faster" in text and "Quality of HaltRank" in text
    blocks, _, _ = bce.load_manuscript_blocks(project / "main.tex")
    assert any("HaltRank is 2.4 times faster" in b["text"] for b in blocks)
    assert expand_text_macros("\\newcommand{\\pair}[1]{(#1)} \\pair{x} \\renewcommand{\\thetable}{S1}") == (
        "\\newcommand{\\pair}[1]{(#1)} \\pair{x} \\renewcommand{\\thetable}{S1}")


@pytest.mark.parametrize("name, old, new, expected", [
    ("sections/results.tex", "0.579", "0.571", "0.571"), ("sections/results.tex", "s > u", "s < u", "s < u")])
def test_latex_tables_and_equations_are_compared(project, name, old, new, expected):
    before = arc.read_manuscript(project / "main.tex")
    path = project / name
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    result = arc.compare(before, arc.read_manuscript(project / "main.tex"))
    assert result["status"] == "CHECK_LOCATIONS" and any(expected in c["message"] for c in result["cues"])


def test_changed_macro_value_is_a_changed_sentence(project):
    before = arc.read_manuscript(project / "main.tex")
    path = project / "main.tex"
    path.write_text(path.read_text(encoding="utf-8").replace("{2.4}", "{2.1}"), encoding="utf-8")
    assert arc.compare(before, arc.read_manuscript(path))["changed_paragraphs"] == [1]


def test_included_files_get_every_check(project):
    report = run_manuscript_check(project / "main.tex")
    found = {(f["code"], Path(f["artifact"]).name) for f in report["blocking_findings"]}
    assert ("COMP004", "results.tex") in found and ("COMP007", "results.tex") in found
    assert acl.check_latex_citations([project / "main.tex"], [project / "refs.bib"]) == []
    assert "It loses little quality" in extract_text(project / "main.tex")
    (project / "sections" / "abstract.tex").write_text("word " * 300, encoding="utf-8")
    assert acl.check_abstract(project / "main.tex")[0]["code"] == "COMP002"


def write_back_text(path, old, new):
    return avp._apply_text_edits(ms_path=path, out_path=path.with_name("out.tex"), dry_run=False, replacements=[
        {"block_id": "P1", "old_text": old, "new_text": new, "before_sha256": ""}])


def test_write_back_accepts_one_sentence_per_line_and_escapes(project):
    path = project / "sections" / "results.tex"
    write_back_text(path, "The rule reads ten items. It then stops.", "The rule reads 10% of items and stops.")
    out = path.with_name("out.tex").read_text(encoding="utf-8")
    assert "The rule reads 10\\% of items and stops.\n" in out and "\\cite{a2020}" in out


def test_write_back_names_the_reason_when_it_refuses(project):
    with pytest.raises(avp.ApplyPassError, match="included file results.tex"):
        write_back_text(project / "main.tex", "The rule reads ten items. It then stops.", "New.")
    with pytest.raises(avp.ApplyPassError, match="LaTeX commands"):
        write_back_text(project / "sections" / "results.tex", "The rule saves time . It loses little quality.", "New.")


# --- Word write-back

BODY = ('<w:p><w:r><w:t xml:space="preserve">Tenants joined </w:t></w:r><w:r><w:rPr><w:i/></w:rPr><w:t>Peer Circle</w:t></w:r>'
        '<w:bookmarkStart w:id="4" w:name="_Ref1"/><w:r><w:t xml:space="preserve"> in </w:t></w:r><w:bookmarkEnd w:id="4"/>'
        '<w:r><w:t>May 2020.</w:t></w:r><w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:t>a</w:t></w:r></w:p>')


def rewrite(new, mode):
    root = ET.fromstring(f'<w:body xmlns:w="{W}">{BODY}</w:body>')
    para = root[0]
    old = "Tenants joined Peer Circle in May 2020.a"
    assert bce._extract_ooxml_text(para) == old
    plan = avp._plan_paragraph(para, old, new)
    avp._rewrite_paragraph(para, plan, docx_mode=mode, author="A", timestamp="2026-01-01T00:00:00Z", next_rev_id=9)
    return para, plan


def styled(para, tag, deleted=False):
    leaf = "delText" if deleted else "t"
    return "".join(t.text for r in para.iter(f"{{{W}}}r") if r.find(f"{{{W}}}rPr/{{{W}}}{tag}") is not None for t in r.iter(f"{{{W}}}{leaf}"))


@pytest.mark.parametrize("mode", ["clean-replace", "track-changes"])
def test_word_write_back_keeps_italics_superscripts_and_bookmarks(mode):
    new = "All tenants joined Peer Circle in June 2020.a"
    para, plan = rewrite(new, mode)
    assert bce._extract_ooxml_text(para) == new
    assert styled(para, "i") == "Peer Circle" and styled(para, "vertAlign") == "a" and not plan["lost_formatting"]
    assert [e.tag.split("}")[1] for e in para.iter() if "bookmark" in e.tag] == ["bookmarkStart", "bookmarkEnd"]


def test_word_tracked_deletion_keeps_its_look_so_rejecting_restores_it():
    para, plan = rewrite("Tenants joined the programme in May 2020.a", "track-changes")
    assert styled(para, "i", deleted=True) == "Peer Circle"
    rejected = "".join(t.text for t in para.iter() if t.tag in {f"{{{W}}}t", f"{{{W}}}delText"}
                       and not any(t in list(i.iter()) for i in para.iter(f"{{{W}}}ins")))
    assert rejected == "Tenants joined Peer Circle in May 2020.a"


def test_word_write_back_reports_formatting_it_could_not_keep():
    _, plan = rewrite("Everyone enrolled.", "clean-replace")
    assert "Peer Circle" in plan["lost_formatting"]


# --- everything else

def test_envelope_keeps_chinese_sign_rule_and_limits(tmp_path):
    paper = tmp_path / "p.md"
    paper.write_text("# 題\n\n## 1 引言\n\n研究問題一：降幅多大？\n\n## 2 方法\n\n本研究比較各年。水位降幅定義為一月水位減去五月水位，數值越大表示下降越多。\n\n"
                     "## 3 結果\n\n平均降幅為 1.82 公尺。\n\n## 4 討論\n\n停灌年只有三年，結果不宜推論到其他地區。\n", encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "build_context_envelope.py"), str(paper), "--target", "3"],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    methods = run.stdout.split("\n3. ")[1].split("\n4. ")[0]
    limits = run.stdout.split("\n6. ")[1].split("\n7. ")[0]
    assert "數值越大" in methods and "不宜推論" in limits


def test_reference_lists_and_empty_cells_are_not_style_problems():
    entry = "王小明（{}）。灌溉渠道滲漏與淺層地下水位變化之長期觀測研究。水利期刊，十二卷二期，頁一至二十。"
    refs = "## 參考文獻\n\n" + "\n\n".join(entry.format(2010 + n) for n in range(6))
    assert "PROSE026" not in {f["code"] for f in audit_text(refs, "a", {})}
    assert "PROSE007" not in {f["code"] for f in audit_text("| A | – |\n| B | 2 |\n", "a", {})}


def test_baseline_reread_list_is_printed(tmp_path):
    old, new = tmp_path / "old.md", tmp_path / "new.md"
    text = "# P\n\n## 1 A\n\nThe canal lost water in dry years.\n\n## 2 B\n\nThe canal lost water near the gate.\n"
    old.write_text(text, encoding="utf-8")
    new.write_text(text.replace("in dry years", "in most years"), encoding="utf-8")
    assert "Reread these unchanged sentences" in _format_human_summary(run_manuscript_check(new, baseline_path=old))


def test_word_files_are_read_by_the_wording_checks(tmp_path):
    path = tmp_path / "a.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>The canal may lose water.</w:t></w:r></w:p></w:body></w:document>')
    run = subprocess.run([sys.executable, str(SCRIPTS / "audit_epistemic_diff.py"), "--before-file", str(path), "--after", "The canal loses water.", "--json"],
                         capture_output=True, text=True, encoding="utf-8")
    assert "EPIST002" in {f["code"] for f in json.loads(run.stdout)["findings"]}
    run = subprocess.run([sys.executable, str(SCRIPTS / "audit_candidate_text.py"), str(path), "--no-state", "--json"],
                         capture_output=True, text=True, encoding="utf-8")
    assert json.loads(run.stdout)["status"] == "PASS"


def test_scoped_pass_warns_about_a_stronger_claim(tmp_path):
    paper = tmp_path / "p.md"
    paper.write_text("# P\n\n## 1 Discussion\n\nSeepage may explain the loss near the gate.\n", encoding="utf-8")
    reply = tmp_path / "r.json"
    status = {}
    for name, text in (("strong", "Seepage explains the loss near the gate."), ("same", "Seepage may explain the loss close to the gate.")):
        reply.write_text(json.dumps({"revised_target_prose": text, "declared_omitted_to_display": [],
                                     "cross_section_sync_alerts": [], "unverified_context_locks": []}), encoding="utf-8")
        run = subprocess.run([sys.executable, str(SCRIPTS / "run_scoped_manuscript_pass.py"), "--manuscript", str(paper), "--target", "P002",
                              "--backend", "envelope-only", "--workdir", str(tmp_path / name), "--verify-reply", str(reply)],
                             capture_output=True, text=True, encoding="utf-8")
        status[name] = re.search(r"\[(PASS\w*|FAIL)\].*findings=([^)]*)", run.stdout).groups()
    assert status["strong"][0] == "PASS_WITH_WARNINGS" and "EPIST002" in status["strong"][1]
    assert status["same"] == ("PASS", "none")


# --- review comments on 2.7.3

def test_one_character_rename_is_followed_on_either_side():
    before = "本研究以河道寬度分組。\n\n結果顯示的河道較窄。\n\n後續調查河道的淤積。\n"
    after = before.replace("以河道", "以水道").replace("的河道", "的水道")
    (cue,) = cues(before, after, "COHER010")
    assert "「河道」 became 「水道」" in cue["message"]


@pytest.mark.parametrize("draft", [
    "# Paper\n\nOur goal is to estimate streamflow.\n\n## Methods\n\nWe used gauges in the dry basin.\n",
    "# Paper\n\n## 1 Introduction\n\nWe therefore ask the following questions.\n\n- How large is the loss?\n\n- Where does it occur?\n\n## Methods\n\nWe used gauges in the dry basin.\n"])
def test_envelope_keeps_an_opening_goal_and_listed_questions(tmp_path, draft):
    paper = tmp_path / "p.md"
    paper.write_text(draft, encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "build_context_envelope.py"), str(paper), "--target", "Methods"],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    locks = [line for line in run.stdout.split("\n3. ")[0].splitlines() if "Locked RQ/Goal" in line]
    expected = ["Our goal is to estimate"] if "goal" in draft else ["How large is the loss?", "Where does it occur?"]
    assert all(any(sentence in line for line in locks) for sentence in expected)


def test_moved_full_stop_does_not_excuse_a_moved_only():
    from verify_delegate_numbers import verify_strict_preservation
    before = "We sampled in May. Only the treatment reduced flow in the dry season, and rainfall varied."
    after = "We sampled during May, and the treatment reduced flow only in the dry season. Rainfall varied."
    assert verify_strict_preservation(before, after)["status"] == "FAIL"
    kept = "We sampled during May, and only the treatment reduced flow in the dry season. Rainfall varied."
    assert verify_strict_preservation(before, kept)["status"] == "PASS"


# --- review comments on 2.8.0

def test_macros_follow_document_order():
    text = expand_text_macros("\\newcommand{\\size}{100}First: \\size. \\renewcommand{\\size}{200}Second: \\size. \\providecommand{\\size}{300}Third: \\size.")
    assert text == "First: 100. Second: 200. Third: 200."
    assert "2x" not in expand_text_macros("\\newcommand{\\x}{2x}\\renewcommand{\\x}[1]{#1} \\def\\x{a#1b} \\x")


def test_write_back_never_edits_a_shared_macro(tmp_path):
    path = tmp_path / "p.tex"
    source = "\\newcommand{\\finding}{The rule saves time.}\n\\begin{document}\n\\finding\n\n\\finding\n\\end{document}\n"
    path.write_text(source, encoding="utf-8")
    with pytest.raises(avp.ApplyPassError, match="finding"):
        write_back_text(path, "The rule saves time.", "The rule saves money.")
    assert not path.with_name("out.tex").exists()


@pytest.mark.parametrize("source, expected", [
    ("\\newcommand{\\n}{100}{\\renewcommand{\\n}{200}Pilot \\n.} Full \\n.", "{Pilot 200.} Full 100."),
    ("\\newcommand{\\n}{100}\\begin{quote}\\def\\n{200}\\n\\end{quote} \\n{} wells", "\\begin{quote}200\\end{quote} 100 wells"),
    ("\\newcommand{\\row}{A\\\\}\nResults remain. \\row", "\nResults remain. A\\\\"),
    ("\\newcommand{\\open}{A \\} never closed. Results remain.", "\\newcommand{\\open}{A \\} never closed. Results remain."),
    ("\\newcommand{\\a}{x \\b}\\newcommand{\\b}{y}\\textbf{\\a} \\alpha", "\\textbf{x y} \\alpha"),
    ("\\newcommand{\\a}{\\a}\\a", "\\a"),
])
def test_macro_scope_and_braces(source, expected):
    assert expand_text_macros(source) == expected


# --- 2.8.1

TEX = r"""\documentclass{article}
\begin{document}
\section{Results}
The effect holds when $n \geq 30$ wells are used.
\begin{longtable}{ll}
\caption{Loss by group (m).}\label{t}\\
\toprule
Group & Test \\
\midrule
\endhead
Dry & $p \leq 0.05$ \\
Wet & 0.21 \\
\bottomrule
\end{longtable}
\begin{thebibliography}{9}
\bibitem{a} Archer, B. (2019). Wells. \emph{Water Notes}.
\end{thebibliography}
\end{document}
"""


@pytest.mark.parametrize("old, new, code", [
    ("p \\leq 0.05", "p \\geq 0.05", "COHER012"), ("& 0.21", "& 0.24", "COHER012"), ("group (m)", "group (cm)", "COHER012"),
    ("(2019). Wells", "(2020). Wells", "COHER013"), ("{a} Archer", "{a2} Archer", "COHER013"), ("n \\geq 30", "n \\leq 30", None)])
def test_latex_edits_that_used_to_vanish(tmp_path, old, new, code):
    before, after = tmp_path / "a.tex", tmp_path / "b.tex"
    before.write_text(TEX, encoding="utf-8")
    after.write_text(TEX.replace(old, new), encoding="utf-8")
    result = arc.compare(arc.read_manuscript(before), arc.read_manuscript(after))
    assert result["status"] in {"CHECK_LOCATIONS", "REREAD_REQUIRED"}
    assert code in {c["code"] for c in result["cues"]} if code else result["changed_paragraphs"] == [1]
    assert arc.tables_of(arc.read_manuscript(before))[0]["grid"] == [["Group", "Test"], ["Dry", "p ≤ 0.05"], ["Wet", "0.21"]]


def test_stale_number_under_a_unit_header():
    text = "# P\n\nRecovery took 72 days.\n\nTable 1. Recovery.\n\n| Group | {} |\n|---|---|\n| Dry | 72 |\n"
    days, wells = text.format("Days"), text.format("Wells")
    assert [c["at"]["section"] for c in cues(days, days.replace("72 days", "75 days"), "COHER003")] == ["Table 1"]
    assert not cues(wells, wells.replace("72 days", "75 days"), "COHER003")
    for head, row, found in (("Days | Wells", "75 | 72", False), ("Weekdays | Wells", "72 | 4", False), ("Wells | Days", "4 | 72", True),
                              ("Wells | Recovery", "4 | 72 days", True), ("Wells | Days", "4 | 72 ± 5", True), ("Wells | Days", "4 | 72.5", False),
                              ("Wells | Recovery", "72 | 4 days", False), ("Wells | Recovery", "4 | -72 days", False),
                              ("Wells | Recovery", "4 | −72 days", False), ("Wells | Days", "4 | -72", False), ("Wells | Recovery", "4 | 60-72 days", True)):
        wide = f"# P\n\nRecovery took 72 days.\n\nTable 1. Recovery.\n\n| Group | {head} |\n|---|---|---|\n| Dry | {row} |\n"
        assert bool(cues(wide, wide.replace("72 days", "75 days", 1), "COHER003")) is found, (head, row)


@pytest.mark.parametrize("opening", ["longtable}{ll}", "tabular}{ll}", "tabular}[t]{ll}", "tabularx}{\\textwidth}{lX}", "tabular*}{5cm}[t]{ll}"])
def test_braced_first_cell_is_kept(opening):
    name = opening.split("}")[0]
    grid = arc._latex_grid(f"\\begin{{{opening}{{\\bfseries Dry}} & 72 \\\\ \\end{{{name}}}", 1)
    assert "| Dry | 72 |" in grid


def test_native_word_equations_are_compared(tmp_path):
    texts = []
    for sign in "><":
        path = tmp_path / "e.docx"
        math = f'<m:oMath><m:r><m:t>a{"&gt;" if sign == ">" else "&lt;"}b</m:t></m:r></m:oMath>'
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", f'<w:document xmlns:w="{W}" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><w:body>'
                       f'<w:p><w:r><w:t>The rule is simple.</w:t></w:r></w:p><w:p>{math}</w:p></w:body></w:document>')
        texts.append(arc.read_manuscript(path))
    assert "COHER013" in {c["code"] for c in arc.compare(*texts)["cues"]}


def test_word_formula_with_subscripts_is_untouched():
    para = ET.fromstring(f'<w:p xmlns:w="{W}"><w:r><w:t xml:space="preserve">The H</w:t></w:r><w:r><w:rPr><w:vertAlign w:val="subscript"/></w:rPr>'
                         '<w:t>2</w:t></w:r><w:r><w:t>O level fell.</w:t></w:r></w:p>')
    plan = avp._plan_paragraph(para, "The H2O level fell.", "The H2O level rose.")
    assert [(k, t) for k, t, _, _ in plan["segments"] if k != "keep"] == [("delete", "fell"), ("insert", "rose")]


def test_same_paragraph_in_two_files_is_refused(project):
    main = project / "main.tex"
    part = next(project.rglob("results.tex"))
    main.write_text(main.read_text(encoding="utf-8").replace("\\bibliography", "The rule reads\nten items. It then stops.\n\n\\bibliography"), encoding="utf-8")
    with pytest.raises(avp.ApplyPassError, match="results.tex"):
        write_back_text(main, "The rule reads ten items. It then stops.", "New.")
    part.write_text("% The rule reads ten items. It then stops.\n", encoding="utf-8")   # a commented copy is not live
    write_back_text(main, "The rule reads ten items. It then stops.", "New.")


@pytest.mark.parametrize("italic_first", [False, True])
def test_same_formula_with_two_looks_is_untouched(italic_first):
    sub = '<w:r><w:t>H</w:t></w:r><w:r><w:rPr><w:vertAlign w:val="subscript"/></w:rPr><w:t>2</w:t></w:r><w:r><w:t>O</w:t></w:r>'
    whole = '<w:r><w:rPr><w:i/></w:rPr><w:t>H2O</w:t></w:r>'
    first, second = (whole, sub) if italic_first else (sub, whole)
    para = ET.fromstring(f'<w:p xmlns:w="{W}">{first}<w:r><w:t xml:space="preserve"> and </w:t></w:r>{second}'
                         '<w:r><w:t xml:space="preserve"> fell.</w:t></w:r></w:p>')
    plan = avp._plan_paragraph(para, "H2O and H2O fell.", "H2O and H2O rose.")
    assert [(k, t) for k, t, _, _ in plan["segments"] if k != "keep"] == [("delete", "fell"), ("insert", "rose")]


def test_moved_words_take_their_look_along():
    para = ET.fromstring(f'<w:p xmlns:w="{W}"><w:r><w:t>H</w:t></w:r><w:r><w:rPr><w:vertAlign w:val="subscript"/></w:rPr><w:t>2</w:t></w:r>'
                         '<w:r><w:t xml:space="preserve">O was measured in the morning.</w:t></w:r></w:p>')
    plan = avp._plan_paragraph(para, "H2O was measured in the morning.", "The experiment measured H2O.")
    looks = {t: f for k, t, f, _ in plan["segments"] if k != "delete"}
    assert looks["2"] == 1 and set(looks.values()) == {0, 1}
    assert "".join(t for k, t, _, _ in plan["segments"] if k != "delete") == "The experiment measured H2O."
    assert not plan["lost_formatting"]
