"""Behavioral checks for reader handoffs. All example passages are fictional."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/academic-writing-skills/scripts"
WORKFLOW = json.loads((ROOT / "evals/workflow_continuity_cases.json").read_text(encoding="utf8"))
CONTROLS = {x["id"]: x for x in WORKFLOW["cases"]}
PROCESS = [
    "We studied how analysts check paired reports.",
    "In Step 1, staff separated the two reports. They set one aside for validation.",
    "In Step 2, analysts coded the available report. Each code described one event.",
    "In Step 3, the team reviewed each code. It reconciled discrepancies.",
    "In Step 4, the team checked the codes against the withheld report.",
]
QUESTIONS = [
    "RQ1. Which reports agree?",
    "RQ2. When do they differ?",
    "RQ3. How large is the difference?",
]
LEAD = "The timing of these discrepancies remains unknown. We therefore asked three research questions."
PREVIEW = "Repeated interviews allow us to distinguish changes in reporting from changes in exposure."


def invoke(*args, expected=0):
    p = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)],
                       text=True, encoding="utf-8", capture_output=True, timeout=25)
    assert p.returncode == expected, (p.stderr, p.stdout[:500])
    return p.stdout


def run(tmp_path, paragraphs, *args, human=False, expected=0):
    file = tmp_path / "example.txt"
    file.write_bytes("\n\n".join(paragraphs).encode("utf-8"))
    output = invoke(SCRIPTS / "audit_candidate_text.py", "--no-state", file,
                    *args, *([] if human else ["--json"]), expected=expected)
    return output if human else json.loads(output)


def codes(report):
    return {s["code"] for s in report["reader_review"]["signals"]}


def test_same_words_different_paragraphs(tmp_path):
    good = run(tmp_path, PROCESS)
    assert not codes(good)
    before = tmp_path / "initial.txt"
    before.write_bytes((tmp_path / "example.txt").read_bytes())
    broken = [s + "." for p in PROCESS for s in p[:-1].split(". ")]
    assert " ".join(PROCESS) == " ".join(broken)
    report = run(tmp_path, broken, "--before", before)
    assert report["status"] == good["status"] == "PASS"  # compatible scan and exit
    assert "FLOW001" in codes(report)
    assert report["reader_review"]["status"] == "CHECK_LOCATIONS"
    assert report["reader_review"]["signals"][0]["paragraphs"] == [1, len(broken)]
    assert "FLOW001" in run(tmp_path, broken, human=True)


def test_detect_first_out_of_order_step_and_retain_cross_reference(tmp_path):
    wrong = [PROCESS[i] for i in (0, 3, 2, 1, 4)]
    r = run(tmp_path, wrong)["reader_review"]
    hit = next(s for s in r["signals"] if s["code"] == "FLOW002")
    assert hit["paragraphs"][0] == 2 and "3" in hit["message"]
    assert "FLOW002" not in codes(run(tmp_path, PROCESS + [
        "The estimates in Step 1 received additional scrutiny.",
        "## Replication", "In Step 1, we chose an independent sample.",
    ]))


def test_gap_and_preview(tmp_path):
    assert not codes(run(tmp_path, [PREVIEW, LEAD, *QUESTIONS]))
    assert "FLOW003" in codes(run(tmp_path, [PREVIEW, *QUESTIONS, LEAD]))
    assert "FLOW003" in codes(run(tmp_path, ["SQ1.Why?", "SQ2.When?", "We ask the following scientific questions."]))
    assert "FLOW003" not in codes(run(tmp_path, QUESTIONS + ["We answered these questions with the panel."]))


def test_hypothetical_preparation_controls(tmp_path):
    for key in ("RC01", "RC08", "RC11", "RC12"):
        case = CONTROLS[key]
        report = run(tmp_path, [case["text"]])
        assert ("FLOW004" in codes(report)) == (case["expected_action"] == "repair")
    assert not codes(run(tmp_path, [
        "Staff created the corrected series. The forecast used the corrected series.",
        "The second team produced the corrected series independently.",
    ]))


def test_interruption_is_a_question_not_a_sentence_quota(tmp_path):
    a = "We wrote two messages."
    b = "The first message described the task. The second gave the response scale."
    assert not codes(run(tmp_path, [a + " " + b]))
    assert "FLOW005" in codes(run(tmp_path, [a + " A separate sample helped us pilot the study. " + b]))
    assert not codes(run(tmp_path, [a + " Both messages used the same language. " + b]))


@pytest.mark.parametrize("parts", [
    ["The next figure identifies the groups.", "The sample changed over time."],
    ["- A control.", "- An intervention.", "- A comparison.", "- A follow-up."],
    ["# Results", "Figure 1. Sampling.", "Table 1. Participants.", "Note. Estimates are weighted."],
    ["~~~python", "Step 3: description.", "Step 1: description.", "~~~"],
    ["Table 2. Results", "A | B", "--- | ---", "Step 3 | 4", "Step 1 | 2"],
    ["An introduction.", "A second sentence.", "# Boundary", "A conclusion.", "A final observation."],
])
def test_retain_independent_units(tmp_path, parts):
    assert not codes(run(tmp_path, parts))


def test_coverage_bound_to_scope_and_version(tmp_path):
    digest = hashlib.sha256("\n\n".join(PROCESS).encode()).hexdigest()
    log = tmp_path / "reviews.json"
    def record(kind, unit, status, sha=digest):
        return dict(kind=kind, unit=unit, status=status, sha256=sha, evidence="P1. Input identified.")
    rows = [record("independent", "Abstract", "completed"),
            record("independent", "Methods", "timed_out"),
            record("self", "Methods", "completed")]
    def assess(paragraphs):
        log.write_text(json.dumps(rows), encoding="utf-8")
        return run(tmp_path, paragraphs, "--label", "Methods", "--review-record", log)["reader_review"]
    r = assess(PROCESS)
    assert r["coverage"] == {"self": "completed", "independent": "timed_out", "scientific": "not_recorded"}
    assert r["records"][0]["match"] == "other_unit"
    rows[1]["status"] = "partial"
    assert assess(PROCESS)["coverage"]["independent"] == "partial"
    rows[1]["status"] = "completed"
    assert assess(PROCESS)["coverage"]["independent"] == "completed"
    changed = assess([PROCESS[0] + " This was a pilot.", *PROCESS[1:]])
    assert changed["coverage"]["independent"] == "stale"
    assert changed["coverage"]["self"] == "stale"
    assert all(t["match"] != "current" for t in changed["records"])


@pytest.mark.parametrize("rows", [None, {}, ["completed"], [
    dict(kind="independent", unit="Methods", sha256="a"*64, status="completed", evidence=" "),
]])
def test_invalid_evidence_is_never_a_verified_pass(tmp_path, rows):
    log = tmp_path / "reviews.json"
    log.write_text(json.dumps(rows), encoding="utf-8")
    r = run(tmp_path, PROCESS, "--review-record", log, expected=1)
    assert r["status"] == "ERROR"


def test_manuscript_reports_locations_without_changing_scan_status(tmp_path):
    md = tmp_path / "draft.md"
    md.write_text("\n\n".join([*QUESTIONS, LEAD]), encoding="utf-8")
    report = json.loads(invoke(SCRIPTS / "manuscript_check.py", md, "--json"))
    assert "FLOW003" in codes(report)
    assert report["reader_review"]["coverage"]["independent"] == "not_recorded"
    assert "FLOW003" in invoke(SCRIPTS / "manuscript_check.py", md)


def test_delayed_identification_and_early_overview(tmp_path):
    contents = [
        "In Step 1, we kept the raw pressure measurements from both instruments.",
        "In Step 2, we set the sampling rate for the two devices.",
        "In Step 3, we calibrated both instruments, Delta and Echo, at the same time.",
    ]
    assert "FLOW006" in codes(run(tmp_path, contents))
    assert "FLOW006" not in codes(run(tmp_path, [
        "We compared Delta and Echo on the same bench.", *contents]))
    assert "FLOW006" not in codes(run(tmp_path, [
        "In Step 1, we checked both instruments.",
        "In Step 2, we calibrated both instruments, cleaned the table and stored the records.",
    ]))


def test_numbered_list_and_legitimate_preview(tmp_path):
    text = ["In Step 1, we made a plan for Step 3.", "In Step 2, we reviewed the plan.",
            "In Step 3, we returned to Step 1 for verification."]
    assert not codes(run(tmp_path, text))
    assert "FLOW003" in codes(run(tmp_path, ["\n".join(QUESTIONS), LEAD]))
    assert "FLOW003" not in codes(run(tmp_path, [*QUESTIONS, "We addressed these questions."]))


def test_record_no_input_requires_manual_review(tmp_path):
    rev = run(tmp_path, PROCESS)["reader_review"]
    assert set(rev["coverage"].values()) == {"not_recorded"}
    assert rev["status"] == "NO_SIGNALS"
    assert not rev["records"]


def test_reader_summaries_cannot_hide_partial_coverage(tmp_path):
    digest = hashlib.sha256("\n\n".join(PROCESS).encode()).hexdigest()
    log = tmp_path / "log.json"
    rows = [dict(kind="independent", unit="candidate", sha256=digest, status=status,
                 evidence="Paragraph 2. Exposure is defined.")
            for status in ("completed", "timed_out")]
    log.write_text(json.dumps(rows), encoding="utf8")
    reply = run(tmp_path, PROCESS, "--review-record", log)["reader_review"]
    assert reply["coverage"]["independent"] == "partial"
    assert [r["status"] for r in reply["records"]] == ["completed", "timed_out"]


def test_scoped_reading_uses_document_order_and_respects_boundaries(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from run_scoped_manuscript_pass import evaluate_delegate_reply

    def evaluate(ids, frozen=False, gap=False):
        blocks = {"a": {"text": PROCESS[1]}, "b": {"text": PROCESS[2]}}
        blocks = {key: blocks[key] for key in ids}
        if gap:
            blocks = {ids[0]: blocks[ids[0]], "heading": {"is_heading": True}, ids[1]: blocks[ids[1]]}
        manifest = [{"block_id": key, "mode": "mutable"} for key in ids]
        if frozen:
            manifest.insert(1, {"block_id": "c", "mode": "frozen"})
        payload = dict(declared_omitted_to_display=[], cross_section_sync_alerts=[],
                       unverified_context_locks=[], revised_blocks=[
                           {"block_id": key, "revised_prose": blocks[key]["text"]}
                           for key in ("b", "a")])
        return evaluate_delegate_reply(payload, None, {}, {"block_manifest": manifest},
                                       "", [], None, "strict_preservation", blocks_by_id=blocks)

    assert "FLOW002" not in codes(evaluate("ab"))
    assert "FLOW002" in codes(evaluate("ba"))
    assert "FLOW002" not in codes(evaluate("ba", frozen=True))
    assert "FLOW002" not in codes(evaluate("ba", gap=True))


def test_explain_shared_observations_before_totals(tmp_path):
    total = "Both conditions across four visits yielded 420 measurements in total."
    common = "We used the initial assessment in both conditions."
    assert "FLOW007" in codes(run(tmp_path, [total, PROCESS[1], common]))
    assert "FLOW007" not in codes(run(tmp_path, [common, total, PROCESS[1]]))
    assert "FLOW007" not in codes(run(tmp_path, [total, "We used different tests in both conditions."]))
    assert "FLOW007" not in codes(run(tmp_path, [total, "# Validation", common]))
    assert "FLOW007" not in codes(run(tmp_path, [total, "Measurements varied between sites."]))


def test_inline_figure_reference_is_prose_but_caption_breaks_chain(tmp_path):
    group = ["We compared both estimates.", "The panel completed both surveys.",
             "Figure 2 shows how we paired the records.", "The pairs used the same dates."]
    assert "FLOW001" in codes(run(tmp_path, group))
    group[2] = "Figure 2. Procedures for paired records."
    assert "FLOW001" not in codes(run(tmp_path, group))


@pytest.mark.parametrize("prefix", ["## Verification\n", "~~~text\nIn Step 9, stop.\n~~~\n"])
def test_markdown_adjacent_prose_keeps_its_source_location(tmp_path, prefix):
    result = run(tmp_path, [prefix + PROCESS[3], PROCESS[1]])
    assert [(r["code"], r["paragraphs"]) for r in result["reader_review"]["signals"]] == [
        ("FLOW002", [1, 2]),
    ]


def test_markdown_tables_and_inline_math_have_different_roles(tmp_path):
    prose = [PREVIEW, "We estimated P(A | B) first.", "The absolute value |x| was small.",
             "The result held across visits."]
    assert "FLOW001" in codes(run(tmp_path, prose))
    for table in ["| Visit | Score |\n| --- | --- |\n| A | 2 |",
                  "Visit | Score\n--- | ---\nA | 2"]:
        assert "FLOW002" not in codes(run(tmp_path, [PROCESS[3], table, PROCESS[1]]))
    text = PROCESS[3] + "\n## Replication\n" + PROCESS[2]
    hit = run(tmp_path, [text, PROCESS[1]])["reader_review"]["signals"]
    assert len(hit) == 1 and "Step 2 precedes" in hit[0]["message"]


@pytest.mark.parametrize("separator", [r"\subsection*{Validation}", r"\section{New \textit{sample}}",
                                       r"\begin{tabular}{c}Score\end{tabular}"])
def test_latex_reader_resets_without_losing_neighboring_prose(tmp_path, separator):
    path = tmp_path / "trial.tex"
    path.write_text(PROCESS[3] + "\n" + separator + "\n" + PROCESS[2] + "\n\n" + PROCESS[1],
                    encoding="utf-8")
    result = json.loads(invoke(SCRIPTS / "manuscript_check.py", path, "--json"))
    hits = result["reader_review"]["signals"]
    assert len(hits) == 1 and "Step 2 precedes" in hits[0]["message"]


@pytest.mark.parametrize("kind", ["heading", "outline", "table", "deleted"])
def test_word_boundaries_preserve_accepted_paragraphs(tmp_path, monkeypatch, kind):
    import zipfile

    monkeypatch.syspath_prepend(str(SCRIPTS))
    from audit_companion_limits import extract_docx_accepted_report
    from manuscript_check import run_manuscript_check

    def para(t, style=""):
        return f"<w:p>{style}<w:r><w:t>{t}</w:t></w:r></w:p>"

    heading = para("Replication", '<w:pPr><w:pStyle w:val="Heading2"/></w:pPr>')
    sep = {"heading": heading, "outline": para("Replication", '<w:pPr><w:outlineLvl w:val="2"/></w:pPr>'),
           "table": "<w:tbl><w:tr><w:tc>" + para("In Step 9, stop.") + "</w:tc></w:tr></w:tbl>",
           "deleted": "<w:del>" + heading + "</w:del>"}[kind]
    path = tmp_path / "trial.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml",
                   '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   '<w:body>' + para(PROCESS[3]) + sep + para(PROCESS[2]) + para(PROCESS[1]) +
                   '</w:body></w:document>')
    rows = extract_docx_accepted_report(path)["paragraphs"]
    assert rows[0] == PROCESS[3] and rows[-2:] == PROCESS[2:0:-1]
    if kind == "table":
        assert "In Step 9, stop." in rows
    result = run_manuscript_check(path)
    hits = result["reader_review"]["signals"]
    assert [h["paragraphs"] for h in hits] == ([[1, 2], [2, 3]] if kind == "deleted" else [[3, 4]])


def test_different_numeric_identifiers_are_not_duplicate_sentences(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from audit_prose_patterns import audit_text

    def repeated(a, b):
        return any(f["code"] == "PROSE001" for f in audit_text(a + "\n\n" + b, "text", {}))
    line = "The community panel archive released its public data for cycle C4 in 2011."
    assert not repeated(line, line.replace("C4", "C5"))
    assert not repeated(line, line.replace("2011", "2012"))
    assert repeated(line, line.replace("archive", "archive,"))
    assert repeated(PREVIEW, PREVIEW)


def test_display_does_not_end_a_study_design(tmp_path):
    before = "Both conditions across four visits yielded 420 measurements in total."
    after = "We used the initial assessment in both conditions."
    path = tmp_path / "trial.tex"
    path.write_text("\n\n".join([before, r"\begin{figure}\caption{Protocol}\end{figure}", after]),
                    encoding="utf-8")
    result = json.loads(invoke(SCRIPTS / "manuscript_check.py", path, "--json"))
    assert "FLOW007" in codes(result)


def test_display_caption_does_not_erase_an_earlier_total(tmp_path):
    total = "Both conditions across four visits yielded 420 measurements in total."
    common = "We used the initial assessment in both conditions."
    for caption in ("Figure 1. Experimental protocol.", "Table S1. Sampling."):
        assert "FLOW007" in codes(run(tmp_path, [total, caption, "| A | B |\n| --- | --- |", common]))
        assert "FLOW007" not in codes(run(tmp_path, [total, caption, "## Replication", common]))


def test_prose_repeats_distinguish_signed_fractional_values(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from audit_prose_patterns import audit_text

    phrase = "The reported coefficient in this adjusted model was {}."
    for first, second in [("−.52", "+.52"), ("-.52", ".52"), (".52", "52"), ("−0.52", "+0.52")]:
        findings = audit_text(phrase.format(first) + "\n\n" + phrase.format(second), "text", {})
        assert not any(f["code"] == "PROSE001" for f in findings)


@pytest.mark.parametrize("marker", ["{})", "({})", "{}."])
def test_list_markers_do_not_hide_repeated_sentences(monkeypatch, marker):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from audit_prose_patterns import audit_text

    def duplicate(left, right):
        text = f"{marker.format(1)} {left}\n{marker.format(2)} {right}"
        return any(r["code"] == "PROSE001" for r in audit_text(text, "draft", {}))

    sentence = "We recorded the same outcome in four districts during 2014."
    assert duplicate(sentence, sentence)
    assert not duplicate(sentence, sentence.replace("2014", "2015"))
