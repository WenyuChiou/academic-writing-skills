"""Independent supplements and complete standalone captions have separate roles."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "academic-writing-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from manuscript_check import run_manuscript_check  # noqa: E402


@pytest.fixture
def manuscript(tmp_path):
    paper = tmp_path / "paper.md"
    paper.write_text("We counted seedlings.\n\nFigure 1. Seedlings by shade level.\n", encoding="utf-8")
    return paper


def test_index_is_not_a_complete_caption_file(manuscript, tmp_path):
    index = tmp_path / "index.txt"
    index.write_text("Table S1. Soil temperatures.\n", encoding="utf-8")
    report = run_manuscript_check(manuscript, supplements=[index])
    assert report["status"] == "PASS", report
    assert "supplement_text:index.txt" in report["checks_run"]
    # Existing callers still request a full caption comparison.
    comparison = run_manuscript_check(manuscript, companions=[index])
    assert {item["label"] for item in comparison["blocking_findings"]
            if item["code"] == "COMP003"} == {"Figure 1", "Table S1"}


def test_supplements_retain_formatting_and_true_companion_mismatches(manuscript, tmp_path):
    captions = tmp_path / "captions.md"
    captions.write_text("Figure 1. Seedlings by soil type.\n", encoding="utf-8")
    index = tmp_path / "index.txt"
    index.write_text("Table S1. Soil temperatures.\n", encoding="utf-8")
    first = tmp_path / "extract.md"
    first.write_text("Estimate 3.2[1, 5].", encoding="utf-8")
    second = tmp_path / "costs.tex"
    second.write_text(r"Change: \$-7.", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "manuscript_check.py"), str(manuscript),
         "--supplement", str(index), str(first), "--companion", str(captions),
         "--supplement", str(second), "--json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert "supplement_text:index.txt" in report["checks_run"]
    assert [(item["code"], Path(item["artifact"])) for item in report["blocking_findings"]] == [
        ("COMP003", captions), ("COMP004", first), ("COMP004", second),
    ]


@pytest.mark.parametrize("name,content", [
    ("missing.txt", None), ("unsupported.pdf", b"%PDF"), ("blank.md", b" \n"),
    ("broken.txt", b"\xff"), ("binary.txt", b"text\x00data"),
])
def test_invalid_supplement_fails_closed(manuscript, tmp_path, name, content):
    bad = tmp_path / name
    if content is not None:
        bad.write_bytes(content)
    report = run_manuscript_check(manuscript, supplements=[bad])
    assert report["status"] == "ERROR"
    assert name in report["error"]
    assert not report["checks_run"]


@pytest.mark.parametrize("role", ["manuscript", "companion", "supplement"])
def test_ambiguous_input_roles_fail_closed(manuscript, tmp_path, role):
    index = tmp_path / "index.txt"
    index.write_text("Table S1. Soil temperatures.", encoding="utf-8")
    supplements = [manuscript if role == "manuscript" else index]
    if role == "supplement":
        supplements.append(index)
    report = run_manuscript_check(
        manuscript, supplements=supplements, companions=[index] if role == "companion" else [],
    )
    assert report["status"] == "ERROR"
    assert supplements[0].name in report["error"]
    assert not report["checks_run"]


def test_supplement_cannot_also_be_included_in_tex_project(tmp_path):
    main = tmp_path / "paper.tex"
    main.write_text(r"We counted birds. \input{counts}", encoding="utf-8")
    part = tmp_path / "counts.tex"
    part.write_text("Estimate 1.2[1.0, 1.4].", encoding="utf-8")
    report = run_manuscript_check(main, supplements=[part])
    assert report["status"] == "ERROR"
    assert "counts.tex" in report["error"]
    assert not report["blocking_findings"]
