"""Revision-coherence cues, structure outline, and field-adaptable figure templates."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "academic-writing-skills"
sys.path.insert(0, str(SKILL / "scripts"))

import audit_figure_style as afs  # noqa: E402
import audit_revision_coherence as arc  # noqa: E402
from manuscript_check import run_manuscript_check  # noqa: E402

CASES = json.loads((ROOT / "evals" / "revision_coherence_cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_revision_cases(case):
    result = arc.compare(case["before"], case["after"])
    codes = {cue["code"] for cue in result["cues"]}
    assert result["language"] == case["language"]
    if case["expect"]:
        assert set(case["expect"]) <= codes
        assert result["status"] == "CHECK_LOCATIONS"
    else:
        assert not codes
        assert result["status"] == "REREAD_REQUIRED"   # quiet cues never read as a pass
    assert "Pattern cues miss most changes of meaning" in result["scope"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_unchanged_text_gives_no_revision_cue(case):
    result = arc.compare(case["before"], case["before"])
    assert (result["status"], result["cues"], result["reread"]) == ("NO_CHANGE", [], [])


def test_reread_list_finds_dependents_that_no_pattern_matches():
    """A dropped condition and a removed exception match no cue; the dependents must still be listed."""
    before = ("# Methods\n\nWe sampled springs after three dry days.\n\n# Results\n\nWells 3 and 7 were exceptions.\n\n"
              "# Discussion\n\nThe above cases need a separate reading.\n\nNo dry period was missed at the springs.")
    after = before.replace(" after three dry days", " monthly").replace("Wells 3 and 7 were exceptions.", "Levels rose.")
    result = arc.compare(before, after)
    assert result["cues"] == [] and result["status"] == "REREAD_REQUIRED"
    listed = {at["search"] for group in result["reread"] for at in group["reread"]}
    assert listed == {"The above cases need a separate reading.", "No dry period was missed at the springs."}


def test_unsupported_language_is_reported():
    german = next(c for c in CASES if c["id"] == "RC-DE-01")
    assert arc.outline(german["after"])["language_support"] == "language-neutral checks only"
    assert arc.language_of("このモデルは検証期間において良好な性能を示した。") == "other"


def test_outline_reports_sections_and_unanswered_question():
    text = ("# 1 Introduction\n\nRQ1 asks about peaks. RQ2 asks about low flow.\n\n# 2 Results\n\n"
            "Peaks are underestimated, which answers RQ1. Timing is right.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
            "# References\n\nSmith (2020). Section 9.")
    result = arc.outline(text)
    assert [s["heading"] for s in result["sections"]] == ["1 Introduction", "2 Results"]
    assert abs(sum(s["share"] for s in result["sections"]) - 1) < 0.01
    assert [c["code"] for c in result["cues"]] == ["COHER009"]
    assert "RQ2" in result["cues"][0]["message"]


def _docx(path: Path, paragraphs: list[str]) -> Path:
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", f"<w:document {w}><w:body>{''.join(paragraphs)}</w:body></w:document>")
    return path


def test_docx_uses_effective_revised_text(tmp_path):
    path = _docx(tmp_path / "m.docx", [
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Results</w:t></w:r></w:p>',
        '<w:p><w:r><w:t xml:space="preserve">Error is </w:t></w:r><w:del><w:r><w:delText>5</w:delText></w:r></w:del>'
        '<w:ins><w:r><w:t>6 cm.</w:t></w:r></w:ins></w:p>'])
    assert arc.read_manuscript(path) == "# Results\n\nError is 6 cm."


def test_tex_keeps_headings_and_drops_displays(tmp_path):
    path = tmp_path / "m.tex"
    path.write_text("\\documentclass{article}\n\\begin{document}\n\\section{Method}\nWe route tokens. % note\n"
                    "\\begin{table}\\caption{Third, hidden}\\end{table}\n\\subsection{Loss}\nThe loss is low.\n\\end{document}",
                    encoding="utf-8")
    rows = arc.paragraphs_of(arc.read_manuscript(path))
    assert [r["heading"] for r in rows if not r["text"]] == ["Method", "Loss"]
    assert [r["text"] for r in rows if r["text"]] == ["We route tokens.", "The loss is low."]


def test_manuscript_check_baseline_is_diagnostic_only(tmp_path):
    case = CASES[0]
    before, after = tmp_path / "before.md", tmp_path / "after.md"
    before.write_text(case["before"], encoding="utf-8")
    after.write_text(case["after"], encoding="utf-8")
    report = run_manuscript_check(after, baseline_path=before)
    assert "revision_coherence" in report["checks_run"]
    assert any(d["code"] == "COHER001" for d in report["diagnostic_findings"])
    assert not any(str(d["code"]).startswith("COHER") for d in report["blocking_findings"])
    assert run_manuscript_check(after, baseline_path=tmp_path / "missing.md")["status"] == "ERROR"


def test_cli_reports_missing_file():
    done = subprocess.run([sys.executable, str(SKILL / "scripts" / "audit_revision_coherence.py"), "compare", "no.md", "no2.md"],
                          capture_output=True, text=True)
    assert done.returncode == 2 and json.loads(done.stdout)["status"] == "ERROR"


# ---- figure templates ----

@pytest.fixture(scope="module")
def kit():
    pytest.importorskip("matplotlib")
    sys.path.insert(0, str(SKILL / "assets"))
    import figure_kit
    return figure_kit


@pytest.mark.parametrize("name", ["general", "cs", "water"])
def test_field_specs_render_at_printed_size(kit, tmp_path, name):
    spec_path = SKILL / "assets" / "figure_specs" / f"{name}.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    assert spec["data_status"] == "illustrative"
    paths = kit.run(spec_path, tmp_path)
    captions = (tmp_path / "captions.md").read_text(encoding="utf-8")
    assert captions.count("[EXAMPLE DATA, REPLACE BEFORE USE]") == len(spec["figures"])
    for figure in spec["figures"]:
        if figure.get("kind") == "table":
            assert "\\toprule" in (tmp_path / f"{figure['id']}.tex").read_text(encoding="utf-8")
            continue
        width = kit.WIDTHS.get(figure["width"], figure["width"])
        assert afs.lint_pdf_file(tmp_path / f"{figure['id']}.pdf", placed_width_in=width) == []
        assert (tmp_path / f"{figure['id']}.png").is_file()
    assert paths[-1].name == "captions.md"


def _spec(tmp_path, figure, **extra):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"data_status": "real", "figures": [figure], **extra}), encoding="utf-8")
    return path


LINES = {"id": "f", "kind": "lines", "x": [1, 2, 3], "xlabel": "x", "ylabel": "y"}


@pytest.mark.parametrize(("figure", "message"), [
    ({**LINES, "series": [{"name": "a", "y": [1, 2]}]}, "same length"),
    ({**LINES, "series": [{"name": "a", "y": [1, 2, 3], "low": [2, 2, 2], "high": [4, 4, 4]}]}, "low <= value <= high"),
    ({**LINES, "series": [{"name": "a", "y": [1, 2, 9]}], "ylim": [0, 5]}, "outside the axis range"),
    ({**LINES, "serie": []}, "missing"),
    ({**LINES, "series": [{"name": "a", "y": [1, 2, 3]}], "colour": "red"}, "unknown"),
    ({"id": "f", "kind": "diagram", "rows": [{"steps": ["Incomprehensibilities" * 3, "b"]}]}, "wider than its box"),
])
def test_bad_specs_are_refused_with_a_reason(kit, tmp_path, figure, message):
    with pytest.raises(kit.SpecError, match=message):
        kit.run(_spec(tmp_path, figure), tmp_path / "out")


def test_csv_columns_and_real_data_caption(kit, tmp_path):
    (tmp_path / "d.csv").write_text("t,v\n1,0.2\n2,0.4\n3,0.3\n", encoding="utf-8")
    figure = {**LINES, "x": {"csv": "d.csv", "column": "t"}, "series": [{"name": "a", "y": {"csv": "d.csv", "column": "v"}}],
              "caption": "C."}
    kit.run(_spec(tmp_path, figure), tmp_path)
    assert "EXAMPLE" not in (tmp_path / "captions.md").read_text(encoding="utf-8")


def test_table_bolds_ties_and_escapes_latex(kit, tmp_path):
    figure = {"id": "t", "kind": "table", "columns": ["A & B", "Err (%)"], "rows": [["x_1", "-2.0"], ["y", "-2.0"], ["z", "1.5"]],
              "best": {"Err (%)": "low"}}
    kit.run(_spec(tmp_path, figure), tmp_path)
    tex = (tmp_path / "t.tex").read_text(encoding="utf-8")
    assert r"A \& B" in tex and r"x\_1" in tex and tex.count(r"\textbf{$-$2.0}") == 2


def test_placed_width_judges_printed_size(kit, tmp_path):
    pytest.importorskip("pymupdf")
    kit.run(_spec(tmp_path, {**LINES, "width": 6.9, "series": [{"name": "a", "y": [1, 2, 3]}]}), tmp_path)
    pdf = tmp_path / "f.pdf"
    assert afs.lint_pdf_file(pdf, placed_width_in=6.9) == []
    assert any(f["code"] == "FIG008" for f in afs.lint_pdf_file(pdf, placed_width_in=3.35))
