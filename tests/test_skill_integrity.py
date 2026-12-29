import hashlib
import json
import re
import subprocess
import struct
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "skills" / "academic-writing-skills"
REVIEW = ROOT / "skills" / "paper-review"


CORE_REFERENCES = {
    "audience-contract.md",
    "banned_words.md",
    "comment-scoped-revision.md",
    "conclusion-and-abstract.md",
    "discussion-and-limitations.md",
    "execution-and-acceptance.md",
    "evidence-context-cases.md",
    "exemplar-style-calibration.md",
    "field-writing-profiles.md",
    "figures-tables-and-supplements.md",
    "independent-reader-review.md",
    "introduction-and-study-context.md",
    "lifecycle-and-routing.md",
    "methods-and-assumptions.md",
    "overlay-contract.md",
    "prose-and-citation-editing.md",
    "professor-teaching-cases.md",
    "reviewer-red-team-and-release.md",
    "reviewer-response-workflow.md",
    "results-and-explanation.md",
    "state-and-authority.md",
    "outline-to-paragraph.md",
    "revising-across-requests.md",
    "structure-and-flow-review.md",
    "study-design-adapters.md",
    "universal-integrity.md",
}
CORE_SCRIPTS = {
    "apply_verified_pass.py",
    "audit_analysis_report.py",
    "audit_candidate_text.py",
    "audit_citations.py",
    "audit_companion_limits.py",
    "audit_docx_structure.py",
    "audit_epistemic_diff.py",
    "audit_figure_style.py",
    "audit_handoff.py",
    "audit_manuscript_state.py",
    "audit_prose_patterns.py",
    "audit_reader_flow.py",
    "audit_revision_coherence.py",
    "audit_revision_triad.py",
    "audit_text_consistency.py",
    "build_context_envelope.py",
    "init_manuscript_state.py",
    "init_writing_ledger.py",
    "inspect_comment_targets.py",
    "manuscript_check.py",
    "run_regression_tests.py",
    "run_scoped_manuscript_pass.py",
    "verify_delegate_numbers.py",
}
REVIEW_REFERENCES = {
    "advisor-strict-overlay.md",
    "ai-llm-computational.md",
    "display-notation-provenance.md",
    "flood-hydrodynamics-catastrophe.md",
    "overlay-contract.md",
    "project-precedents.md",
    "quantitative-psychometrics-sem.md",
    "reporting-guidelines.md",
    "review-checklist-and-cases.md",
    "round-calibration.md",
    "water-cnhs-uncertainty.md",
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def frontmatter(path: Path) -> dict[str, str]:
    text = read(path)
    assert text.startswith("---\n")
    block = text.split("---", 2)[1].strip().splitlines()
    parsed = {}
    for line in block:
        key, value = line.split(":", 1)
        parsed[key.strip()] = value.strip()
    return parsed


def test_plugin_manifest_marks_major_architecture_release():
    manifest = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "academic-writing-skills"
    assert manifest["version"] == "2.11.0"
    locale_manifest = json.loads(read(ROOT / "locales" / "translation-manifest.json"))
    assert locale_manifest["source_version"] == manifest["version"]
    guide_version = re.search(
        r"plugin skill version `([^`]+)`", read(ROOT / "docs" / "workspace-adapter.md")
    )
    assert guide_version is not None
    assert guide_version.group(1) == manifest["version"]
    assert "progressive" in manifest["description"].lower()
    assert "domain" in manifest["description"].lower()


def test_both_skill_frontmatters_are_valid_and_minimal():
    core = frontmatter(CORE / "SKILL.md")
    review = frontmatter(REVIEW / "SKILL.md")
    assert set(core) == {"name", "description"}
    assert set(review) == {"name", "description"}
    assert core["name"] == "academic-writing-skills"
    assert review["name"] == "paper-review"
    assert "submission" in core["description"].lower()
    assert "progressive" in review["description"].lower()
    assert "psychometrics" in review["description"].lower()


def test_skill_file_sets_match_the_release_contract():
    assert {p.name for p in (CORE / "references").glob("*.md")} == CORE_REFERENCES
    assert {p.name for p in (CORE / "scripts").glob("*.py")} == CORE_SCRIPTS
    assert {p.name for p in (REVIEW / "references").glob("*.md")} == REVIEW_REFERENCES
    for skill in (CORE, REVIEW):
        assert (skill / "agents" / "openai.yaml").is_file()
        assert (skill / "assets" / "icon.svg").is_file()
    assert (CORE / "assets" / "manuscript_state_template.json").is_file()


def test_markdown_reference_routes_resolve():
    pattern = re.compile(r"\]\((references/[^)#]+\.md)(?:#[^)]+)?\)")
    for skill in (CORE, REVIEW):
        routes = pattern.findall(read(skill / "SKILL.md"))
        assert routes
        for route in routes:
            assert (skill / route).is_file(), f"missing route: {skill.name}/{route}"


def test_markdown_links_resolve_inside_reference_files():
    pattern = re.compile(r"\]\(([^)#]+\.md)(?:#[^)]+)?\)")
    for skill in (CORE, REVIEW):
        for source in (skill / "references").glob("*.md"):
            for route in pattern.findall(read(source)):
                assert (source.parent / route).is_file(), f"missing route: {source.name} -> {route}"


def test_core_includes_lifecycle_impact_and_release_gates():
    skill = read(CORE / "SKILL.md")
    lifecycle = read(CORE / "references" / "lifecycle-and-routing.md")
    prose = read(CORE / "references" / "prose-and-citation-editing.md")
    banned = read(CORE / "references" / "banned_words.md")
    release = read(CORE / "references" / "reviewer-red-team-and-release.md")
    adapters = read(CORE / "references" / "study-design-adapters.md")
    assert "lightweight mode" in skill
    assert "managed-project mode" in skill
    assert "Class A" in skill and "Class D" in skill
    assert "Functional-Completeness Retrospective" in skill
    assert "Draft from Explicit Writing Contracts" in skill
    assert "audit_prose_patterns.py" in skill
    assert "revise-and-resubmit" in lifecycle
    assert "Do not require headings" in lifecycle
    assert "S3 and S4 open blockers equal zero" in release
    assert "separate standardized coefficients" in adapters
    assert "broad field context" in prose
    assert "contextual judgment" in banned
    assert "signal AI-generated" not in banned
    assert "reliable LLM-prose tells" not in banned
    assert "`abstract-writer`" not in banned
    assert "`verify-references`" not in banned
    assert "closest precedent" in prose
    assert "cumulative argument rather than a list" in prose
    assert "broad disciplinary readership" in prose
    assert "draw on data" in prose
    assert "intended scholarly audience" in prose
    assert "read the exact passage aloud" in prose
    assert "do not append the citations as an unexplained contradiction" in prose
    assert "reflects the current sample or location" in prose
    assert "Keep this disclaimer brief and evidence-backed" in prose
    assert "Do not recast a calibrated relationship as a model assumption" in prose


def test_reviewer_response_contract_keeps_answers_direct_and_sensitivity_reproducible():
    workflow = read(CORE / "references" / "reviewer-response-workflow.md")
    normalized = " ".join(workflow.split())
    assert "must never distract from, replace, or leave incomplete" in normalized
    assert "enough local context, the key result, and its meaning" in normalized
    assert "adopted baseline model specification distinct from the sensitivity" in normalized
    assert "Do not present a robustness-only sensitivity test" in normalized
    assert "understands the paper's broad research direction" in normalized
    assert "read the completed response aloud" in normalized
    assert "name the comparison reference in the same sentence" in normalized.lower()
    assert "cite the relevant figure or table" in normalized.lower()
    assert "robustness-only sensitivity test" in normalized
    assert "latest advisor-edited document" in normalized
    assert "response addressed to the reviewer" in normalized
    assert "opening revision summary" in normalized
    assert "brief acknowledgment" in normalized
    assert "different reader functions" in normalized
    assert "when specification choice is at issue" in normalized
    assert "does not by itself select or validate the baseline setting" in normalized
    assert "Do not invent a new empirical, theoretical, or practical reason" in normalized
    assert "locally defined whole-model comparison" in normalized
    assert "When a final model decision is required" in normalized
    assert "does not establish the effect of a separate scenario contrast" in normalized
    assert "Do not leave a stale reply" in normalized


def test_reviewer_labels_record_revision_provenance_not_topic_membership():
    workflow = read(CORE / "references" / "reviewer-response-workflow.md")
    normalized = " ".join(workflow.split())
    assert "actual submitted manuscript" in normalized
    assert "effective revised text" in normalized
    assert "provenance of a revision; it is not a subject index" in normalized
    assert "existing text; no manuscript change" in normalized
    assert "without claiming that it was revised" in normalized
    assert "only to text, displays, or locations that were actually changed" in normalized
    assert "unchanged source passage may support the response, but it should remain unlabeled" in normalized
    assert "smallest sufficient revision" in normalized
    assert "one comment box listing the applicable reviewer IDs" in normalized
    assert "Do not treat a definition or derived outcome as an assumption" in normalized
    assert "sampling, measurement, intervention, procedure, coding, or analysis" in normalized


def test_results_gate_requires_meaning_without_discussion_overreach():
    lifecycle = read(CORE / "references" / "lifecycle-and-routing.md")
    normalized = " ".join(lifecycle.split())
    assert "what the observed pattern means" in normalized
    assert "Numbers alone are not a substantive answer" in normalized
    assert "an untested mechanism" in normalized
    assert "author-approved arrangement" in normalized
    assert "an integrated section" in normalized
    assert "retain its unresolved status in either arrangement" in normalized


def test_section_guides_are_routed_without_forcing_full_review():
    skill = read(CORE / "SKILL.md")
    for name in (
        "introduction-and-study-context.md", "methods-and-assumptions.md",
        "results-and-explanation.md", "discussion-and-limitations.md",
        "conclusion-and-abstract.md", "figures-tables-and-supplements.md",
    ):
        assert f"](references/{name})" in skill
    lifecycle = read(CORE / "references" / "lifecycle-and-routing.md")
    assert "Chapter-Closure Blind-Spot Check" in lifecycle
    assert "At every chapter completion or substantial chapter revision" in lifecycle
    assert "Timing is mandatory; diagnostic content is conditional" in lifecycle
    assert "not a certification that all unknown unknowns were found" in lifecycle
    assert "Develop Supporting Material in parallel" in lifecycle


def test_results_and_extension_analysis_keep_inference_boundaries():
    results = read(CORE / "references" / "results-and-explanation.md")
    discussion = read(CORE / "references" / "discussion-and-limitations.md")
    shared = read(CORE / "references" / "universal-integrity.md")
    assert "Results may contain findings and explanations directly supported by the analysis" in shared
    assert "reserve extended, literature-based, or untested mechanism interpretations" in shared
    assert "findings in Results, and mechanisms or implications in Discussion" not in shared
    assert "one primary question" in results
    assert "not a mandatory one-figure/one-question ratio" in results
    assert "composition" in results and "aggregation" in results
    assert "rule alone" in results and "causal" in results
    assert "extension-analysis" in discussion
    assert "not require sensitivity analyses" in discussion
    assert "direction, ranking, magnitude, or metric" in discussion
    assert "specific constraint" in discussion
    assert "not a blanket ban" in discussion


def test_summary_guidance_removes_universal_abstract_templates():
    summary = read(CORE / "references" / "conclusion-and-abstract.md")
    for meaning in (
        "This study examined", "method and research task", "information functions",
        "not six mandatory blocks", "No universal word or sentence cap",
        "Do not invent optimization objectives", "Ask only when",
        "raw numbers", "compression",
    ):
        assert meaning in summary


def test_visual_and_response_guidance_reconciles_exact_artifacts():
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    workflow = read(CORE / "references" / "reviewer-response-workflow.md")
    prose = read(CORE / "references" / "prose-and-citation-editing.md")
    assert "actual final display size" in displays
    assert "nonfunctional whitespace" in displays
    assert "not universal journal rules" in displays
    assert "**Figures S4** to **S6**" in displays
    assert "caption" in displays and "table note" in displays
    assert "Promise-to-Artifact Reconciliation" in workflow
    assert "rendered target version" in workflow
    assert "never calculate line numbers" in workflow
    assert "nonprobability" in workflow
    assert "flood adaptation decision-making process" in prose


def test_new_chapter_behavioral_probes_are_registered():
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    required = {
        "chapter_closure_checks_are_content_conditional",
        "results_composition_not_individual_decay",
        "discussion_extension_unchanged_ranking_not_validation",
        "abstract_identity_without_fixed_template",
        "visual_legibility_without_whitespace_overcorrection",
        "response_promises_and_rendered_locators",
    }
    registered = {item["id"] for item in data["evals"]}
    assert required <= registered


def test_abm_display_examples_preserve_verified_source_text():
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    table_section = displays.split("### Original Table 1", 1)[1].split(
        "### Teaching note", 1
    )[0]
    rows = [line for line in table_section.splitlines() if line.startswith("|")]
    data = [[re.sub(r"\s+", " ", cell.strip()) for cell in row.strip("|").split("|")]
            for row in rows[2:]]
    assert len(data) == 6 and all(len(row) == 5 for row in data)
    canonical_table = "\n".join("|".join(row) for row in data)
    assert hashlib.sha256(canonical_table.encode()).hexdigest() == (
        "dac3dd913a33fde402a1b39781e79fd70eb48d9156f10626cc8ade4ec085543c"
    )
    caption = re.search(r"^> \*\*Figure 6\.\*\* (.+)$", displays, re.MULTILINE)
    assert caption is not None
    canonical_caption = "Figure 6. " + re.sub(r"\s+", " ", caption.group(1).strip())
    assert hashlib.sha256(canonical_caption.encode()).hexdigest() == (
        "65d6e2976a61796dab18897e950227932e20b11b3c311c987244f46fb4e5111e"
    )


def test_abm_figure_example_preserves_original_asset():
    image = CORE / "assets" / "examples" / "abm-figure-6.png"
    data = image.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (1433, 1765)
    assert hashlib.sha256(data).hexdigest() == (
        "3e1461f1c0468534d3bc3b73e1f222bef6d6f09cdb2e4b458a8b66f39e60dd0c"
    )
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    assert "(../assets/examples/abm-figure-6.png)" in displays


def test_abm_example_distinguishes_source_from_teaching_additions():
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    assert "ABM_manuscript_20260812_WC_clean_label.docx" in displays
    assert "5464b65aa813777fe00fe90bd41255b7be07b842487ee13db42bd4b9815c5176" in displays
    assert "### Teaching note (added here, not in the manuscript)" in displays
    assert "not empirically estimated confidence intervals" in displays
    assert "do not substantiate these exact bounds" in displays
    assert "Do not copy the ABM's thresholds, six-panel layout, 50 runs" in displays
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    assert any(case["id"] == "abm_display_example_transfer_without_fact_copying"
               for case in data["evals"])


def test_venue_guidance_is_routed_and_scope_conditional():
    skill = read(CORE / "SKILL.md")
    overlay = read(CORE / "references" / "overlay-contract.md")
    lifecycle = read(CORE / "references" / "lifecycle-and-routing.md")
    assert "Confirm Venue Direction, Format, and Style" in skill
    assert "Venue Profile" in overlay
    assert "aims and scope" in overlay and "article type" in overlay
    assert "checked date" in overlay and "production" in overlay
    assert "grammar-only" in overlay
    assert "does not authorize new analyses" in overlay
    assert "venue profile" in lifecycle


def test_abm_map_preserves_source_and_distinguishes_denominators():
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    caption = re.search(r"^> \*\*Figure 1\.\*\* (.+)$", displays, re.MULTILINE)
    assert caption is not None
    text = "Figure 1. " + re.sub(r"\s+", " ", caption.group(1).strip())
    assert hashlib.sha256(text.encode()).hexdigest() == (
        "4ab4a2d2e900a46c8f92d9235f57ae39d43b694acf8440197c764d5dfc506684"
    )
    data = (CORE / "assets" / "examples" / "abm-figure-1.png").read_bytes()
    assert struct.unpack(">II", data[16:24]) == (6671, 4355)
    assert hashlib.sha256(data).hexdigest() == (
        "7ce2d3c69498c2805a7a3183e228f0ea60967babef3a8638a96fdfb9854bb501"
    )
    assert "(../assets/examples/abm-figure-1.png)" in displays
    assert "zero" in displays and "missing" in displays
    assert "not a household percentage" in displays
    assert "cannot establish the coordinate reference system" in displays


def test_borders_and_citations_distinguish_source_from_requirement():
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    overlay = read(CORE / "references" / "overlay-contract.md")
    assert "1 pt" in displays and "0.5 pt" in displays
    assert "nonprinting Word gridlines" in displays
    assert "not a universal three-line-table requirement" in displays
    assert "not equivalent to inspecting the rendered table" in displays
    assert "Mondino et al., 2020" in overlay
    assert "not validation of the ABM's tract-level proxy" in overlay
    assert "exact thresholds" in overlay
    assert "2026a/2026b" in overlay
    assert "not a generic APA edition" in overlay
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    ids = {item["id"] for item in data["evals"]}
    assert {"venue_first_without_scope_expansion",
            "map_and_borders_without_false_certification",
            "citation_rationale_not_parameter_validation"} <= ids


def test_review_uses_progressive_modules_and_conditional_advisor_overlay():
    skill = read(REVIEW / "SKILL.md")
    contract = read(REVIEW / "references" / "overlay-contract.md")
    precedents = read(REVIEW / "references" / "project-precedents.md")
    advisor = read(REVIEW / "references" / "advisor-strict-overlay.md")
    psych = read(REVIEW / "references" / "quantitative-psychometrics-sem.md")
    ai = read(REVIEW / "references" / "ai-llm-computational.md")
    displays = read(REVIEW / "references" / "display-notation-provenance.md")
    rounds = read(REVIEW / "references" / "round-calibration.md")
    assert "Use `academic-writing-skills` as the manuscript-integrity base" in skill
    assert "Select Modules Progressively" in skill
    assert "Ask one targeted question only when" in skill
    assert "Support New Domain Modules" in skill
    assert "display-notation-provenance.md" in skill
    assert "only when the user explicitly requests advisor-strict internal review" in skill
    assert "latest advisor-edited draft" in advisor
    assert "Keep the reviewer response" in advisor
    assert "I revised" in advisor
    assert "when specification choice is at issue" in advisor
    assert "Do not perform a global terminology replacement" in advisor
    assert "robustness, not" in advisor
    assert "Update the reply to the advisor after the revision" in " ".join(advisor.split())
    assert "Select the smallest sufficient set" in contract
    assert "Load this file only after" in precedents
    assert "Do not import sample sizes, funding, model versions" in precedents
    assert "Do not claim to be a specific named advisor or PI" in advisor
    assert "one significant path and one nonsignificant path" in psych
    assert "LLM consistency is not behavioral validity" in ai
    assert "Build an Equation and Notation Ledger" in displays
    assert "Do not load it merely because" in displays
    assert "source data or model output -> transformation or equation" in displays
    assert "Never upgrade a thread to `RESOLVED`" in rounds
    assert "response letter or resolved comment thread" in skill
    assert "ethan" not in skill.lower()
    assert "ethan" not in advisor.lower()


def test_review_checklist_cases_are_routed_and_probes_registered():
    """Verify route/fixture integrity, not editorial or semantic performance."""
    reference = "review-checklist-and-cases.md"
    assert f"](references/{reference})" in read(REVIEW / "SKILL.md")
    assert f"]({reference})" in read(REVIEW / "references" / "advisor-strict-overlay.md")
    assert (REVIEW / "references" / reference).is_file()
    data = json.loads(read(ROOT / "evals" / "paper-review.json"))
    cases = {case["id"]: case for case in data["evals"]}
    ids = {
        "coded_rubric_preserves_genre_and_authority",
        "moved_paragraph_without_requested_denominator",
        "repaired_score_without_comment_reply",
        "expected_input_contrast_and_distinct_methods_contribution",
        "downscaled_diagram_sign_is_not_confirmed_error",
        "unreported_generated_record_selection",
        "transparent_retained_record_comparison_control",
        "nonsignificant_difference_not_equivalence",
        "supported_bounded_equivalence_control",
    }
    route = f"skills/paper-review/references/{reference}"
    for case_id in ids:
        case = cases[case_id]
        assert case["files"] == [route]
        assert len(case["acceptance_criteria"]) >= 3
        assert all(criterion.strip() for criterion in case["acceptance_criteria"])


def test_state_template_is_valid_and_starts_working():
    state = json.loads(read(CORE / "assets" / "manuscript_state_template.json"))
    assert state["schema_version"] == "1.1"
    assert state["project"]["active_release"] == "working"
    assert state["release"]["status"] == "WORKING"
    assert state["style_profile"]["phrase_words"] == 5
    assert "functional_completeness" in state["release"]["required_checks"]


def test_python_sources_parse_and_regressions_pass():
    for path in (CORE / "scripts").glob("*.py"):
        compile(read(path), str(path), "exec")
    result = subprocess.run(
        [sys.executable, str(CORE / "scripts" / "run_regression_tests.py")],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "PASS"
    assert len(report["tests"]) == 43


def test_v15_pre_draft_blueprint_figures_and_anti_miss_guards():
    skill = read(CORE / "SKILL.md")
    intro = read(CORE / "references" / "introduction-and-study-context.md")
    displays = read(CORE / "references" / "figures-tables-and-supplements.md")
    acceptance = read(CORE / "references" / "execution-and-acceptance.md")
    review_skill = read(REVIEW / "SKILL.md")
    assert "Pre-Draft Alignment Blueprint" in skill and "WHAT / WHY / HOW" in skill
    assert "Four-Move Narrative Funnel" in intro
    assert "diagram-design" in displays and "Zero baked-in titles or subtitles" in displays
    assert "Ten-Point Anti-Miss Pre-Delivery Ledger" in acceptance
    assert "Ten-Point Anti-Miss Pre-Delivery Ledger" in review_skill


def test_v16_guided_results_second_wave_and_flat_shims(tmp_path):
    results = read(CORE / "references" / "results-and-explanation.md")
    prose = read(CORE / "references" / "prose-and-citation-editing.md")
    banned = read(CORE / "references" / "banned_words.md")
    assert "Five-Step Guided Results Arc" in results
    assert "macro-to-micro and shallow-to-deep progression" in results.lower()
    assert "Given-to-New flow" in prose and "anti-echo check" in prose
    assert "5a. Second-Wave Syntactic and Rhetorical Patterns" in banned
    assert "5c. Chinese Academic Stock and Buzzword Diagnostics" in banned
    assert "Deliverable Formats: LaTeX, Word, and Markdown" in read(CORE / "references" / "figures-tables-and-supplements.md")

    shim_script = ROOT / "scripts" / "install_flat_host_shims.py"
    assert shim_script.is_file()
    out = subprocess.run(
        [sys.executable, str(shim_script), "--root", str(ROOT), "--dest", str(tmp_path)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    report = json.loads(out.stdout)
    assert report["status"] == "PASS"
    assert (tmp_path / "academic-writing-flat" / "SKILL.md").is_file()
    assert (tmp_path / "paper-review" / "SKILL.md").is_file()

    overlap = subprocess.run(
        [sys.executable, str(shim_script), "--root", str(ROOT), "--dest", str(ROOT / "skills"), "--force"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert overlap.returncode != 0
    assert (ROOT / "skills" / "paper-review" / "SKILL.md").is_file()


def test_evals_cover_core_and_progressive_review_behavior():
    files = {
        "academic-writing-skills": ROOT / "evals" / "evals.json",
        "paper-review": ROOT / "evals" / "paper-review.json",
    }
    for skill_name, path in files.items():
        data = json.loads(read(path))
        assert data["skill_name"] == skill_name
        assert len(data["evals"]) >= 4
        ids = [item["id"] for item in data["evals"]]
        assert len(ids) == len(set(ids))
        if skill_name == "academic-writing-skills":
            assert "sensitivity_response_names_baseline_conclusion_and_final_setting" in ids
            assert "sensitivity_robustness_does_not_select_baseline" in ids
        for item in data["evals"]:
            assert item["prompt"].strip()
            assert item["expected_output"].strip()
            assert isinstance(item["files"], list)


def test_scope_behavioral_probes_remain_registered():
    """Guard probe coverage; semantic outcomes require independent evaluation."""
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    required = {
        "scope_sentence_grammar_only",
        "scope_results_paragraph_so_what",
        "scope_subsection_multi_figure",
        "scope_chapter_reader_prerequisites",
        "scope_whole_manuscript_claim_chain",
        "scope_local_metric_cross_artifact_trigger",
    }
    registered = {item["id"] for item in data["evals"]}
    assert required <= registered, f"Missing behavioral probes: {required - registered}"


def test_reference_refinement_probes_have_routes_and_semantic_criteria():
    """Check runnable probe inputs; this does not certify semantic outcomes."""
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    cases = {item["id"]: item for item in data["evals"]}
    routes = {
        "topic_sentence_reverse_outline_preserves_actual_draft": "lifecycle-and-routing.md",
        "current_gap_and_sequential_questions_without_age_cutoff": "introduction-and-study-context.md",
        "response_working_draft_does_not_certify_pending_test": "reviewer-response-workflow.md",
        "chart_function_from_axes_not_filename": "figures-tables-and-supplements.md",
    }
    for case_id, reference in routes.items():
        assert case_id in cases, f"Missing behavioral probe: {case_id}"
        case = cases[case_id]
        assert case["prompt"].strip() and case["expected_output"].strip()
        criteria = case["acceptance_criteria"]
        assert isinstance(criteria, list) and len(criteria) >= 3
        assert all(isinstance(item, str) and item.strip() for item in criteria)
        route = Path("skills") / "academic-writing-skills" / "references" / reference
        assert case["files"] == [route.as_posix()]
        assert (ROOT / route).is_file()


def test_professor_teaching_cases_are_routed_and_source_bounded():
    """Guard routing and boundaries, not the model's semantic performance."""
    name = "professor-teaching-cases.md"
    assert f"](references/{name})" in read(CORE / "SKILL.md")
    text = read(CORE / "references" / name)
    headings = (
        "Paragraphs and Extended Outlines", "Abstracts with Missing Findings",
        "Reviewer Responses and Actual Work Status",
        "Figures and Tables: Existing ABM Check Entries",
    )
    for heading in headings:
        assert f"## {heading}" in text
    positions = [text.index(f"## {heading}") for heading in headings]
    assert positions == sorted(positions)
    for field in ("Problem", "Trigger", "Judgment", "Minimal repair", "Boundary"):
        assert text.count(f"**{field}:**") == 4
    for boundary in (
        "teaching paraphrases", "not universal rules",
        "do not redistribute the complete private documents",
        "do not force a Study", "do not invent a result",
        "keep the concern open", "not a current data, reference, venue",
        "not duplicate caption rules",
    ):
        assert boundary in " ".join(text.split())
    for source_id in (
        "1LXp2SjM4eNSgC5i2axud4egZv1C_RzIN",
        "1xGAM52kDe0kY4TqZGPDMkdG9x6_kjP_s",
        "1oykntLNoC6pt7_eZiNXsBqG-enj3Jo5r",
        "1VGBJxzK7pFxgo19w_sC_zLtr55Zkmur5",
    ):
        assert f"https://docs.google.com/document/d/{source_id}/edit" in text


def test_professor_teaching_behavioral_probes_have_scoped_inputs():
    """Registered cases need independent answers before claiming behavior PASS."""
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    cases = {case["id"]: case for case in data["evals"]}
    route = "skills/academic-writing-skills/references/professor-teaching-cases.md"
    for case_id in (
        "teaching_case_grammar_only_preserves_scope",
        "teaching_case_conceptual_outline_no_imrad",
        "teaching_case_abstract_missing_findings",
        "teaching_case_response_pending_not_completed",
    ):
        case = cases[case_id]
        assert case["files"] == ["skills/academic-writing-skills/SKILL.md", route]
        assert len(case["acceptance_criteria"]) >= 3
        assert all(item.strip() for item in case["acceptance_criteria"])
        assert case["prompt"].strip() and case["expected_output"].strip()


def test_reader_continuity_and_limitation_allocation_probes_are_registered():
    data = json.loads(read(ROOT / "evals" / "evals.json"))
    cases = {case["id"]: case for case in data["evals"]}
    execution = "skills/academic-writing-skills/references/execution-and-acceptance.md"
    limitations = "skills/academic-writing-skills/references/discussion-and-limitations.md"
    required = {
        "cross_disciplinary_paragraph_pairs_and_CFA_limit": [
            "skills/academic-writing-skills/SKILL.md", execution,
        ],
        "limitation_source_uncertainty_not_manuscript_defect": [
            "skills/academic-writing-skills/SKILL.md", execution, limitations,
        ],
        "limitations_reader_continuity_and_consequence_allocation": [
            "skills/academic-writing-skills/SKILL.md", execution, limitations,
        ],
        "limitations_frame_research_boundary_not_paper_defect": [
            "skills/academic-writing-skills/SKILL.md", limitations,
        ],
        "bounded_copyedit_preserves_coherent_expert_prose": [
            "skills/academic-writing-skills/SKILL.md", execution,
        ],
    }
    for case_id, routed_files in required.items():
        case = cases[case_id]
        assert case["files"] == routed_files
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert len(case["acceptance_criteria"]) >= 3
        assert all(item.strip() for item in case["acceptance_criteria"])

    prose = " ".join(read(ROOT / execution).split())
    discussion = " ".join(read(ROOT / limitations).split())
    skill = " ".join(read(CORE / "SKILL.md").split())
    assert "every adjacent sentence pair" in prose
    assert "what the next sentence adds and why it follows" in prose
    assert "Adding a transition word alone is not a repair" in prose
    assert "Do not force an explicit connector between every sentence" in prose
    assert "cross-disciplinary reader" in prose
    assert "before the first handoff and after any substantive revision" in skill
    assert "Allocate Limitation Claims to Their Actual Consequences" in discussion
    assert "does not show that it caused a nonsignificant finding" in discussion
    assert "a new sample can check" in discussion
    assert "state each one and its distinct consequence" in discussion
    assert "not as a defect in" in discussion
    assert "correctable analytical" in discussion
    assert "choice, uncertainty, or design boundary" in discussion
    assert "correctable errors or missing required work" in discussion


def test_noun_chain_guidance_and_behavioral_cases_are_registered():
    """Guard relational editing instructions, not observed model performance."""
    skill = read(CORE / "SKILL.md")
    prose = read(CORE / "references" / "prose-and-citation-editing.md")
    assert "noun-chain clarity" in skill
    for requirement in (
        "Unpack Noun Chains by Meaning",
        "central concept",
        "whose, what responds to what",
        "Do not mechanically insert",
        "wellness, well-being, welfare, and willingness",
        "ask a focused question",
        "not a universal word-count limit",
        "established technical terms",
        "short comparison labels",
        "Do not treat a possessive as a sufficient repair",
        "direction, magnitude, statistical significance, equivalence, and causal strength",
    ):
        assert requirement in prose
    cases = {
        case["id"]: case
        for case in json.loads(read(ROOT / "evals" / "evals.json"))["evals"]
    }
    routes = [
        "skills/academic-writing-skills/SKILL.md",
        "skills/academic-writing-skills/references/prose-and-citation-editing.md",
    ]
    for case_id in (
        "noun_chain_explicit_relations_preserve_constructs",
        "noun_chain_ambiguous_relation_not_guessed",
        "noun_chain_technical_terms_not_blanket_banned",
        "noun_chain_local_edit_preserves_scope_and_qualifiers",
        "noun_chain_short_comparison_names_quantity_groups",
        "noun_chain_possessive_source_construct_not_stacked",
        "noun_chain_repair_preserves_direction_significance_causality",
    ):
        assert case_id in cases, f"Missing behavioral case: {case_id}"
        case = cases[case_id]
        assert case["files"] == routes
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert len(case["acceptance_criteria"]) >= 3
        assert all(item.strip() for item in case["acceptance_criteria"])


def test_plain_scholarly_language_guards_and_cases_are_registered():
    """Check instruction coverage, not measured reader comprehension."""
    skill = read(CORE / "SKILL.md")
    prose = read(CORE / "references" / "prose-and-citation-editing.md")
    assert "cross-disciplinary comprehension" in skill
    for requirement in (
        "Plain Scholarly Language Across Fields",
        "minimum prerequisite",
        "reading boundary",
        "paraphrase",
        "numerator, denominator, units, time, population",
        "supported causal claim",
        "not a guarantee",
        "without adding evidence or an untested mechanism",
        "expand new acronyms",
        "Do not presume an intervention",
    ):
        assert requirement in prose
    cases = {
        case["id"]: case
        for case in json.loads(read(ROOT / "evals" / "evals.json"))["evals"]
    }
    routes = [
        "skills/academic-writing-skills/SKILL.md",
        "skills/academic-writing-skills/references/prose-and-citation-editing.md",
    ]
    for case_id in (
        "plain_scholarly_cross_field_prerequisites_and_uncertainty",
        "plain_scholarly_local_scope_and_unknown_construct",
        "plain_scholarly_standalone_terms_and_comparators",
    ):
        assert case_id in cases, f"Missing behavioral case: {case_id}"
        case = cases[case_id]
        assert case["files"] == routes
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert len(case["acceptance_criteria"]) >= 3
        assert all(item.strip() for item in case["acceptance_criteria"])


def test_independent_reader_review_routes_and_cases_are_registered():
    """Guard the protocol and fixtures, not actual human comprehension."""
    skill = read(CORE / "SKILL.md")
    guide = " ".join(read(CORE / "references" / "independent-reader-review.md").split())
    for text in (
        skill,
        read(CORE / "references" / "execution-and-acceptance.md"),
        read(CORE / "references" / "prose-and-citation-editing.md"),
    ):
        assert "independent-reader-review.md" in text
    for requirement in (
        "same complete unit",
        "without author explanations",
        "first-use boundary",
        "later definition",
        "Missing prerequisite",
        "Do not use majority voting",
        "not genuine human-reader evidence",
        "grammar-only",
        "no fixed model",
        "Do not invent",
        "positive control",
        "front-load every operational detail",
        "caption together with the figure",
        "source-dependent question",
        "optional preference",
        "no change needed",
        "Different summaries and tests",
        "Evidence needed",
    ):
        assert requirement in guide
    cases = {
        case["id"]: case
        for case in json.loads(read(ROOT / "evals" / "evals.json"))["evals"]
    }
    routes = [
        "skills/academic-writing-skills/SKILL.md",
        "skills/academic-writing-skills/references/independent-reader-review.md",
    ]
    for case_id in (
        "reader_review_sudden_pathway_label",
        "reader_review_definition_arrives_late",
        "reader_review_expansion_without_meaning",
        "reader_review_denominator_changes_role",
        "reader_review_ambiguous_referent",
        "reader_review_standalone_caption_boundary",
        "reader_review_defined_term_positive_control",
        "reader_review_local_grammar_scope",
        "reader_review_staged_methods_positive_control",
        "reader_review_discussion_extension_positive_control",
        "reader_review_display_joint_context",
        "reader_review_statistics_source_dependency",
        "reader_review_distinct_statistics_positive_control",
        "reader_review_selection_rule_pair",
    ):
        assert case_id in cases, f"Missing behavioral case: {case_id}"
        case = cases[case_id]
        assert case["files"] == routes
        assert case["prompt"].strip() and case["expected_output"].strip()
        assert len(case["acceptance_criteria"]) >= 3


def test_readmes_are_bilingual_user_facing_entrypoints():
    english = read(ROOT / "README.md")
    chinese = read(ROOT / "README.zh-TW.md")
    version = json.loads(read(ROOT / ".claude-plugin" / "plugin.json"))["version"]

    for text in (english, chinese):
        assert "$academic-writing-skills" not in text
        assert "$paper-review" not in text
        assert "@academic-writing-skills" not in text
        assert "@paper-review" not in text
        assert "academic-writing-skills" in text
        assert "paper-review" in text
        assert "claude plugin marketplace add WenyuChiou/ai-research-skills" in text
        assert "claude plugin install academic-writing-skills@ai-research-skills" in text
        assert "OpenCode" in text
        assert "Hermes Agent" in text
        assert "outline" in text.lower()
        assert "psychometrics" in text.lower()
        assert "AI/LLM" in text or "AI／LLM" in text
        assert f"plugin-v{version}-blue.svg" in text
        assert len(text.splitlines()) <= 240
        for internal_detail in (
            "functional-completeness",
            "audit_prose_patterns.py",
            "S3 and S4",
            "authority sources",
        ):
            assert internal_detail not in text

    assert "## What you can do" in english
    assert "argument architecture" in english
    assert "top-down" in english
    assert "bottom-up" in english
    assert "top-to-bottom" in english
    assert "Use the academic-writing-skills skill" in english
    assert "Use the paper-review skill" in english
    assert "[繁體中文](./README.zh-TW.md)" in english
    assert "[Full usage guide](./docs/USER_GUIDE.md)" in english

    assert "## 可以協助什麼" in chinese
    assert "架構發想" in chinese
    assert "由上而下" in chinese
    assert "由下而上" in chinese
    assert "從頭到尾" in chinese
    assert "請使用 academic-writing-skills-zh-tw skill" in chinese
    assert "請使用 paper-review-zh-tw skill" in chinese
    assert "[English](./README.md)" in chinese
    assert "[完整使用指南](./docs/USER_GUIDE.zh-TW.md)" in chinese

    relative_link = re.compile(r"\]\((\./[^)#]+)")
    simplified = read(ROOT / "README.zh-CN.md")
    assert "请使用 academic-writing-skills-zh-cn skill" in simplified
    assert "请使用 paper-review-zh-cn skill" in simplified
    assert "安装版本" in simplified
    assert "marketplace 跟踪 `main`" in simplified
    for source in (ROOT / "README.md", ROOT / "README.zh-TW.md", ROOT / "README.zh-CN.md"):
        for route in relative_link.findall(read(source)):
            assert (ROOT / route.removeprefix("./")).exists(), (
                f"broken README link: {source.name} -> {route}"
            )


def test_user_facing_prompts_are_platform_neutral():
    paths = [
        ROOT / "README.md",
        ROOT / "README.zh-TW.md",
        ROOT / "README.zh-CN.md",
        ROOT / "docs" / "USER_GUIDE.md",
        ROOT / "docs" / "USER_GUIDE.zh-TW.md",
        ROOT / "docs" / "USER_GUIDE.zh-CN.md",
        CORE / "agents" / "openai.yaml",
        REVIEW / "agents" / "openai.yaml",
    ]
    prohibited = (
        "$academic-writing-skills",
        "$paper-review",
        "@academic-writing-skills",
        "@paper-review",
    )
    for path in paths:
        text = read(path)
        for marker in prohibited:
            assert marker not in text, f"client-specific invocation in {path}: {marker}"


def test_no_common_mojibake_or_internal_skill_ids():
    markers = ["\uFFFD", "\uE73F", "\uEC27", "\uE4C7", "\u929D", "\u5697", "?" + "?"]
    internal_id = re.compile(r"skill-[0-9a-f]{20,}")
    internal_codename = re.compile(r"gemini-" + r"4-(?:ne" + r"on|car" + r"bon|hydro" + r"gen)", re.IGNORECASE)
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        if path.suffix.lower() not in {".md", ".json", ".py", ".yaml", ".yml", ".svg"}:
            continue
        text = read(path)
        for marker in markers:
            assert marker not in text, f"{marker!r} found in {path.relative_to(ROOT)}"
        assert not internal_id.search(text), f"internal id found in {path.relative_to(ROOT)}"
        assert not internal_codename.search(text), f"internal codename found in {path.relative_to(ROOT)}"


def test_v17_scoped_envelope_delegate_runner_and_salience_gates(tmp_path):
    skill = read(CORE / "SKILL.md")
    results = read(CORE / "references" / "results-and-explanation.md")
    acceptance = read(CORE / "references" / "execution-and-acceptance.md")
    lifecycle = read(CORE / "references" / "lifecycle-and-routing.md")
    review_skill = read(REVIEW / "SKILL.md")
    review_displays = read(REVIEW / "references" / "display-notation-provenance.md")

    assert "Edit Scope ≠ Context Anchor Scope" in skill
    assert "scripts/build_context_envelope.py" in skill
    assert "scripts/verify_delegate_numbers.py" in skill
    assert "scripts/run_scoped_manuscript_pass.py" in skill
    assert "Pre-writing evidence-value triage and display–prose division of labor" in results
    assert "Missing-Context Fail-Safe" in results
    assert "Anti-Methods-Echo Rule" in results
    assert "`Class D`" in acceptance and "`Mode R`" in acceptance
    assert "`scripts/build_context_envelope.py`" in lifecycle
    assert "display–prose numeric redundancy" in review_skill
    assert "display–prose numeric redundancy" in review_displays
    for guide_name in ("USER_GUIDE.md", "USER_GUIDE.zh-TW.md", "USER_GUIDE.zh-CN.md"):
        guide_path = ROOT / "docs" / guide_name
        guide_text = read(guide_path)
        assert b"\r" not in guide_path.read_bytes(), f"CRLF found in {guide_name}"
        for helper in ("build_context_envelope.py", "run_scoped_manuscript_pass.py", "verify_delegate_numbers.py"):
            assert f"skills/academic-writing-skills/scripts/{helper}" in guide_text

    # Verify flat host shim installs manuscript-delegate-pass and auto-refreshes existing locale shims
    shim_script = ROOT / "scripts" / "install_flat_host_shims.py"
    out = subprocess.run(
        [sys.executable, str(shim_script), "--root", str(ROOT), "--dest", str(tmp_path), "--include-locales"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    shim_report = json.loads(out.stdout)
    installed_names = {entry["shim"] for entry in shim_report["installed"]}
    assert {
        "academic-writing-flat",
        "academic-writing-flat-zh-tw",
        "academic-writing-flat-zh-cn",
        "paper-review",
        "paper-review-zh-tw",
        "paper-review-zh-cn",
        "manuscript-delegate-pass",
    } <= installed_names
    assert (tmp_path / "manuscript-delegate-pass" / "SKILL.md").is_file()
    assert (tmp_path / "manuscript-delegate-pass" / "scripts" / "run_scoped_manuscript_pass.py").is_file()
    for path in ("assets/figure_kit.py", "assets/figure_specs/water.json", "references/field-writing-profiles.md"):
        assert (tmp_path / "manuscript-delegate-pass" / path).is_file(), path

    # Verify multi-backend --dry-run-command CLI assembly via standalone shim script
    md_doc = tmp_path / "synthetic_paper.md"
    md_doc.write_text(
        "# Synthetic Flood Policy Paper\n\n"
        "## Abstract\n\nSubsidy uptake fell by 4.2% on Elevations.\n\n"
        "## 1. Introduction\n\nHowever, prior work leaves open subgroup shifts. RQ1: How do bundled subsidies affect uptake?\n\n"
        "## 2. Methods\n\nConfidence intervals use 2,000 household bootstrap resamples across 50 fixed seeds.\n\n"
        "## 3. Results\n\n### 3.2 Subgroup Contrasts\n\nTable 1 shows Elevations fell by -4.2% while Insurance rose by +8.1%.\n\n"
        "## 4. Discussion\n\nThe -4.2% Elevations drop in Section 3.2 limits structural protection.\n\n"
        "## References\n\n[1] Ignored reference 99.9%.\n",
        encoding="utf-8",
    )
    runner = tmp_path / "manuscript-delegate-pass" / "scripts" / "run_scoped_manuscript_pass.py"
    for backend_name, extra in [
        ("agy", ["--model", "gemini-2.5-pro", "--resume", "c-1"]),
        ("codex", ["--resume", "s-2"]),
        ("claude", ["--resume", "cl-3"]),
        ("command", ["--cmd-template", "my-runner --prompt {prompt_file} --out {output_file}"]),
    ]:
        res = subprocess.run(
            [
                sys.executable,
                str(runner),
                "--manuscript",
                str(md_doc),
                "--target",
                "3.2",
                "--backend",
                backend_name,
                "--workdir",
                str(tmp_path / f"wd_{backend_name}"),
                "--dry-run-command",
                *extra,
            ],
            cwd=tmp_path,
            text=True,
            capture_output=True,
            check=False,
        )
        assert res.returncode == 0, res.stdout + res.stderr
        payload = json.loads(res.stdout)
        assert payload["status"] == "DRY_RUN"
        assert payload["task_packet_tokens"] <= 4500

    # Verify standalone manuscript-delegate-pass audit_candidate_text.py has required references/
    cand_state = tmp_path / "cand_state.json"
    cand_state.write_text(json.dumps({"style_profile": {"sentence_opening_words": 4}}), encoding="utf-8")
    cand_txt = tmp_path / "cand_passage.txt"
    cand_txt.write_text("Table 1 shows Elevations fell by -4.2%, bounding structural protection.", encoding="utf-8")
    cand_cli = subprocess.run(
        [
            sys.executable,
            str(tmp_path / "manuscript-delegate-pass" / "scripts" / "audit_candidate_text.py"),
            str(cand_state),
            str(cand_txt),
            "--json",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert cand_cli.returncode == 0, cand_cli.stdout + cand_cli.stderr
    cand_report = json.loads(cand_cli.stdout)
    assert cand_report["status"] == "PASS"
    assert cand_report["candidate_sha256"]

    # End-to-end live subprocess execution of --backend command (preserving Windows paths)
    mock_agent = tmp_path / "mock_agent_b.py"
    mock_agent.write_text(
        "import json, pathlib, sys\n"
        "prompt = pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')\n"
        "assert 'SCOPED MANUSCRIPT CONTEXT ENVELOPE' in prompt\n"
        "pathlib.Path(sys.argv[2]).write_text(json.dumps({\n"
        "    'revised_target_prose': 'To test RQ1, Table 1 shows Elevations fell by -4.2% while Insurance followed the expected direction (Table 1), bounding structural uptake.',\n"
        "    'declared_omitted_to_display': [{'value_or_entity': 'Insurance +8.1%', 'display_ref': 'Table 1', 'rationale_tier': 'routine_conforming_subscale'}],\n"
        "    'cross_section_sync_alerts': [],\n"
        "    'unverified_context_locks': []\n"
        "}), encoding='utf-8')\n",
        encoding="utf-8",
    )
    e2e_cmd_template = f'"{sys.executable}" "{mock_agent}" "{{prompt_file}}" "{{output_file}}"'
    # Without a supplied Table 1 display, omitting +8.1% to Table 1 must fail destination verification
    unverified_dest_res = subprocess.run(
        [
            sys.executable,
            str(runner),
            "--manuscript",
            str(md_doc),
            "--target",
            "3.2",
            "--backend",
            "command",
            "--cmd-template",
            e2e_cmd_template,
            "--workdir",
            str(tmp_path / "wd_missing_tbl"),
            "--json",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert unverified_dest_res.returncode == 1
    assert "UNVERIFIED_OMISSION_DESTINATION" in unverified_dest_res.stdout

    md_doc_with_tbl = tmp_path / "synthetic_paper_with_tbl.md"
    md_doc_with_tbl.write_text(
        md_doc.read_text(encoding="utf-8")
        + "\n## Tables\n\nTable 1. Subgroup shifts.\n\n| Subgroup | Shift |\n|---|---|\n| Elevations | -4.2% |\n| Insurance | +8.1% |\n",
        encoding="utf-8",
    )
    e2e_res = subprocess.run(
        [
            sys.executable,
            str(runner),
            "--manuscript",
            str(md_doc_with_tbl),
            "--target",
            "3.2",
            "--backend",
            "command",
            "--cmd-template",
            e2e_cmd_template,
            "--workdir",
            str(tmp_path / "wd_live_command"),
            "--json",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert e2e_res.returncode == 0, e2e_res.stdout + e2e_res.stderr
    e2e_receipt = json.loads(e2e_res.stdout)
    assert e2e_receipt["status"] == "PASS"
    assert e2e_receipt["summary_words"] <= 200
    assert (tmp_path / "wd_live_command" / "revised_target_preview.md").is_file()


def test_v2110_study_subject_and_role_before_detail_across_locales() -> None:
    anchor = "study-as-subject-and-role-before-detail-order"
    for suffix in ("", "-zh-tw", "-zh-cn"):
        core_dir = ROOT / "skills" / f"academic-writing-skills{suffix}"
        review_dir = ROOT / "skills" / f"paper-review{suffix}"
        methods = read(core_dir / "references" / "methods-and-assumptions.md")
        intro_ctx = read(core_dir / "references" / "introduction-and-study-context.md")
        outline = read(core_dir / "references" / "outline-to-paragraph.md")
        flow = read(core_dir / "references" / "structure-and-flow-review.md")
        prose = read(core_dir / "references" / "prose-and-citation-editing.md")
        fields = read(core_dir / "references" / "field-writing-profiles.md")
        exemplar = read(core_dir / "references" / "exemplar-style-calibration.md")
        core_skill = read(core_dir / "SKILL.md")
        review_skill = read(review_dir / "SKILL.md")

        assert len(core_skill.splitlines()) <= 205
        assert len(review_skill.splitlines()) <= 205
        assert f"#{anchor}" in intro_ctx
        if suffix == "":
            assert "### Study-as-Subject and Role-Before-Detail Order" in methods
            assert "Role in the study, then source, selection, measurement" in methods
            assert "Introduce a dataset, model, or tool" in outline
            assert "dataset or tool encyclopedia" in flow
            assert "recurring narrative subject across sections" in prose
            assert "lead with the study purpose or question served" in fields
            assert "lead with the water question each step serves" in fields
            assert "alongside reviewer preferences" in exemplar
            assert "study-as-subject and role-before-detail order" in core_skill
            assert "dataset history, tool architecture, or specs" in review_skill
        else:
            assert f'<a id="{anchor}"></a>' in methods
            assert "methods-and-assumptions.md#study-as-subject-and-role-before-detail-order" in intro_ctx
            assert len(outline.splitlines()) >= 98
            assert "Dataset X was established in 1995 by Agency Y" in methods
            assert "To evaluate baseline error under dry-year conditions" in methods
            if suffix == "-zh-tw":
                assert "審稿人偏好" in exemplar
                assert "資料集歷史、工具架構或規格細節" in review_skill
            else:
                assert "审稿人偏好" in exemplar
                assert "数据集历史、工具架构或规格细节" in review_skill
