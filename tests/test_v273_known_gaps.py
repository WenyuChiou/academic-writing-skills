"""Gaps found while running the tools on a draft that held only an introduction."""

from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "academic-writing-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import audit_revision_coherence as arc  # noqa: E402

INTRO = """Streamflow forecasts guide reservoir releases during dry years. Smith et al. (2020) compared forecasts across twelve basins and found large differences.

It remains unclear how forecasts perform when gauges fail. We therefore ask two research questions.

**RQ1.** How closely do forecasts follow observed flow when gauges fail?

Our goal was to assess forecasts at gauges that failed during dry years.

This paper is organized as follows, and Section 2 describes the basins and the gauges that we used.
"""


@pytest.mark.parametrize("heading", ["# Paper\n\n## 1. Introduction\n\n", "# Paper\n\n", ""])
def test_envelope_locks_the_questions_and_not_the_literature(tmp_path, heading):
    paper = tmp_path / "paper.md"
    paper.write_text(heading + INTRO, encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "build_context_envelope.py"), str(paper), "--target", "P003", "--mode", "revise"],
                         capture_output=True, text=True, encoding="utf-8")
    locked = [line for line in run.stdout.splitlines() if "Locked RQ/Goal:" in line]
    assert len(locked) == 3, run.stdout[:1500] + run.stderr
    assert not any("Smith" in line or "organized" in line for line in locked)


def test_state_audit_names_the_right_script_for_a_manuscript(tmp_path):
    paper = tmp_path / "paper.md"
    paper.write_text(INTRO, encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPTS / "audit_prose_patterns.py"), str(paper)],
                         capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 1
    assert "manuscript_check.py" in run.stdout and "Expecting value" not in run.stdout


ZH = ("本研究比較淹水風險與保險購買的關係。\n\n居民對淹水風險的認知影響購買意願。因此我們訪問了三個社區的住戶。\n\n"
      "結果顯示，淹水風險較高的社區購買率較高。\n\n討論指出，淹水風險的溝通仍然不足。\n")


def test_chinese_term_renamed_in_some_sentences_is_reported():
    after = ZH.replace("比較淹水風險", "比較洪災風險").replace("對淹水風險", "對洪災風險")
    cues = [c for c in arc.compare(ZH, after)["cues"] if c["code"] == "COHER010"]
    assert len(cues) == 1
    assert "淹水" in cues[0]["message"] and "洪災" in cues[0]["message"] and "2 other sentence(s)" in cues[0]["message"]


@pytest.mark.parametrize("after", [
    ZH.replace("淹水", "洪災"),                                   # renamed everywhere
    ZH.replace("比較淹水風險", "比較洪災風險"),                    # one sentence only: may be deliberate
    ZH.replace("結果顯示", "結果指出").replace("因此我們", "所以我們"),
])
def test_chinese_rename_cue_stays_quiet(after):
    assert not [c for c in arc.compare(ZH, after)["cues"] if c["code"] == "COHER010"]
