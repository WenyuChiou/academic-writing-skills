"""Focused tests for v2.10.0 exemplar style calibration and active reader guidance."""

from __future__ import annotations

import builtins
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "skills" / "academic-writing-skills"
SCRIPTS = CORE / "scripts"
sys.path.insert(0, str(SCRIPTS))
import audit_manuscript_state as ams  # noqa: E402
import build_context_envelope as bce  # noqa: E402
import run_scoped_manuscript_pass as rsp  # noqa: E402

LOCALE_CHECK_SPEC = importlib.util.spec_from_file_location(
    "locale_check_v2100", ROOT / "scripts" / "check_localizations.py"
)
assert LOCALE_CHECK_SPEC is not None and LOCALE_CHECK_SPEC.loader is not None
locale_check = importlib.util.module_from_spec(LOCALE_CHECK_SPEC)
LOCALE_CHECK_SPEC.loader.exec_module(locale_check)

DRAFT = (
    "# Study Title\n\n"
    "## Abstract\n\nWe test a model across two waves.\n\n"
    "## 1. Introduction\n\nPrior work leaves open transfer limits. RQ1: Does transfer hold?\n\n"
    "## 2. Methods\n\nBootstrap uses 2,000 resamples.\n\n"
    "## 3. Results\n\nMean error fell from 0.18 to 0.12.\n"
)

SAMPLE_PROFILE = """\
schema_version: 1
target_venue: "Water Resources Research"
article_type: "Research Article"
venue_guide_checked:
  url: "https://example.org/author-guidelines"
  checked_date: "2026-12-29"
  overrides_exemplars: true
status: confirmed
discovery_mode: proactive_oa_search
exemplars:
  - title: "DO NOT LEAK EXEMPLAR TITLE PROSE"
    authors_short: "Smith et al."
    year: 2025
    venue: "Water Resources Research"
    doi_or_url: "https://doi.org/10.1029/example1"
    access: full_text_oa
    venue_match: exact
    why_selected: "Same venue and study design"
  - title: "ANOTHER SECRET TITLE SENTENCE"
    authors_short: "Lee et al."
    year: 2024
    venue: "Hydrology Adjacent"
    doi_or_url: "https://doi.org/10.1000/example2"
    access: abstract_only
    venue_match: adjacent
    why_selected: "Paywalled full text; abstract only"
style_bands:
  section_order: ["Abstract", "Introduction", "Methods", "Results", "Discussion"]
  heading_style: "numbered sentence case"
  intro_move_count: "4 moves"
  paragraph_words_range: "120-210"
  sentence_rhythm: "mean 18-24w; varied short pivots"
  citation_style_notes: "parenthetical author-year"
  voice_and_stance: "active first-person plural; hedged causal claims"
  figure_table_norms: "standalone captions with units"
  assumed_terms: ["watershed", "baseline"]
  onboarded_terms: ["bootstrap", "transfer error"]
forbidden_copy_terms:
  - "DISTINCTIVE PHRASE MUST NOT APPEAR"
  - "SECOND SIGNATURE CLAUSE"
"""


def _block_yaml_import(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "yaml", None)
    real_import = builtins.__import__

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "yaml" or name.startswith("yaml."):
            raise ImportError("blocked for stdlib fallback test")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", guarded_import)


def _configure_yaml_mode(monkeypatch: pytest.MonkeyPatch, block_yaml: bool) -> None:
    if block_yaml:
        _block_yaml_import(monkeypatch)
    else:
        pytest.importorskip("yaml")


