# Usage Guide

This guide contains the optional detail removed from the main README. Most
users can start with the task prompts on the repository front page. Every
example below is platform-neutral: it names the skill in ordinary text instead
of relying on a client-specific invocation prefix.

[繁體中文](./USER_GUIDE.zh-TW.md) | [简体中文](./USER_GUIDE.zh-CN.md)

## Choose a skill

Use the `academic-writing-skills` skill to plan, draft, revise, synchronize,
or prepare submission materials. Use the `paper-review` skill when you want a
review-only assessment. A review request does not authorize file editing.

Choose one language entry per capability rather than loading all three at once. For manual folder installs, pair a review entry with the same-language writing entry. Chinese entries localize the guidance rather than translating your manuscript automatically, and English word-pattern audits check English prose rather than Chinese grammar.

## What to provide

| Task | Useful input |
|---|---|
| Outline | Purpose, gap, questions, methods, available evidence, target venue, and claims the paper must not make |
| Draft or revision | Approved outline, authorized sources or results, locked terminology, and adjacent text |
| Scientific review | Exact active manuscript, figures, tables, supplement, and intended review stage |
| Revision-round check | Current manuscript, prior comments, response letter, and prior version when available |
| Submission check | Exact submission files, current venue requirements, and metadata |

For work involving several files or versions, add this header to your prompt:

```text
TASK: [plan / draft / revise / review / submission check]
ACTIVE FILES: [exact versions to review or change]
AUTHORITY SOURCES: [results, data, code, approved outline, or decisions that control conflicts]
LOCKED DECISIONS: [wording, numbers, questions, or claims that must not change]
NONCLAIMS: [interpretations or conclusions the manuscript must not make]
TARGET / STAGE: [venue and developmental / substantive / integration / submission]
```

Use `developmental` for an outline or incomplete draft, `substantive` when the
core scientific content exists, `integration` for a complete draft and its
companion files, and `submission` only for the exact release package.

An editable source or DOCX is best for revision. A legible PDF is sufficient
for review-only work. Add standalone displays or supplements when they are not
fully readable in the manuscript. Provide source papers for exact citation
checks, code or data for reproducibility checks, and the current journal guide
for venue-specific formatting.

## More prompt examples

### Build an extended outline

```text
Use the academic-writing-skills skill to build an extended outline from the attached
materials. Establish the gap, research questions, methods, available evidence,
intended contribution, and nonclaims. For every planned paragraph, specify its
function, claim, authorized evidence, inference limit, and bridge. Do not draft
the full manuscript yet.
```

### Draft a section

```text
Use the academic-writing-skills skill to draft Section 2.3 from the approved outline
and supplied sources. Preserve all locked terms, numbers, and citations. Check
each paragraph's claim, evidence, development, and connection to adjacent text.
```

### Check terminology and flow

```text
Use the academic-writing-skills skill to revise this section for terminology
consistency, avoidable nontechnical repetition, stock phrasing, and paragraph
flow. Protect necessary technical repetition and do not change scientific
meaning, numbers, citations, or claim strength.
```

### Apply selected review comments

```text
Use the academic-writing-skills skill to implement review items 1, 3, and 5. Keep items
that require a missing source or author decision open, and propagate each
material change to every affected section, display, supplement, Abstract, and
Conclusion.
```

### Verify a revision round

```text
Use the paper-review skill to compare the current manuscript with the reviewer
comments, response letter, and prior version. Classify each issue as resolved,
partial, open, regressed, waived, new, or not verifiable. Do not treat the
response letter alone as proof that every affected file was updated.
```

### Check a submission package

```text
Use the paper-review skill at submission stage on the exact manuscript, supplement,
figures, tables, highlights, cover letter, declarations, and metadata. Identify
release blockers and mark the package SUBMISSION_READY only if the exact files
support that status.
```

## Section guides

`academic-writing-skills` selects the relevant section module from your request
and manuscript automatically; you do not need to load every guide manually.

