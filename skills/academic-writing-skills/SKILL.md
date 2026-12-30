---
name: academic-writing-skills
description: Frame and outline academic papers, plan and revise connected paragraphs, and align claims with evidence across manuscript sections, abstracts, supplements, references, and reviewer responses. Use for scoped drafting, substantive revision, proofreading, or cross-file integration. Preserve the author's research goal, terminology, clear wording, and inference limits; scale checks to the requested passage, section, or submission package. Works on manuscripts in any language; prefer the zh-tw or zh-cn entry when the user writes in Chinese.
---

# Academic Writing Skills

## Governing Principle

Preserve the authors' evidence, intended meaning, and locked decisions while making the scholarly argument clear, reproducible, internally consistent, and no stronger than the evidence permits. Never invent results, mechanisms, citations, metadata, analyses, or field requirements.

Treat a manuscript as an evolving evidence system, not isolated prose. Follow the author's writing sequence, reopening earlier sections whenever later evidence changes them.

## Route the Task

Before editing, identify: requested action (plan, draft, review, revise, proofread, certify readiness); artifact scope (sentence through submission package) separately from change impact and available sources; study archetype/design and review maturity; active files vs historical references; user-locked wording/facts/terminology/decisions; and edit vs diagnosis-only permission.

| Request scope | Default mode | What runs (skip the rest) |
|---|---|---|
| Single sentence or paragraph edit | Zero-setup lightweight | Edit only the requested unit; check local meaning, flow, and cited terms; after a content, order, or connective change, run the after-edit ripple check; zero setup files created |
| Core section or chapter pass | Scoped lightweight (+ Blueprint for new drafts) | Use `scripts/build_context_envelope.py` when editing mid-paper or delegating; no whole-paper audit |
| Full manuscript or revision package | Managed-project + four passes | Full alignment, cross-file sync, `scripts/manuscript_check.py`, and pre-delivery checks |

Use **lightweight mode** for bounded text work and **managed-project mode** for full-manuscript integration, companion coordination, or release certification. Reuse an existing managed context for local work without turning a paragraph edit into a whole-paper audit. Route checks via [lifecycle-and-routing.md](references/lifecycle-and-routing.md).

**Edit Scope ≠ Context Anchor Scope (`Agent A → Agent B` Scoped Handoff Contract):** lightweight mode bounds *write permission*, never *architectural context*. Whenever checking or revising a mid-paper section or when the primary session (`Agent A`) delegates a bounded pass to a subagent, plugin, or external CLI (`Agent B`), build a deterministic spine envelope via `scripts/build_context_envelope.py` (or run `scripts/run_scoped_manuscript_pass.py`) instead of an ad-hoc summary; pass `--readers` so the other agent writes for the same readers, and `--exemplar-profile` when calibrating from a project exemplar profile; keep writes locked to target units and verify returned prose with `scripts/verify_delegate_numbers.py` and `scripts/audit_candidate_text.py` before adoption.

In managed-project mode or project terminology work, follow [state-and-authority.md](references/state-and-authority.md): reuse existing state, run `scripts/init_manuscript_state.py` only when sustained coordination lacks a record (never for one-off edits or new turns), read confirmed terminology before writing, separate new suggestions from confirmed choices, and distinguish scan results from vocabulary completeness.

## Confirm Venue Direction, Format, and Style

**Before drafting or changing the content of any prose, one paragraph included, state the intended readers in one line: who they are, what they know, and what they do not.** Choose them by where the paper is going, not by its topic, and ask when two plausible readerships would need different text ([audience-contract.md](references/audience-contract.md)). For venue-directed planning, substantive restructuring, display/reference formatting, or submission checks, confirm target journal, article type, audience, and stage using the **Venue Profile** in [overlay-contract.md](references/overlay-contract.md) and the 6-archetype **Audience & Reading-Budget Contract** in [audience-contract.md](references/audience-contract.md). Reuse current profiles, verify changed official requirements, keep advice provisional without a selected venue, and do not trigger journal reselection on grammar-only edits. Use ABM examples as source-grounded reasoning aids, not universal templates. When drafting or restructuring for a field, load its section of [field-writing-profiles.md](references/field-writing-profiles.md) (computer science, water resources, or a fill-in profile for any other field). To calibrate style from 3–5 comparable articles—using proactive open-access discovery when fewer than 3 are supplied—load [exemplar-style-calibration.md](references/exemplar-style-calibration.md) (official venue rules always override exemplars).

