---
name: paper-review
description: Conduct reviewer-style, evidence-safe reviews of academic manuscripts across disciplines using progressive method, domain, review-round, and optional reviewer overlays. Use when the user asks for a critique, scientific review, priority comments, top-to-bottom review, revision-round assessment, prior-comment regression check, or review memo rather than ordinary drafting. Infer the smallest applicable module set from the conversation and manuscript; ask only when unresolved domain or review-profile ambiguity would materially change the review. Includes optional psychometrics and SEM, computational and LLM, water and CNHS, flood and hydrodynamics, and strict advisor or PI internal review modules.
---

# Paper Review

## Use the Manuscript-Integrity Base

Use `academic-writing-skills` as the manuscript-integrity base for lifecycle, evidence, prose, change-impact, and release checks. Apply this skill as a reviewer orchestrator that selects only the method, domain, review-round, venue, or reviewer modules needed for the manuscript.

Do not edit the manuscript unless the user authorizes revision. A request to review, critique, comment, or assess a round is non-mutating. Use the appropriate document or PDF skill for extraction, comments, tracked changes, and visual rendering.

## Establish the Review Basis

Identify:

- manuscript and companion artifacts in scope
- review-only versus authorized revision
- manuscript archetype, study design, lifecycle stage, and intended venue
- main questions, outcomes, methods, evidence, and claimed contribution
- prior draft, prior comments, responses, and round label when supplied
- candidate method, domain, venue, reviewer, and project overlays
- unavailable sources or ambiguities that could change the review standard

Prefer an explicit review round. If none is supplied, use `developmental`, `substantive`, `integration`, or `submission`; do not infer R1–R4 from prose quality, filename, or comment count.

Read [overlay-contract.md](references/overlay-contract.md) before applying optional modules. Read [round-calibration.md](references/round-calibration.md) only when review maturity or cross-round progress is in scope.

For a supplied rubric, coded check report, or version-comparison review, use [review-checklist-and-cases.md](references/review-checklist-and-cases.md) to record applicable checks and evidence-backed repairs. It adds traceability and worked cases, not another mandatory full-paper pass.

## Select Modules Progressively

Infer candidate modules from the current conversation, title, Abstract, questions, Methods, tables, figures, equations, and supplement. Select the smallest set that covers the actual study. State the selected modules in the review header.

Ask one targeted question only when the available evidence leaves two materially different review standards plausible—for example, whether a latent-variable model is confirmatory or exploratory, or whether the user wants a neutral review versus a named reviewer style. Do not ask when the manuscript itself resolves the choice.

Load:

- [display-notation-provenance.md](references/display-notation-provenance.md) for equations, formal notation, derived display quantities, normalization or aggregation rules, uncertainty displays, or cross-artifact symbol consistency
- [reporting-guidelines.md](references/reporting-guidelines.md) for systematic reviews/meta-analyses (`PRISMA`), randomized trials/experiments (`CONSORT`), or observational studies (`STROBE`)
- [quantitative-psychometrics-sem.md](references/quantitative-psychometrics-sem.md) for surveys, scales, psychometrics, factor analysis, latent variables, SEM, mediation, or multi-group comparison
- [ai-llm-computational.md](references/ai-llm-computational.md) for simulations, ABM, coupled computational models, ML, GenAI, LLMs, synthetic respondents, or agent evaluation
- [water-cnhs-uncertainty.md](references/water-cnhs-uncertainty.md) for water resources, coupled natural–human systems, water policy, frameworks, reviews, uncertainty, or equifinality
- [flood-hydrodynamics-catastrophe.md](references/flood-hydrodynamics-catastrophe.md) for flood risk, catastrophe models, inundation, drainage, hydrodynamics, hazards, exposure, vulnerability, or loss
- [advisor-strict-overlay.md](references/advisor-strict-overlay.md) only when the user explicitly requests advisor-strict internal review, establishes a specific lab review context, or supplies prior advisor or PI comments
- [project-precedents.md](references/project-precedents.md) only after the exact named project is established and only together with an explicit relevant reviewer or lab context