| Work | Relevant guidance |
|---|---|
| Framing, outline, Introduction and study context | [Lifecycle](../skills/academic-writing-skills/references/lifecycle-and-routing.md) and [Introduction/context](../skills/academic-writing-skills/references/introduction-and-study-context.md) |
| Methods, data and assumptions | [Methods and assumptions](../skills/academic-writing-skills/references/methods-and-assumptions.md) |
| Results, Discussion and Limitations | [Results](../skills/academic-writing-skills/references/results-and-explanation.md) and [Discussion/limitations](../skills/academic-writing-skills/references/discussion-and-limitations.md) |
| Conclusion and Abstract | [Study identity, synthesis and compression](../skills/academic-writing-skills/references/conclusion-and-abstract.md) |
| Figures, tables, SM and references | [Displays/SM](../skills/academic-writing-skills/references/figures-tables-and-supplements.md) and [prose/citations](../skills/academic-writing-skills/references/prose-and-citation-editing.md) |
| Reviewer response and revision alignment | [Response workflow](../skills/academic-writing-skills/references/reviewer-response-workflow.md) |

## Review stages

| Stage | Purpose |
|---|---|
| Developmental | Structure, gap, questions, and planned evidence in an outline or incomplete draft |
| Substantive | Scientific validity, methods, evidence, interpretation, and reproducibility |
| Integration | Cross-section and cross-file consistency in a complete draft |
| Submission | Release readiness of the exact files to be submitted |

## Automatic review modules

`paper-review` selects the smallest sufficient set of technical references
from the paper itself. Users do not need to choose modules manually.

Available coverage includes:

- equations, notation, and derived-display provenance;
- surveys, psychometrics, CFA, SEM, mediation, and multi-group comparison;
- simulation, ABM, ML, GenAI, LLMs, and synthetic respondents;
- water resources, coupled human-natural systems, policy, and uncertainty;
- flood risk, hydrodynamics, catastrophe modeling, exposure, vulnerability,
  and loss; and
- prior-comment and revision-round regression checks.

A keyword or study-area mention alone does not activate a module. An
advisor-strict or project-precedent overlay is used only when that context is
explicitly requested or confirmed.

## Long-running projects

One-off edits need no setup. Repeated, multi-file projects can initialize a
manuscript state:

```bash
python skills/academic-writing-skills/scripts/init_manuscript_state.py manuscript_state.json
```

The state records active artifacts, authority sources, locked wording, facts,
terminology, decisions, open issues, and release checks. It is not a memory of
every wording choice.

Useful diagnostics (start with `manuscript_check.py` for an automatic one-command audit):

With `manuscript_check.py`, pass a complete caption list with `--companion`. Use `--supplement` for independent UTF-8 text indexes or extracts (.txt, .md, .markdown, .tex). This checks text formatting without matching every caption to the main paper. Verify that each cited item actually supports the claim separately.

```bash
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --supplement index.txt extracts.md --json
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --stage draft
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --stage submission --project-root . --require-analysis-audit  # empirical; use --analysis-waiver "not-applicable: <reason>" for non-empirical work
python skills/academic-writing-skills/scripts/audit_manuscript_state.py manuscript_state.json
python skills/academic-writing-skills/scripts/audit_text_consistency.py manuscript_state.json
python skills/academic-writing-skills/scripts/audit_prose_patterns.py manuscript_state.json
python skills/academic-writing-skills/scripts/build_context_envelope.py manuscript.docx --target "4.2" --mode revise --output workdir/context_envelope.txt
python skills/academic-writing-skills/scripts/run_scoped_manuscript_pass.py --manuscript manuscript.docx --target "4.2" --preset revise --backend envelope-only --workdir workdir --json
python skills/academic-writing-skills/scripts/apply_verified_pass.py --manuscript manuscript.docx --workdir workdir --json
python skills/academic-writing-skills/scripts/verify_delegate_numbers.py --mode curated_salience --before before_passage.txt --reply-json delegate_reply.json --spine workdir/spine.json --json
python skills/academic-writing-skills/scripts/audit_docx_structure.py manuscript.docx
python skills/academic-writing-skills/scripts/audit_companion_limits.py --highlights highlights.txt --abstract abstract.txt --tex manuscript.tex --bib references.bib --docx-tables manuscript.docx
python skills/academic-writing-skills/scripts/audit_revision_triad.py --clean-revision manuscript.docx --response response.docx --stage final
python skills/academic-writing-skills/scripts/audit_figure_style.py figure_script.py figure.png
python skills/academic-writing-skills/scripts/run_regression_tests.py
```