For extended outlines or requested summary, rebuttal, or display demonstrations, consult [professor-teaching-cases.md](references/professor-teaching-cases.md) (author-supplied examples first; readable topic sentences with attached citations and evidence needs); never load all examples or expand grammar-only edits into section reviews.

## Follow the Manuscript Lifecycle

Map work without forcing final article order to equal writing order: (1) project authority, archetype, venue; (2) extended outline, Introduction, gap, questions, contribution; (3) study context, data, theory, Methods; (4) Results from verified analyses/displays/evidence; (5) Discussion, alternatives, implications, limitations, future work; (6) Conclusion from stabilized evidence map; (7) title, Abstract, highlights, summaries; (8) references, parallel SM, metadata, submission files; (9) release checks on exact deliverables.

At every stage, test alignment both **top-down** (gap → question → method → expected evidence) and **bottom-up** (evidence → result → interpretation → contribution and summary claim), consulting [lifecycle-and-routing.md](references/lifecycle-and-routing.md) for gates, review maturity, and change-impact classes. Load section guides only for the active reader function or affected dependency:

- [introduction-and-study-context.md](references/introduction-and-study-context.md): section functions and content placement without fixed paragraph counts (bounded language edits use local prose checks).
- [methods-and-assumptions.md](references/methods-and-assumptions.md): study-as-subject and role-before-detail order; distinguish value/rule provenance, application assumptions, and validation evidence; treat hypothetical examples as reasoning aids only.
- [results-and-explanation.md](references/results-and-explanation.md): guided 5-step non-specialist Results arc, macro-to-micro and shallow-to-deep progression, display orientation, immediate "so what", hypothesis/`SQ`/goal closure, supported vs programmed mechanisms, [joint-answer plan](references/results-and-explanation.md#plan-the-joint-answer-before-rewriting) before cross-display rewrites, and current-evidence checks on proposed interpretations.
- [discussion-and-limitations.md](references/discussion-and-limitations.md): interpretation vs extension-analysis mode, sensitivity boundaries, and constraint-first limitations.
- [conclusion-and-abstract.md](references/conclusion-and-abstract.md): recover current goal, work, comparisons, and scope before summarizing; preserve clear author wording and separate study identity from findings.
- [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md): final-size legibility, captions/notes, parallel SM, numbering, and project formatting.

Run the conditional chapter-closure blind-spot check in [lifecycle-and-routing.md](references/lifecycle-and-routing.md) at chapter completion or substantial revision (never for grammar-only edits or claiming exhaustive discovery of unknown unknowns). Bounded reads never authorize wider edits.

## Draft from Explicit Writing Contracts

Before drafting, specify reader function, narrowest defensible claim, authorized evidence and numeric salience ([evidence-value triage](references/results-and-explanation.md#pre-writing-evidence-value-triage-and-displayprose-division-of-labor) for prose vs display/SM division), non-speculative development, and next-paragraph bridge; run the scoped pre-draft logic check in [universal-integrity.md](references/universal-integrity.md).

For a **new Introduction, multi-paragraph core section draft, or substantive section reorganization** (excluding grammar-only repairs, single-paragraph local revisions, and explicit immediate full-prose requests), output a **Pre-Draft Alignment Blueprint** and **pause for author confirmation** first:

1. **First-sentence extended outline:** numbered topic sentences tracing broad problem and grouped prior work to the specific gap and study response.
2. **Paragraph blueprint (`WHAT / WHY / HOW`):** per paragraph state reader function (`WHAT`), rationale (`WHY`), analytical execution (`HOW`), narrowest core claim, authorized evidence, inference boundary/nonclaim, and bridge; for Results, add the Macro-to-Micro / Shallow-to-Deep ladder linking displays/subsections to Hypothesis/`SQ/RQ`/Overarching Goal plus a two-stage evidence-value triage.
   After confirmation, expand one paragraph at a time with [outline-to-paragraph.md](references/outline-to-paragraph.md): choose the paragraph pattern, note each sentence's job, then write. Explain a display only at its first encounter, and close each result unit on its meaning and the question it answers.
3. **Host-journal register & guest-term first-use table:** identify core readership and list borrowed cross-disciplinary, AI/LLM, or statistical terms with first-use location, functional role, and directional meaning; cut unexplainable jargon.

When the author requests a rewrite preview of an overloaded empirical draft (`Mode R`), emit a non-mutating `.md` preview with a display-omission reconciliation ledger and downstream (`Abstract`, `Highlights`, `Discussion`, `Conclusion`) `Class B` sync checklist; prune numbers only during `plan`, `draft`, or authorized substantive `revise` (`proofread` and advisor-locked drafts preserve verified numbers). Never polish a paragraph into fluency if its function, evidence, or placement fails contract and neighbor checks.

- **Comment/selection edits:** follow [comment-scoped-revision.md](references/comment-scoped-revision.md) (verify selection/thread, separate reading from editing scope, check concern resolution separately from wording change, neither expand selections to whole paragraphs nor shrink broader heading-anchored instructions).
- **Substantive drafting or formatted edits:** read [execution-and-acceptance.md](references/execution-and-acceptance.md) **before drafting** for reader routes, caption/body/SM allocation, primary-comparison preservation, and linked stage records (concise locally; expanded at chapter/full-review boundaries).
- **Reader continuity & comprehension:** make sentence-to-sentence flow a priority gate before the first handoff and after any substantive revision; apply [workflow handoff test](references/prose-and-citation-editing.md#workflow-handoff-test) and [discussion-and-limitations.md](references/discussion-and-limitations.md) constraint-vs-defect triage (skip expanded gates on grammar-only local edits). Supply minimum domain context at point of use, and load [independent-reader-review.md](references/independent-reader-review.md) for explicit readability audits, concept-heavy sections, or repeated comprehension failures (never treat AI readers as human validation).
- **After-edit ripple check.** A paragraph can improve while the paper around it breaks. For any edit that changes content, order, or a connective, follow [structure-and-flow-review.md](references/structure-and-flow-review.md): note what the passage receives and delivers, reread it with the previous and next paragraphs, and search the manuscript for text that depended on the old wording. Report dependencies outside the permitted edit instead of editing them silently. Copy the file (for LaTeX, the folder) before editing, then run `scripts/audit_revision_coherence.py` on both versions and judge every sentence in its reread list; its pattern cues miss most changes of meaning.
- **Revision across requests.** When the author keeps revising a paper, follow [revising-across-requests.md](references/revising-across-requests.md). End each edit with a *Still to change* list of text elsewhere that no longer agrees, and carry open items into the next request until they are applied or declined. In a new session, look for `revision_notes.md` or the project record first. Use the same guide for a rename, a replaced number, text that sounds like AI, a paraphrase, and the consistency pass before a full review.
- **Deep structure review.** When asked about logic, structure, or flow, or when reviewing a section or full draft, complete the five readings in [structure-and-flow-review.md](references/structure-and-flow-review.md) before polishing sentences, in the manuscript's own language.
- **Paragraphs and reader review.** On substantive work, read the opening sentences as an outline. Name each paragraph's job and trace how its evidence supports its point and prepares the next paragraph. Restore connections lost in splitting or reordering. Keep purposeful short paragraphs. Explain the unresolved question before the study plan and essential inputs before their use. Distinguish `PASS` on automated checks from `reader_review` and report what each reader actually covered.

## Apply Universal Integrity Gates

Assess applicability within requested scope and dependencies without rerunning whole-paper checks for local edits:

1. **Authority & Contract:** derive facts from identified sources (never formatting/old drafts); preserve locked gap, task, questions, outcomes, contribution, and nonclaims unless semantic change is authorized.
2. **Alignment & Method–Evidence:** connect affected questions to methods, evidence, substantive answers, and assumption bounds.
3. **Claim Scope:** distinguish direction, magnitude, uncertainty, significance, equivalence, causation, mechanism, prediction, and generalizability.
4. **Cross-Artifact, Version & Release:** propagate material edits across artifacts; keep one active release; never mark `FINAL`, `VERIFIED`, or `SUBMISSION_READY` with high-severity blockers or unresolved required sources.
5. **Prose Integrity:** keep one term per concept, verify cross-disciplinary comprehension and noun-chain clarity via [prose-and-citation-editing.md](references/prose-and-citation-editing.md), separate necessary technical repetition from avoidable repetition, and preserve flow without synonym rotation.

See [universal-integrity.md](references/universal-integrity.md) for full rules and four-pass criteria.

## Select Study-Design Adapters & Overlays

Load applicable sections of [study-design-adapters.md](references/study-design-adapters.md) by design (quantitative/survey, experiment/quasi-experiment, qualitative, mixed methods, computational/simulation, AI/LLM, synthesis/meta-analysis, conceptual/methods/data papers); combine for hybrids and treat checks as evidence questions.

Before applying any domain skill, reviewer rubric, professor checklist, reporting standard, or journal guide, read [overlay-contract.md](references/overlay-contract.md) and classify rules as study-design requirement, domain convention, reviewer preference/tone, venue requirement, or project-specific fact/decision. Never promote overlay rules into universal rules, and preserve evidence and ethics over conflicting overlays. Load confirmed project/lab overlays only alongside these universal gates (keeping filenames, preferences, and tier schemes isolated), verify named overlays are installed/supplied before claiming execution, and never invent missing house rules.

## Handle Reviewer Responses

For rebuttals, response-to-reviewers, or advisor-edited response drafts, follow [reviewer-response-workflow.md](references/reviewer-response-workflow.md): align comment ledger, response order, evidence, cross-references, and formatted checks while keeping reviewer-facing prose, manuscript/SM edits, and internal advisor replies distinct. First substantive responses must state the change, evidence, interpretation, manuscript effect, and remaining boundary.

## Control Material Changes

Classify every change before editing:

- **Class A — semantic contract:** gap, task, question, outcome, contribution, causal/validation framing (reopens full chain + summaries)
- **Class B — evidence or method:** data, sample, model, analysis, numbers, figures, tables, limitations (reopens affected methods, results, visuals, SM, summaries)
- **Class C — metadata:** authors, affiliations, funding, roles, declarations, links (reopens all submission artifacts and metadata)
- **Class D — surface:** grammar, punctuation, formatting, local clarity without scientific change (requires semantic diff + formatted check)

Run protected-context checks and post-change diffs before any global replacement across equations, field codes, citations, XML, or metadata.

## Use Deterministic Audits as Evidence, Not Judgment

Use bundled scripts when relevant in managed workflows (inspect every match in context; clean script output never replaces substantive reading):

- `scripts/manuscript_check.py`: unified doctor routing prose, `.docx` OOXML, tables/captions, LaTeX/BibTeX, state/consistency, and triad audits by extension and `--stage`
- `scripts/audit_manuscript_state.py`: validate state completeness, source links, question alignment, dimension coverage, and release blockers
- `scripts/audit_text_consistency.py`: extract supported text and scan locked strings, prohibited variants, and fact conflicts
- `scripts/audit_prose_patterns.py`: report duplication, repeated openings/phrases, stock phrasing, candidate word overuse, display-linked numeric overload (`PROSE018`), CJK cadence/opener uniformity (`PROSE027`), cross-paragraph concession crutches (`PROSE023`), hollow synthesis tails (`PROSE024`), tricolon density (`PROSE025`), and uniform paragraph blocks (`PROSE026`) without claiming AI authorship
- `scripts/audit_epistemic_diff.py`: compare before/after text for unauthorized causal/modal strength shifts (`EPIST001`–`EPIST002`), negation flips (`EPIST003`), and numeric/citation/direction drift (`EPIST004`) during de-AI rewrites
- `scripts/audit_revision_coherence.py`: `compare` lists unchanged sentences to reread against an edit, plus a few pattern cues (`COHER001`–`COHER008`, `COHER010`–`COHER013`: renamed terms, changed headings, changed table cells, changed captions, equations or references, lost antecedents, changed relations, stale values, lost definitions, counts, pointers, reordering, repetition); `outline` extracts the section and paragraph skeleton; full cues in English and Chinese, language-neutral cues elsewhere
- `scripts/audit_candidate_text.py`: scan exact proposed passage against active terminology, forbidden variants, and prose profile and record hash
- `scripts/build_context_envelope.py`: build deterministic architecture spine and bounded context envelope (with read-only `.paper/`, state, and dependency locks)
- `scripts/verify_delegate_numbers.py`: verify `strict_preservation` or `curated_salience` numeric provenance, polarity, omitted-display accounting, and `Class B` orphan alerts
- `scripts/run_scoped_manuscript_pass.py`: run/verify bounded cross-agent passes (`agy`, `codex`, `claude`, `command`, `envelope-only`) with dual-channel JSON isolation
- `scripts/apply_verified_pass.py`: fail-closed write-back of `PASS*`-verified edits into `.docx` (Track Changes default), `.tex`, or `.md`
- `scripts/init_writing_ledger.py` & `scripts/audit_handoff.py`: opt-in `.writing/<stem>.ledger.json`/`<stem>.outline.md` and scope-dependent hash logs (`COVERAGE_COMPLETE` ≠ certification)
- `scripts/audit_revision_triad.py`: verify Clean Revision, Track-Change Final, and Response Document parity (`working-draft` or `final`)
- `scripts/audit_docx_structure.py`: inspect Word OOXML tracked changes, authors, comments, parent-linked replies, fields, and placeholders
- `scripts/audit_citations.py`: run bidirectional in-text citation vs. References reconciliation across `.docx` and `.md` manuscripts (Author-Year and numeric styles)
- `scripts/audit_companion_limits.py`: check Highlights (`<= 85` chars), Abstract word caps, caption sync, `-$40K` formatting, CSV `available`/`NA`, subscale steps, `COMP007`–`COMP010`
- `scripts/audit_figure_style.py`: lint Matplotlib scripts, PNG widths, and exported PDF vector fonts for baked-in titles, inside legends, glyph traps, colliding ticks, axis drift, in-figure `Note:` or `Panel A/B` headers (`FIG007`), `< 11 pt` micro-text (`FIG008`), `.bar_label()` clutter (`FIG009`), and `/Type3` bitmap PDF fonts (`FIG010`)
- `scripts/run_regression_tests.py`: verify audit scripts against bundled failure cases

## Gate the Exact Candidate & Run Four Passes

Freeze the exact post-edit candidate (never review stale drafts or unrelated project history), check against writing contract, locked meaning, adjacent paragraphs, citations/references, terminology, forbidden variants, repetition, and stock phrasing (using [prose-and-citation-editing.md](references/prose-and-citation-editing.md) for flow/dash/two-way reference reconciliation and [banned_words.md](references/banned_words.md) for substantial drafts/rebuttals/audits, treating hits as contextual diagnostics), resolve or record explicit retention reasons, and record the checked hash. Record located reader, caption, layout, venue, and identity checks in [execution-and-acceptance.md](references/execution-and-acceptance.md) before first handoff; any post-gate edit invalidates verification. Never report `academic-writing-skills` passed on uninspected or stale text.

For whole-paper or package review (or unit + dependencies on substantial sections), run four distinct passes—(1) **Argument and structure**, (2) **Evidence and scope**, (3) **Scholarly writing** (never infer AI authorship from style), and (4) **Delivery integrity** (including spoken-reading test)—fixing material issues and re-checking affected upstream and downstream passes.

## End Every Check with a Functional-Completeness Retrospective

Before reporting completion, verify within agreed scope: (1) lifecycle stage and artifacts covered; (2) locked meaning and authority sources respected; (3) questions, methods, results, interpretations, limitations, and summaries aligned; (4) relevant adapters/overlays applied without universalizing them; (5) upstream/downstream/companion change-impact scan completed; (6) unknowns, unavailable sources, waivers, and blockers listed; (7) deterministic/structural/visual checks and limits stated; (8) exact deliverable inspected; (9) exact post-edit candidate passed project profile or exceptions recorded; (10) multi-artifact/submission work passed all items of the **Ten-Point Anti-Miss Pre-Delivery Ledger** in [execution-and-acceptance.md](references/execution-and-acceptance.md). Label each status (**checked**, **not applicable**, **outside requested scope**, **source unavailable/unverified**); consult [reviewer-red-team-and-release.md](references/reviewer-red-team-and-release.md) for negative-space tests, severity, and readiness criteria.

## Work with Formatted Files & Report the Outcome

Follow [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md), run `scripts/audit_companion_limits.py` (and `scripts/audit_figure_style.py` when `.py`, `.png`, or `.pdf` figures are in scope; inspect `.svg`/`.docx` with format-specific checks), and log rendered checks in [execution-and-acceptance.md](references/execution-and-acceptance.md) when tables or figures are present (use dedicated docx/xlsx/pptx/pdf skills for format rendering and visual inspection; start common charts, simple flow diagrams, and three-line tables from `assets/figure_kit.py` with the closest field file in `assets/figure_specs/`; use `assets/publication_figure_template.py` for custom `(a)`/`(b)` charts, and route complex multi-domain plots/tables, 4-step hybrid concept/architecture diagrams, or talk sequences to `technical-visual-explainer` paired with `diagram-design`; skip table-wide audits for narrow prose edits). Lead final reports with readiness and remaining blockers, stating changes vs preserved elements, Class A–D impact on meaning/evidence/numbers/citations/metadata, checked vs unverified gates, unresolved waivers, and the retrospective outcome—never call partial reviews final.