def test_manuscript_state_template_audience_and_exemplar_fields(tmp_path: Path) -> None:
    base_bytes = (CORE / "assets" / "manuscript_state_template.json").read_bytes()
    for suffix in ("-zh-tw", "-zh-cn"):
        mirror = ROOT / f"skills/academic-writing-skills{suffix}/assets/manuscript_state_template.json"
        assert mirror.read_bytes() == base_bytes

    data = json.loads(base_bytes.decode("utf-8"))
    assert data["schema_version"] == "1.1"
    assert data["exemplar_style_profile"] is None
    assert set(data["audience"]) == {
        "primary",
        "secondary",
        "decision",
        "budget",
        "knows",
        "does_not_know",
        "likely_misreading",
        "source",
    }
    assert data["audience"]["primary"] is None
    assert data["audience"]["knows"] == []
    assert data["audience"]["does_not_know"] == []
    assert data["audience"]["source"] is None

    (tmp_path / "manuscript.docx").write_bytes(b"placeholder")
    findings = ams.audit(data, tmp_path)
    assert not any(item["blocker"] for item in findings), findings
    state_file = tmp_path / "manuscript_state.json"
    state_file.write_bytes(base_bytes)
    assert bce.readers_line(None, state_file) is None
    assert bce.onboarding_reminder_line(None, state_file) is None
    assert bce.exemplar_style_line(None, state_file) == (None, None)


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_exemplar_profile_loading_parity_and_bounded_injection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(DRAFT, encoding="utf-8")
    profile_dir = tmp_path / ".research"
    profile_dir.mkdir()
    profile = profile_dir / "exemplar_style_profile.yml"
    profile.write_text(SAMPLE_PROFILE, encoding="utf-8")
    state = tmp_path / "manuscript_state.json"
    state.write_text(
        json.dumps(
            {
                "audience": {
                    "primary": "cross_field",
                    "knows": ["surveys"],
                    "does_not_know": ["bootstrap CI", "transfer gap"],
                    "source": "user",
                },
                "exemplar_style_profile": ".research/exemplar_style_profile.yml",
            }
        ),
        encoding="utf-8",
    )

    code = bce.main([str(manuscript), "--target", "Results", "--state", str(state), "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    meta = payload["meta"]
    env = payload["envelope"]

    assert meta["within_budget"] is True
    assert meta["est_tokens"] <= 4500
    assert "EXEMPLAR STYLE: " in env
    assert len(meta["exemplar_style"]) <= 480
    assert "venue=Water Resources Research" in meta["exemplar_style"]
    assert "status=confirmed" in meta["exemplar_style"]
    assert "guide=2026-12-29/overrides=true" in meta["exemplar_style"]
    assert "abstract_only=1" in meta["exemplar_style"]
    assert "adjacent=1" in meta["exemplar_style"]
    assert "forbidden=2" in meta["exemplar_style"]
    assert "assumed=2" in meta["exemplar_style"]
    assert "onboarded=2" in meta["exemplar_style"]
    assert "para_w=120-210" in meta["exemplar_style"]
    # Anti-copy guard: raw exemplar titles and literal forbidden_copy_terms never leak into envelope.
    assert "DO NOT LEAK EXEMPLAR TITLE PROSE" not in env
    assert "ANOTHER SECRET TITLE SENTENCE" not in env
    assert "DISTINCTIVE PHRASE MUST NOT APPEAR" not in env
    assert "SECOND SIGNATURE CLAUSE" not in env

    assert "Onboarding reminder: " in env
    assert "bootstrap CI" in meta["onboarding_reminder"]
    assert "transfer gap" in meta["onboarding_reminder"]

    # Mutating profile changes exemplar_profile_sha256 and envelope_inputs_sha256.
    profile.write_text(SAMPLE_PROFILE.replace("120-210", "100-180"), encoding="utf-8")
    assert bce.main([str(manuscript), "--target", "Results", "--state", str(state), "--json"]) == 0
    updated = json.loads(capsys.readouterr().out)["meta"]
    assert updated["exemplar_profile_sha256"] != meta["exemplar_profile_sha256"]
    assert updated["envelope_inputs_sha256"] != meta["envelope_inputs_sha256"]

    # Explicit --readers suppresses stale state.audience onboarding reminder.
    assert (
        bce.main(
            [str(manuscript), "--target", "Results", "--state", str(state), "--readers", "Biologists", "--json"]
        )
        == 0
    )
    overridden = json.loads(capsys.readouterr().out)
    assert overridden["meta"]["onboarding_reminder"] is None
    assert "Onboarding reminder:" not in overridden["envelope"]


def test_exemplar_profile_cli_override_and_token_cap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(DRAFT, encoding="utf-8")
    huge_profile = tmp_path / "huge.yml"
    huge_profile.write_text(
        'schema_version: 1\n'
        f'target_venue: "{"V" * 300}"\n'
        f'article_type: "{"T" * 150}"\n'
        'status: inferred_unconfirmed\n'
        'style_bands:\n'
        f'  voice_and_stance: "{"prose " * 100}"\n'
        f'  sentence_rhythm: "{"rhythm " * 100}"\n'
        'forbidden_copy_terms: ["x", "y", "z"]\n',
        encoding="utf-8",
    )
    code = bce.main(
        [str(manuscript), "--target", "Results", "--exemplar-profile", str(huge_profile), "--json"]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["meta"]["exemplar_style"]) <= 480
    assert payload["meta"]["exemplar_style"].endswith("(official venue guide > exemplars; never copy prose/facts)")
    assert payload["meta"]["est_tokens"] <= 4500
    assert payload["meta"]["within_budget"] is True


def test_exemplar_profile_rejects_missing_traversal_bad_yaml_and_symlinks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(DRAFT, encoding="utf-8")

    # Missing explicit profile fails cleanly with exit code 2 and JSON ERROR.
    missing = tmp_path / "missing.yml"
    assert bce.main([str(manuscript), "--target", "Results", "--exemplar-profile", str(missing)]) == 2
    assert json.loads(capsys.readouterr().err)["status"] == "ERROR"

    # Traversal, absolute, and backslash paths in state fail closed.
    outside = tmp_path.parent / "outside_profile.yml"
    state_dir = tmp_path / "proj"
    state_dir.mkdir()
    for bad_path in ("../outside_profile.yml", str(outside), ".research\\profile.yml", "a/../../b.yml"):
        state = state_dir / "manuscript_state.json"
        state.write_text(json.dumps({"exemplar_style_profile": bad_path}), encoding="utf-8")
        assert bce.main([str(manuscript), "--target", "Results", "--state", str(state)]) == 2
        assert json.loads(capsys.readouterr().err)["status"] == "ERROR"

    # Explicit traversal fails closed.
    assert bce.main([str(manuscript), "--target", "Results", "--exemplar-profile", "../outside.yml"]) == 2
    assert json.loads(capsys.readouterr().err)["status"] == "ERROR"

    # Non-mapping YAML root and malformed YAML fail closed.
    non_map = tmp_path / "list.yml"
    non_map.write_text("- item1\n- item2\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"mapping|invalid top-level YAML entry"):
        bce.exemplar_style_line(non_map, None)

    pytest.importorskip("yaml")
    bad_yaml = tmp_path / "bad.yml"
    bad_yaml.write_text("target_venue: [unclosed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid exemplar profile YAML"):
        bce.exemplar_style_line(bad_yaml, None)

    # Oversized file (> 256 KiB) fails closed.
    oversized = tmp_path / "oversized.yml"
    oversized.write_text("target_venue: '" + ("a" * (260 * 1024)) + "'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="exceeds"):
        bce.exemplar_style_line(oversized, None)

    # Symlink / Windows reparse point rejection (simulated portably via lstat).
    real_prof = tmp_path / "linked.yml"
    real_prof.write_text(SAMPLE_PROFILE, encoding="utf-8")
    orig_lstat = Path.lstat
    for mode, attrs in ((stat.S_IFLNK, 0), (stat.S_IFREG, 0x400)):
        def fake_lstat(self: Path, *args, _m=mode, _a=attrs, **kwargs):
            if self == real_prof:
                return SimpleNamespace(st_mode=_m, st_file_attributes=_a, st_size=100)
            return orig_lstat(self, *args, **kwargs)

        monkeypatch.setattr(Path, "lstat", fake_lstat)
        with pytest.raises(ValueError, match="symlink or reparse point"):
            bce.exemplar_style_line(real_prof, None)


def test_skill_line_limits_anchors_and_routing_across_locales() -> None:
    en_guide = (CORE / "references" / "exemplar-style-calibration.md").read_text(encoding="utf-8")
    en_anchors = locale_check.anchors(en_guide)
    for skill_base in ("academic-writing-skills", "paper-review"):
        for suffix in ("", "-zh-tw", "-zh-cn"):
            skill_md = ROOT / "skills" / f"{skill_base}{suffix}" / "SKILL.md"
            lines = skill_md.read_text(encoding="utf-8").splitlines()
            assert len(lines) <= 205, f"{skill_md}: {len(lines)} lines"
            text = "\n".join(lines)
            if skill_base == "academic-writing-skills":
                assert "exemplar-style-calibration.md" in text
                assert "--exemplar-profile" in text
            else:
                assert "READER:" in text
                assert "exemplar_style_profile.yml" in text
                assert "does_not_know" in text

    for suffix in ("", "-zh-tw", "-zh-cn"):
        base = ROOT / "skills" / f"academic-writing-skills{suffix}" / "references"
        guide = (base / "exemplar-style-calibration.md").read_text(encoding="utf-8")
        if suffix:
            assert en_anchors <= locale_check.anchors(guide), suffix
        for term in (
            "OpenAlex",
            "arXiv",
            "Europe PMC",
            "PubMed",
            "bioRxiv/medRxiv",
            "Semantic Scholar",
            "forbidden_copy_terms",
            "abstract_only",
            "inferred_unconfirmed",
            "venue_match: adjacent",
            ".research/exemplar_style_profile.yml",
            "overrides_exemplars",
        ):
            assert term in guide, (suffix, term)

        audience = (base / "audience-contract.md").read_text(encoding="utf-8")
        assert "exemplar-style-calibration.md" in audience
        assert "style_bands.assumed_terms" in audience
        assert "does_not_know" in audience
        if suffix:
            assert "active-reader-guidance-across-sections" in locale_check.anchors(audience)

        overlay = (base / "overlay-contract.md").read_text(encoding="utf-8")
        assert "exemplar-style-calibration.md" in overlay
        assert ".research/exemplar_style_profile.yml" in overlay

    assert locale_check.check(ROOT)["status"] == "pass"


@pytest.mark.parametrize("block_yaml", [False, True], ids=["pyyaml", "stdlib_fallback"])
def test_indentless_yaml_sequences_and_malformed_stdlib_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    indentless = (
        "schema_version: 1\n"
        'target_venue: "Nature Water"\n'
        "status: confirmed\n"
        "exemplars:\n"
        '- title: "Indentless One"\n'
        "  access: full_text_oa\n"
        "  venue_match: exact\n"
        "style_bands:\n"
        "  assumed_terms:\n"
        "  - aquifer\n"
        "  - runoff\n"
        "  paragraph_words_range: 130-190\n"
        "forbidden_copy_terms:\n"
        '- "signature phrase"\n'
    )
    prof = tmp_path / "indentless.yml"
    prof.write_text(indentless, encoding="utf-8")
    summary, digest = bce.exemplar_style_line(prof, None)
    assert summary is not None and digest
    assert "venue=Nature Water" in summary
    assert "exemplars=1(full_text_oa=1)" in summary
    assert "assumed=2" in summary
    assert "forbidden=1" in summary
    assert "Indentless One" not in summary
    assert "signature phrase" not in summary

    if block_yaml:
        for bad in (
            "target_venue: [unclosed\n",
            'target_venue: "unclosed\n',
            "target_venue: 'unclosed\n",
            'target_venue: "ok" trailing\n',
            "target_venue: {a: 1}\n",
            'style_bands:\n  assumed_terms: ["ok", "unclosed]\n',
        ):
            bad_path = tmp_path / "bad_stdlib.yml"
            bad_path.write_text(bad, encoding="utf-8")
            with pytest.raises(ValueError):
                bce.exemplar_style_line(bad_path, None)

    # Apostrophes inside unquoted flow-list items and plain values ending in ']' stay valid.
    edge_prof = tmp_path / "edge_valid.yml"
    edge_prof.write_text(
        "schema_version: 1\n"
        'target_venue: "Journal of Stats"\n'
        "status: confirmed\n"
        "style_bands:\n"
        "  heading_style: numbered headings [1]\n"
        "  assumed_terms: [Cramér's V, don't split, 'it''s fine']\n",
        encoding="utf-8",
    )
    edge_summary, _ = bce.exemplar_style_line(edge_prof, None)
    assert edge_summary is not None
    assert "headings=numbered headings [1]" in edge_summary
    assert "assumed=3" in edge_summary


def test_spine_only_skips_missing_state_exemplar_and_invalid_state_json_returns_exit_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(DRAFT, encoding="utf-8")

    # Spine-only mode succeeds even if state points to a deleted exemplar file.
    state_missing_ex = tmp_path / "state_missing_ex.json"
    state_missing_ex.write_text(
        json.dumps({"exemplar_style_profile": ".research/deleted_profile.yml"}),
        encoding="utf-8",
    )
    code = bce.main([str(manuscript), "--state", str(state_missing_ex), "--json"])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["summary"]["status"] == "PASS"

    # Non-object JSON state returns JSON ERROR and exit code 2 (no AttributeError traceback).
    for raw_state in ("[]", "null"):
        bad_state = tmp_path / "bad_state.json"
        bad_state.write_text(raw_state, encoding="utf-8")
        assert bce.readers_line(None, bad_state) is None
        assert bce.onboarding_reminder_line(None, bad_state) is None
        rc = bce.main([str(manuscript), "--target", "Results", "--state", str(bad_state)])
        assert rc == 2
        assert json.loads(capsys.readouterr().err)["status"] == "ERROR"


def test_run_scoped_manuscript_pass_forwards_exemplar_and_detects_stale_reply(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(DRAFT, encoding="utf-8")
    prof_dir = tmp_path / ".research"
    prof_dir.mkdir()
    profile = prof_dir / "exemplar_style_profile.yml"
    profile.write_text(SAMPLE_PROFILE, encoding="utf-8")
    state = tmp_path / "manuscript_state.json"
    state.write_text(
        json.dumps(
            {
                "audience": {
                    "primary": "cross_field",
                    "does_not_know": ["bootstrap CI"],
                    "source": "user",
                },
                "exemplar_style_profile": ".research/exemplar_style_profile.yml",
            }
        ),
        encoding="utf-8",
    )
    workdir = tmp_path / "wd"
    base = [
        "--manuscript",
        str(manuscript),
        "--target",
        "Results",
        "--state",
        str(state),
        "--workdir",
        str(workdir),
    ]
    assert rsp.main([*base, "--backend", "envelope-only", "--json"]) == 0
    _ = capsys.readouterr()

    env_text = (workdir / "context_envelope.txt").read_text(encoding="utf-8")
    manifest = json.loads((workdir / "pass_manifest.json").read_text(encoding="utf-8"))
    assert "EXEMPLAR STYLE: " in env_text
    assert "Onboarding reminder: " in env_text
    assert manifest["exemplar_style"] and "venue=Water Resources Research" in manifest["exemplar_style"]
    assert manifest["exemplar_profile_sha256"]
    assert manifest["onboarding_reminder"] and "bootstrap CI" in manifest["onboarding_reminder"]

    reply = tmp_path / "reply.json"
    reply.write_text(
        json.dumps(
            {
                "revised_target_prose": "Mean error fell from 0.18 to 0.12.",
                "declared_omitted_to_display": [],
                "cross_section_sync_alerts": [],
                "unverified_context_locks": [],
            }
        ),
        encoding="utf-8",
    )
    # Matching profile passes verification; mutating profile invalidates the reply.
    assert rsp.main([*base, "--verify-reply", str(reply)]) == 0
    _ = capsys.readouterr()

    profile.write_text(SAMPLE_PROFILE.replace("120-210", "100-180"), encoding="utf-8")
    rc_stale = rsp.main([*base, "--verify-reply", str(reply)])
    _ = capsys.readouterr()
    assert rc_stale != 0

    # Explicit --exemplar-profile CLI flag is accepted and overrides state.
    override = tmp_path / "override.yml"
    override.write_text(SAMPLE_PROFILE.replace("Water Resources Research", "Override Venue"), encoding="utf-8")
    wd2 = tmp_path / "wd2"
    assert (
        rsp.main(
            [
                "--manuscript",
                str(manuscript),
                "--target",
                "Results",
                "--state",
                str(state),
                "--exemplar-profile",
                str(override),
                "--workdir",
                str(wd2),
                "--backend",
                "envelope-only",
                "--json",
            ]
        )
        == 0
    )
    _ = capsys.readouterr()
    m2 = json.loads((wd2 / "pass_manifest.json").read_text(encoding="utf-8"))
    assert "venue=Override Venue" in m2["exemplar_style"]
    assert m2["exemplar_profile_path"] == str(override.expanduser().absolute())

    # Offline --verify-reply without repeating --exemplar-profile restores selection from manifest
    # and still recomputes live profile content/SHA so mutations invalidate the reply.
    verify_omitted_base = [
        "--manuscript",
        str(manuscript),
        "--target",
        "Results",
        "--state",
        str(state),
        "--workdir",
        str(wd2),
        "--verify-reply",
        str(reply),
    ]
    assert rsp.main(verify_omitted_base) == 0
    _ = capsys.readouterr()

    override.write_text(
        SAMPLE_PROFILE.replace("Water Resources Research", "Override Venue").replace("120-210", "90-150"),
        encoding="utf-8",
    )
    assert rsp.main(verify_omitted_base) != 0
    _ = capsys.readouterr()


@pytest.mark.parametrize("block_yaml", [False, True])
def test_exemplar_yaml_apostrophe_with_trailing_comment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, block_yaml: bool
) -> None:
    _configure_yaml_mode(monkeypatch, block_yaml)
    assert bce._strip_yaml_comment("assumed_terms: [Cramér's V] # note") == "assumed_terms: [Cramér's V]"
    assert (
        bce._strip_yaml_comment("assumed_terms: ['a # 1', 'Cramér''s V'] # note")
        == "assumed_terms: ['a # 1', 'Cramér''s V']"
    )
    assert bce._strip_yaml_comment("voice_and_stance: author's tone # strip") == "voice_and_stance: author's tone"
    assert bce._strip_yaml_comment('voice_and_stance: 5" gauge # strip') == 'voice_and_stance: 5" gauge'
    assert (
        bce._strip_yaml_comment("assumed_terms: [5' contours from the '90s, baseline] # note")
        == "assumed_terms: [5' contours from the '90s, baseline]"
    )
    assert (
        bce._strip_yaml_comment("voice_and_stance: active, '90s style # strip")
        == "voice_and_stance: active, '90s style"
    )

    profile = tmp_path / "apostrophe_profile.yml"
    profile.write_text(
        SAMPLE_PROFILE.replace(
            '  voice_and_stance: "active first-person plural; hedged causal claims"',
            "  voice_and_stance: author's concise, '90s-inspired tone # strip voice note",
        ).replace(
            '  assumed_terms: ["watershed", "baseline"]',
            "  assumed_terms: [Cramér's V, 5' contours from the '90s, O'Brien's test] # strip assumed note",
        ),
        encoding="utf-8",
    )
    line, _ = bce.exemplar_style_line(profile, None)
    assert line is not None
    assert "author's concise, '90s-inspired tone" in line
    assert "strip voice note" not in line
    assert "strip assumed note" not in line
    loaded_apos, _ = bce._load_exemplar_profile_yaml(profile)
    assert loaded_apos["style_bands"]["assumed_terms"] == [
        "Cramér's V",
        "5' contours from the '90s",
        "O'Brien's test",
    ]

    # Quoted '# 1' inside single-quoted item survives while trailing comment is stripped.
    quoted_profile = tmp_path / "quoted_hash_profile.yml"
    quoted_profile.write_text(
        SAMPLE_PROFILE.replace(
            '  voice_and_stance: "active first-person plural; hedged causal claims"',
            "  voice_and_stance: 'active #1; author''s tone' # trailing",
        ),
        encoding="utf-8",
    )
    loaded, _ = bce._load_exemplar_profile_yaml(quoted_profile)
    assert loaded["style_bands"]["voice_and_stance"] == "active #1; author's tone"
    assert loaded["style_bands"]["assumed_terms"] == ["watershed", "baseline"]