These scripts surface candidates for contextual review; they do not determine
that prose was AI-generated or that a technical term is overused.

## Boundaries

- The skills do not invent assumptions, analyses, results, citations,
  mechanisms, thresholds, reviewer preferences, or metadata.
- Technical terms are protected from cosmetic synonym rotation.
- AI-like prose patterns are editing diagnostics, not proof of authorship.
- A response letter is not proof that a revision appears in every affected
  file.
- The plugin complements source verification, statistical software, reference
  managers, rendering, and tracked-change tools rather than replacing them.

## Testing

```bash
python -m pytest tests/ -q
python skills/academic-writing-skills/scripts/run_regression_tests.py
```

<a id="before-and-after-walkthrough"></a>
## Worked before-and-after example (synthetic)

Suppose you submit a hydrology/adaptation study that evaluates synthetic survey outputs from an LLM alongside field survey waves.

1. **Before writing prose (`Pre-Draft Alignment Blueprint`):** Instead of drafting straight into prose, `academic-writing-skills` pauses and shows:
   - **Paragraph blueprint (`WHAT / WHY / HOW`):** Move 1 (Watershed risk & survey cost) -> Move 2 (Route-grouped prior work: statistical projections vs mechanistic ABMs, strengths and limits) -> Move 3 (Bounded gap in multi-wave community updating) -> Move 4 (Augmented-prompt evaluation + `SQ1–SQ2` with explicit nonclaims against individual clinical/behavioral replacement).
   - **Host-register & guest-term onboarding:** First mention of `zero-shot LLM` explains it functionally as a general-purpose text model prompted with anonymized household records without parameter retraining.
2. **Claim, transition, and display tightening:** Replaces *"In today's rapidly evolving landscape... LLM agents accurately replicate human behavior (`RMSE = 0.04`) and can replace field surveys"* with *"While multi-wave household surveys track storm-driven insurance shifts, repeating them across changing basins is costly; under the history-augmented prompt (which also lengthens the input prompt) on N = 840 households, Wave 2 group-mean error reached 0.04 on the 0–1 scale, whereas individual change errors lagged a zero-change carry-forward baseline and cannot replace field surveys."*
3. **Four representative Before/After displays (`./images/examples/`):** Standalone `*_before_en.png` and `*_after_en.png` pairs built with `assets/publication_clean.mplstyle` (`pdf.fonttype: 42`) and `assets/publication_figure_template.py` showing minimalist Open L-axes (`top=False`, `right=False`, `grid=False`), large `13–15 pt` typography without micro-text (`FIG008`), translucent CI bands with white-haloed markers, `(a)` / `(b)` + group panel labels without baked titles or in-figure `Note:` text (`ex1_multipanel_*_en.png`), threshold-tick bar plots with CV dots without `.bar_label()` clutter (`FIG009`, `ex2_threshold_*_en.png`), every point plus a median mark for >10 pre-grouped scenarios with compatible data (`-$40K` formatting; dot plot or table when ungrouped, `ex3_distribution_*_en.png`), and `Table 1.` with grouped spanner headers, bold best metric, `N`, `95% CI`, and concise `Note.` (`ex4_table_*_en.png`), plus LaTeX (`booktabs`, vector Type-42 `.pdf` checked by `FIG010`), Word (`.docx`) templates, and routing of complex multi-domain plots/tables or 4-step hybrid diagrams to [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer) (crediting [PaperDraw](https://github.com/xzx34/PaperDraw), [figures4papers](https://github.com/ChenLiu-1996/figures4papers), and [SciencePlots](https://github.com/garrettj403/SciencePlots)).
4. **Guided 5-Step Results Arc (macro-to-micro, shallow-to-deep):** Before reporting `RMSE = 0.041` vs `0.29`, open with what the test asks, explain in plain words what Figure 2A/B compare and which direction is lower error, present aggregate trends before individual transitions, add an immediate "so what", and close on Hypothesis 1 / `SQ1` / the study's overarching goal.
