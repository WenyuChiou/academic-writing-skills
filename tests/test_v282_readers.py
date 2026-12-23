"""The readers a text is written for reach the guides and the delegated pass."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/academic-writing-skills/scripts"))
import build_context_envelope as bce  # noqa: E402
import run_scoped_manuscript_pass as rsp  # noqa: E402

DRAFT = "# Paper\n\n## Introduction\n\nWe ask whether reminders help.\n\n## Results\n\nThe rate fell from 18% to 12%.\n"


@pytest.fixture
def draft(tmp_path):
    path = tmp_path / "p.md"
    path.write_text(DRAFT, encoding="utf-8")
    return path


def envelope(capsys, *args):
    code = bce.main([str(args[0]), "--target", "Results", "--json", *map(str, args[1:])])
    assert code == 0
    return json.loads(capsys.readouterr().out)


def test_readers_reach_the_other_model(draft, capsys):
    plain = envelope(capsys, draft)
    told = envelope(capsys, draft, "--readers", "Statisticians;\n they do not know clinics")
    assert "Readers:" not in plain["envelope"] and plain["meta"]["readers"] is None
    assert "Readers: Statisticians; they do not know clinics (" in told["envelope"]
    assert plain["meta"]["envelope_inputs_sha256"] != told["meta"]["envelope_inputs_sha256"]


def test_readers_come_from_the_project_state(draft, tmp_path, capsys):
    state = tmp_path / "manuscript_state.json"
    state.write_text(json.dumps({"audience": {"primary": "cross_field", "secondary": None, "knows": ["trials"], "does_not_know": ["clinic booking"]}}), encoding="utf-8")
    assert envelope(capsys, draft, "--state", state)["meta"]["readers"] == "cross_field; know: trials; do not know: clinic booking"
    assert envelope(capsys, draft, "--state", state, "--readers", "Nurses")["meta"]["readers"] == "Nurses"
    state.write_text("{}", encoding="utf-8")
    assert envelope(capsys, draft, "--state", state)["meta"]["readers"] is None
    assert len(bce.readers_line("word " * 300, None)) == 400


@pytest.mark.parametrize("suffix", ["", "-zh-tw", "-zh-cn"])
def test_reader_guidance_covers_every_field(suffix):
    folder = ROOT / f"skills/academic-writing-skills{suffix}"
    guide = (folder / "references/audience-contract.md").read_text(encoding="utf-8")
    examples = [row for row in guide.splitlines() if row.startswith("|") and "18" in row]
    assert len(examples) == 3 and all(re.search(r"\b12\b", row) and "40" in row for row in examples)
    assert not re.search(r"hydrolog|computer science|水資源|水资源|電腦科學|计算机科学", guide, re.I)
    for name in ("outline-to-paragraph.md", "revising-across-requests.md", "field-writing-profiles.md"):
        assert "audience-contract.md" in (folder / "references" / name).read_text(encoding="utf-8"), name


def test_a_guess_is_marked(tmp_path):
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"audience": {"primary": "cross_field", "source": "inferred"}}), encoding="utf-8")
    assert bce.readers_line(None, state) == "inferred, not confirmed by the author; cross_field"
    state.write_text(json.dumps({"audience": {"primary": "cross_field", "source": "user"}}), encoding="utf-8")
    assert bce.readers_line(None, state) == "cross_field"


def test_reply_is_checked_against_its_own_readers(draft, tmp_path, capsys):
    base = ["--manuscript", str(draft), "--target", "Results", "--workdir", str(tmp_path / "w")]
    assert rsp.main([*base, "--readers", "Nurses"]) == 0
    reply = tmp_path / "reply.json"
    reply.write_text(json.dumps({"revised_target_prose": "The rate decreased from 18% to 12%.", "declared_omitted_to_display": [],
                                 "cross_section_sync_alerts": [], "unverified_context_locks": []}), encoding="utf-8")
    for extra, matches in (([], True), (["--readers", "Nurses"], True), (["--readers", "Bankers"], False)):
        code = rsp.main([*base, "--verify-reply", str(reply), *extra])
        out = capsys.readouterr()
        assert (code == 0) is matches, (extra, out.out, out.err)