Load multiple modules for genuinely hybrid studies. A citation, keyword, or study-area mention alone does not establish a module. Treat named methods, thresholds, citations, and reporting practices inside modules as checks to evaluate, not assumptions that the manuscript must follow them.

## Support New Domain Modules

Keep reusable domain knowledge in a direct reference file rather than expanding this routing file. A contributed module should contain:

1. explicit trigger and exclusion cues
2. method and evidence checks
3. claim-scope and alternative-explanation checks
4. figure, table, equation, and reproducibility checks where relevant
5. terminology cautions without project facts
6. at least one routing or boundary eval

Add the module to the routing list and architecture tests. Keep professor, laboratory, journal, and project rules in separate conditional overlays.

## Run the Review

Apply the base skill's four passes, then use the selected modules to deepen—not duplicate—the review:

Before the passes, on a section or whole manuscript, complete the five structure readings in `structure-and-flow-review.md` of the base skill, in the manuscript's own language. For a revised draft with an earlier version, also run its after-edit ripple check.

1. **Framing and contribution:** verify that the literature supports the gap, the task matches the methods, and the contribution does not exceed the evidence. After multi-study citation blocks, check whether the prose states what those studies collectively tell us, clarifies how they relate (convergence, divergence, complementarity), and bridges naturally to the next claim or the present study without defaulting to `Taken together` or `These findings suggest`.
2. **Design and methods:** verify sampling or source selection, measurement, model logic, estimand, assumptions, uncertainty, comparison design, and reproducibility as applicable. Flag Methods or Data openings that launch into dataset history, tool architecture, or specs before stating what the study does and each source or model's role in answering the question (non-blocking readability/structure issue unless it hides provenance or validity).
3. **Results and claim scope:** verify question-to-result coverage, statistical or computational evidence, alternative explanations, mechanisms, formal versus descriptive comparisons, and **display–prose numeric redundancy** (flag paragraphs that transcribe routine conforming subscale rows or repetitive same-verdict `95% CI` walls from tables/figures into prose; ensure illustrative rewrite suggestions model selective high-value reporting rather than stuffing six to eight parenthetical statistics into one sentence).
4. **Discussion and synthesis:** distinguish direct findings, literature-supported interpretation, plausible alternatives, implications, limitations, and speculation. When multiple prior studies are cited together, flag isolated study summaries that skip what the cluster collectively tells us, how the studies relate, or why that matters for the present study, and flag reflexive `Taken together` / `These findings suggest` closers.
5. **Displays and notation:** verify figures, tables, equations, captions, units, symbols, panels, text–display agreement, and the provenance of derived quantities. When the display-and-notation module applies, use its symbol ledger and provenance trace rather than checking each artifact in isolation. Also verify visual hygiene on rendered figures (no baked-in figure titles, no in-plot value/threshold text clutter (unless direct decision-threshold labels suit policy readers under the audience contract), non-colliding threshold ticks, external non-overlapping legends, and `-` before `$`), and keep schematic architecture/flowchart edits out of data-plot scripts.
6. **Writing and delivery:** verify terminology, repetition, observable stock phrasing, flow, active reader onboarding and register consistency (see `READER:` checks below), summaries, citations, companion files (`Highlights` character caps, standalone `Figure_Captions`, `Outline`, dataset archive IDs/DOIs, AI disclosures), metadata, and named-stage readiness.

For large multi-artifact packages, execute passes or companion-file checks in explicit chunks rather than collapsing under output pressure into a superficial overview that omits SM tables, captions, or cross-surface checks; apply the **Ten-Point Anti-Miss Pre-Delivery Ledger** from `academic-writing-skills`.

For every material issue, inherit the base skill's scope, S0–S4 severity, evidence status, issue status, authority needed, affected artifacts, and blocking stage. If an optional reviewer overlay uses `MUST`, `SHOULD`, `QUERY`, or `PREFERENCE`, keep those labels separate from severity.

## Protect Evidence and Reviewer Boundaries

Do not invent mechanisms, citations, facts, thresholds, analyses, prior comments, or reviewer preferences. A request to explain “why” does not authorize a causal story unsupported by analysis or literature.

Do not infer AI authorship from prose. Report observable features such as vague subjects, stock transitions, empty intensifiers, repetitive cadence, duplicated synthesis, or unsupported mechanisms.

Do not call a cross-round issue resolved without the prior instruction and current evidence. A response letter or resolved comment thread is evidence of an author claim, not evidence that the current artifact contains the requested change. Do not make a preference blocking unless a verified venue, reporting, author, or reviewer requirement makes it so.

## Output Format

Write the memo for the author in the user's language. Adapt it to the available artifacts and stage; never invent comments for absent sections or aim for a fixed comment count.

**First screen (always shown directly — readable in 10 seconds):**

1. **Verdict:** one plain sentence stating whether the manuscript is ready for the named next stage and the primary reason.
2. **Must Fix:** every open blocking (`S3` or `S4`) issue, listing manuscript location, the concrete problem, and the smallest sufficient fix or decision. Keep coded tag chains off the first screen.
3. **Your Call:** questions or design choices only the author can decide.
4. **Missing Material:** at most one sentence, included only if an unavailable file could change the verdict.

State each issue once (do not repeat it across priority, section, writing, and next-step lists). Follow evidence, round-inference, and reviewer-boundary rules silently; do not print meta-disclaimers in the memo. Mark an unverified finding `to confirm` right beside that finding.

**Expandable details (progressive disclosure by channel):**

- When writing Markdown or HTML files, put `### Suggested Improvements`, `### Section-Linked Comments`, `### Cross-Round Status`, and `### Review Record` inside `<details>` blocks.
- In chat, terminal, or Word output, show only the first screen by default (unless the user explicitly requested a coded check record, section-by-section review, or submission-gate audit) and offer the remaining notes in one closing line.

### Cross-Round Status

Include inside the expandable details only when prior comments exist. Classify each tracked item as `resolved`, `partial`, `open`, `regressed`, `waived`, `new`, or `not verifiable`. If a prior blocking item regressed or remains open, surface it under **Must Fix** on the first screen.

### Section-Linked Comments

Include inside the expandable details when useful. Anchor comments to short fragments following the manuscript's actual reader functions. Distinguish validity, reporting, domain convention, venue rule, reviewer preference, and local prose improvement. Keep minor writing and presentation suggestions here rather than duplicating them.

### Review Record

Place metadata inside the collapsed `<details>` record (or show on request):

```text
REVIEW PROFILE: [general scientific / named conditional overlay]
READER: [desk_editor / specialist_reviewer / cross_field / grant_panel / thesis_committee / policy_practitioner]
PAPER: [title]
MODE: [review only / authorized revision]
STAGE OR ROUND: [maturity label or supplied round]
MODULES: [selected references and why]
SOURCE BASIS: [current files, prior material, unavailable sources]
READINESS: [named next-stage readiness and primary bottleneck]
```

Treat `READER:` as an active check, not passive metadata: verify `knows`/`does_not_know` terms are onboarded at or before first use (and at standalone Abstract, caption, and SM boundaries), flag mid-paper register or term-budget drift against the declared archetype, and—when `exemplar_style_profile.yml` is supplied—enforce official-venue-over-exemplar precedence and flag copied exemplar phrasing.

### Functional-Completeness Retrospective

Run this base check silently before delivering the memo to verify coverage of the lifecycle stage, loaded modules, prior-round evidence, artifacts, change propagation, and readiness limits. Include the written retrospective inside `Review Record` only for submission-gate audits or when explicitly requested.

## Safety and Restraint

Be direct, technically precise, and respectful. Do not impersonate a named reviewer, express frustration, or use humiliation. Never suppress a validity, ethics, evidence, or metadata issue because the manuscript is in a late round.
