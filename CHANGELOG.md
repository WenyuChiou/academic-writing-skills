# Changelog

All notable changes to `academic-writing-skills` (the Claude Code skill
at `WenyuChiou/academic-writing-skills`). Format:
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning:
[SemVer](https://semver.org/spec/v2.0.0.html).

This skill ships via the
[`WenyuChiou/ai-research-skills`](https://github.com/WenyuChiou/ai-research-skills)
marketplace; see that repo's CHANGELOG for the catalog-side history.

## [Unreleased]

## [2.12.0] - 2026-12-29

### Added
- The reader report now locates repeated purpose clauses and inference markers in English and Chinese. A third cue asks readers to check adjacent descriptions that switch from a median to a mean for the same chart marks. All three are advisory and inspect text only.
- In the manuscript checker, use `--supplement` for independent text indexes or extracts. Formatting checks still run. Use `--companion` for complete caption lists or CSV files. Repeated options accumulate files.

### Changed
- The English, Traditional Chinese and Simplified Chinese guides now ask readers to compare a figure's contents with the claim and its source, and to retain useful parallel wording.

## [2.11.0] - 2026-12-29

### Added
- **Study-as-narrative-subject and role-before-detail order (EN/zh-TW/zh-CN):** added `### Study-as-Subject and Role-Before-Detail Order` to `references/methods-and-assumptions.md` (Methods opening study-action map, 3-step component/dataset/model order from role in this study → operational fit → provenance/specs affecting interpretation, baseline preservation, and a hypothetical Data-first vs. Study-role-first contrast) and reordered its *Understand the inputs* table row to role-first.
- **Cross-guide and review alignment (EN/zh-TW/zh-CN):** tied Study Area/Data subsections in `introduction-and-study-context.md` to the new anchor; added a *dataset, model, or tool* row to `outline-to-paragraph.md`; added a narrative-subject drift check to Reading 3 of `structure-and-flow-review.md`; extended `prose-and-citation-editing.md` to anchor narrative subject to the study and its comparisons across sections; prefixed CS/ML and Water Methods bullets in `field-writing-profiles.md` with study purpose/question served; updated `paper-review/SKILL.md` Pass 2 (non-blocking readability/structure flag unless hiding provenance or validity); and added a compact routing phrase to `academic-writing-skills/SKILL.md` (+0 lines). Kept `audience-contract.md` untouched and deferred any `FLOW008` regex cue.

### Fixed
- **Stdlib YAML comment stripping (`scripts/build_context_envelope.py`, mirrored across locales):** updated `_strip_yaml_comment` so quotes open only after start-of-line, whitespace, `:`, `[`, or `,` (with `''` escape handling inside single-quoted scalars), preventing apostrophes such as `assumed_terms: [Cramér's V] # note` from breaking inline list parsing or leaking trailing comments when PyYAML is absent. Added parametrized unit tests for both PyYAML and stdlib fallback paths in `tests/test_v2100_exemplar_and_audience.py`.
- **Precedence table alignment (`references/exemplar-style-calibration.md`, EN/zh-TW/zh-CN):** noted `reviewer preferences` alongside `exemplar_style_profile.yml` in row 7 to match `overlay-contract.md`.
- **Fallback test assertion (`tests/test_v2100_exemplar_and_audience.py`):** broadened the non-mapping YAML root `ValueError` match regex to accept both PyYAML (`mapping`) and stdlib fallback (`invalid top-level YAML entry`) errors.

## [2.10.0] - 2026-12-29

### Added
- **Exemplar style calibration with proactive open-access discovery (`references/exemplar-style-calibration.md`, EN/zh-TW/zh-CN):** added metadata-only `exemplar_style_profile.yml` schema (`.research/exemplar_style_profile.yml`, never stored inside the core skill), `overlay-contract.md` precedence mapping (official venue guide > study design > domain conventions > exemplars), anti-copy/anti-contamination guardrails (`forbidden_copy_terms`, no raw prose excerpts, no imported facts/numbers/citations), two input paths (user-supplied 3–5 papers or proactive OA discovery without bypassing paywalls/CAPTCHAs, candidate confirmation or `inferred_unconfirmed`, `access: abstract_only` honesty, and `venue_match: adjacent` fallback).
- **Active reader guidance and template wiring (EN/zh-TW/zh-CN):** added optional empty/null-defaulted `"audience"` and `"exemplar_style_profile": null` fields to `assets/manuscript_state_template.json`, added `## Active Reader Guidance Across Sections` to `references/audience-contract.md` (prerequisite first-use/boundary onboarding, mid-paper drift checks, exemplar cross-check), added `exemplar-style-calibration.md` pointers in `overlay-contract.md` and `academic-writing-skills/SKILL.md`, and upgraded `READER:` in `paper-review/SKILL.md` to an active check.
- **Scoped envelope wiring (`scripts/build_context_envelope.py`, mirrored across locales):** added optional `--exemplar-profile PATH` CLI flag and safe `state["exemplar_style_profile"]` fallback (rejecting symlinks/reparse points, traversal, absolute/backslash state paths, oversized files, and invalid YAML; zero new third-party dependencies via PyYAML + stdlib fallback), injecting bounded `EXEMPLAR STYLE:` and `Onboarding reminder:` (`audience.does_not_know`) lines into the envelope header and `envelope_inputs_sha256`.

## [2.9.0] - 2026-12-28

### Added
- **Multi-study citation synthesis and relation-matched closings (EN/zh-TW/zh-CN):** added explicit post-citation-cluster synthesis checks (*"What do these studies collectively tell us, and why does that matter for the present study?"*) in `introduction-and-study-context.md`, a new `Interpreting Results Against Multiple Prior Studies` section in `discussion-and-limitations.md`, a 4-row relation-to-closing table (convergence, divergence, complementarity, bridge to present study) in `prose-and-citation-editing.md`, and matching `paper-review` checklist items in Framing and Discussion.
- **Contextual `PROSE012` closer cue (`audit_prose_patterns.py`, mirrored across locales):** added non-blocking diagnostic detection for sentence-opening `These findings suggest`, `These findings show`, `These studies suggest`, and `These studies show` (excluding literal `show up`) alongside `Taken together` and `Beyond X,`, plus contextual guidance in `banned_words.md` and positive/negative regression tests in `run_regression_tests.py`.
- **Author default Word (`.docx`) manuscript formatting profile (EN/zh-TW/zh-CN):** added a read-only OOXML-grounded baseline table in `figures-tables-and-supplements.md` (US Letter, `1.00 in` margins, `Times New Roman` `12 pt`, `1.5×` submission / `2.0×` draft spacing, `14 pt` bold title, `12–13 pt` bold headings, `6.50 in` full-width figures, plain black captions, three-line OOXML tables with `w:tblHeader`, and `0.50 in` hanging references), classified as an author preference overridden by any active venue guide per `overlay-contract.md`.

## [2.8.2] - 2026-12-23

### Added
- **Choose the readers before writing (`references/audience-contract.md`, EN/zh-TW/zh-CN):** a one-line reader statement before drafting or changing any passage, in any field; what to change for readers who share the topic, the methods, both, or neither; how to treat unfamiliar terms; one finding written for three groups of readers; and a check from the reader's side. Facts, numbers, and limits stay the same.
- **Changing journals:** the revision guide covers what to rework and what to recheck when a paper goes to other readers.
- **Delegated passes:** `--readers`, or the `audience` record in the project state, tells the other model who the text is for. A guessed reader is marked, and a reply is checked against the readers it was written for.
- **From trial drafts for another field's journal:** do not turn something the source only implies into a finding while explaining it; say whether the result changes the choice these readers make; how to write for computer science readers when no system was built; and what to do when the author wants the text without questions or no field profile exists.

## [2.8.1] - 2026-12-23

### Fixed
- **After-edit check:** also follows changes in `longtable`, `thebibliography`, table captions, native Word equations, comparison signs written as commands (`\leq`, `\geq`), and renamed `\bibitem` keys. A stale two-digit value is found when its unit stands in the cell, column header, row label, or caption; negative values and other columns are not mistaken for it.
- **Word write-back:** unchanged words with several formats, such as H2O with a subscript, stay unmarked, also when the same word appears twice with different formatting. A word that moves keeps its formatting.
- **LaTeX write-back:** refuses when the main file and an included file hold the same paragraph. Commented-out copies are ignored.

## [2.8.0] - 2026-12-23

Three invented papers (Chinese water resources in Markdown, computer science in multi-file LaTeX, social science in Word) were taken from outline to final review. These are the problems an author would have met.

### Added
- **After-edit check:** compares table cells (`COHER012`) and figure captions, displayed equations, and references (`COHER013`), names the sentences that still use an old table value or label, and names the table that still holds a value replaced in the text. Dropped research questions, changed study periods, and two-digit values with a unit are followed. These edits used to return `NO_CHANGE`.
- **Scoped pass:** warns (`PASS_WITH_WARNINGS`) when a revision removes a hedge or strengthens a claim.
- **Revision guide:** keep a copy before editing, look for `revision_notes.md` in a new session, check labels inside figure images after a rename, show where moved facts landed, correct a confirmed number, translate, and hand the paper to someone else on one page.
- `manuscript_check.py --baseline` prints the sentences to reread. The wording checks read `.docx`.

### Fixed
- **Word write-back:** unchanged words keep their italics, superscripts, and bookmarks, Track Changes marks only the words that changed, and rejecting them restores the original look. The whole paragraph used to take the format of its first word while the tool reported success.
- **LaTeX projects:** formatting, table, note, caption, abstract, citation, and project-term checks read `\input` files; they had looked at the main file only while listed as run. Simple macros are replaced by their value, so "2.4 times faster" no longer reaches a delegate as "times faster". Redefinitions apply from where they stand to the end of their group.
- **LaTeX write-back:** accepts one sentence per line, escapes `%`, `&`, and `#`, and explains a refusal. Text defined in a macro is never rewritten, because other places may use it.
- **Chinese drafts:** duplicate 圖/表 captions are found, correct captions such as 「表2 各組降幅（公尺）」 are recognized, reversed 較大/較小 and 較快/較慢 are reported, and the context envelope keeps sign rules and limitations.
- **Review findings on 2.7.3:** the envelope keeps an opening goal and unlabelled listed questions, 河道→水道 renames are followed, "only" moved inside a clause is reported again, and the suggested command keeps the full path.
- **False alarms:** sections not yet written, a question label in a heading, uniform reference entries, dashes in empty cells, and a missing repeat-header setting while drafting.

## [2.7.3] - 2026-12-23

### Added
- **After-edit check (`COHER010`):** also reports a Chinese term that was renamed in two or more sentences but kept elsewhere.

### Fixed
- **Context envelope:** goal sentences and "We ask three questions" are recognized, sentences about the literature or the paper's outline are no longer labelled "Locked RQ/Goal" when the draft states its questions, and a draft without an Introduction heading keeps its questions.
- **`audit_prose_patterns.py`:** given a manuscript instead of a state file, it now names the command to use.
- **Strict proofread check:** keeps the author of "根據張三，2020、2021 年的研究", and accepts a moved full stop together with a small wording change.

## [2.7.2] - 2026-12-23

### Fixed
- **Strict proofread check:** swapping which of two short claims is negated fails again ("Flow did not rise. Rainfall rose." exchanged); 2.7.1 had let it pass. Years after an ordinary Chinese word are no longer read as a citation.

## [2.7.1] - 2026-12-23

### Fixed
- **Strict proofread check (`MEANING_DRIFT`):** now also fails when "only" or "not" moves to another claim, when "no change" becomes a change or the reverse ("remained stable" becoming "increased"), and when the author of a Chinese multi-year citation changes. Moving only a sentence break no longer fails.
- **Flat-host install:** `manuscript-delegate-pass` now includes the figure templates and field profiles that its guides point to.

## [2.7.0] - 2026-12-23

### Added
- **After-edit ripple check and deep structure review (`references/structure-and-flow-review.md`, EN/zh-TW/zh-CN):** what to record before an edit, what to reread after it, five structure readings (spine, promise and delivery, paragraph outline, seams, proportion), and flow guidance for English, Chinese, and other languages.
- **`scripts/audit_revision_coherence.py`:** `compare` ranks the unchanged sentences most likely to depend on each edited paragraph and adds a few pattern cues (`COHER001`-`COHER008`), which miss most changes of meaning; `outline` extracts the section and paragraph skeleton and flags unanswered numbered questions (`COHER009`). Reads `.docx`, `.tex`, `.md`, `.txt`. Cues only; never blocks. Languages other than English and Chinese receive language-neutral checks, and the report says so.
- **`manuscript_check.py --baseline`:** adds the comparison above as diagnostics.
- **Outline-to-paragraph guide (`references/outline-to-paragraph.md`, EN/zh-TW/zh-CN):** four layers from paper to sentence, orders for eight paragraph jobs, sentence links, and a findings order that explains a display only at first encounter and returns to the question.
- **Revising across requests (`references/revising-across-requests.md`, EN/zh-TW/zh-CN):** a *Still to change* list that carries unfinished consequences of one edit into the next request; checks for polishing, one-section edits, renames, and replaced data; repair order for text that sounds like AI; paraphrasing from meaning; a consistency pass before a full review.
- **`audit_revision_coherence.py`** also locates partial renames in English (`COHER010`), changed headings and paragraph breaks (`COHER011`), added or removed years, spelled counts, and an announced number of questions that differs from the labelled ones (`COHER005`), follows `\input` files, and reads appendices after the references.
- **Field writing profiles (`references/field-writing-profiles.md`):** computer science and machine learning, water resources and hydrology, and a fill-in profile for any other field.
- **Field-adaptable figure templates (`assets/figure_kit.py`, `assets/figure_specs/`):** diagram, lines, intervals, scatter, hydrograph, heatmap, and three-line table, edited through JSON or CSV and drawn at printed size. Mismatched data, reversed intervals, clipped points, and overflowing labels are refused.
- **`audit_figure_style.py --placed-width-in`:** judges PDF text at its printed size.
- README examples for a flow diagram and for printed text size.

### Changed
- A local paragraph edit that changes content, order, or a connective now triggers the ripple check.
- Example 3 shows each scenario with a median mark; five points per group were too few for a boxplot.
- English figures fall back to Liberation Sans, which matches Arial's widths, before DejaVu Sans.

### Fixed
Found by an independent audit and by running the tools on published papers:
- **Proofread verification accepted reversed meaning.** `verify_strict_preservation` now fails on changed negation, scope, certainty, causal strength, direction, or citations (`MEANING_DRIFT`), in English and Chinese. Previously "did not differ significantly" could become "differed significantly" with a `PASS` receipt.
- **Citation matching:** given-name-first entries (ACL, natbib), Copernicus entries (HESS), GB/T 7714 entries, long Chinese organization names, `等人`, and the second author in 「甲（年）與乙（年）」. On one published ACL-style paper, false missing-reference findings fell from 43 to 1.
- **`manuscript_check.py`:** placeholders block submission in `.md` and `.tex`; `\input` files, `\ref`, and `\cite` are checked, and unchecked citations are stated; empty files are an error; figure or table mentions without a caption are reported; citations without a reference list are reported as unchecked (`TEXT003`).
- **Context envelope:** standard Chinese section headings now receive roles, so methods, limits, and abstract sync locks are no longer blank.
- **Citation identity:** changing a lead author or a group author is now detected.
- Chinese sentence repetition is detected; stock-phrase matching tolerates particles; ordinary or technical wording such as "in recent years" and 「閉環」 is reported without blocking.
- Uncited BibTeX entries are one diagnostic instead of one blocker each; Markdown math such as `$-0.25$` is no longer a currency error.

### Credits
- The computer science profile and some display rules adapt Zhuang Liu's Writing Guide and Figure & Table Guide (CC BY 4.0), reworded; no images or code were copied.

## [2.6.1] - 2026-12-22

### Changed

- Streamlined `paper-review` (EN / `zh-tw` / `zh-cn`) to a 10-second human-first first screen (**Verdict**, **Must Fix**, **Your Call**, one-line **Missing Material**), moving tag chains, cross-round status, section-linked notes, passing checklist items, and `Review Record` into `<details>` blocks (or a one-line follow-up offer in chat) while running `Functional-Completeness Retrospective` silently unless requested.
- Added dedicated `docs/PAPER_REVIEW{,.zh-TW,.zh-CN}.md` entry pages separating **Paper Review** (read-only critique) from **Academic Writing Skills** (drafting & revision).
- Redesigned `README{,.zh-TW,.zh-CN}.md` to lead with the cover image first, followed by `reply-like-me`-style `28px` vector `chip-*.svg` tool groups, collapsed secondary figure examples (`ex2`–`ex4`), and concise non-defensive wording.
- Qualified the figure text-clutter rule in `paper-review` for policy readers needing direct decision-threshold labels.

## [2.6.0] - 2026-12-22

### Added
- **Epistemic & Fact-Preservation Guardrail (`scripts/audit_epistemic_diff.py`, mirrored EN/zh-TW/zh-CN):** detects unauthorized causal verb escalation/de-escalation (`EPIST001`), modal certainty drift (`EPIST002`), negation/null-finding flips (`EPIST003`), and numeric/citation/direction/winner-pair drift (`EPIST004`) during de-AI and clarity rewrites. Bundled in flat delegate shims.
- **Audience & Reading-Budget Contract (`references/audience-contract.md`, EN/zh-TW/zh-CN):** defines 6 reader archetypes (`desk_editor`, `specialist_reviewer`, `cross_field`, `grant_panel`, `thesis_committee`, `policy_practitioner`) with zero-ceremony rules and lightweight funder mapping (NSTC/NSFC/NSF/NIH).
- **Reporting-Guideline Overlays (`skills/paper-review/references/reporting-guidelines.md`, EN/zh-TW/zh-CN):** optional `PRISMA 2020`, `CONSORT`, and `STROBE` location checklists plus `READER:` header line in `paper-review`.
- **Deep De-AI Prose Diagnostics (`PROSE023`–`PROSE027`):** cross-paragraph concession-opener crutch (`While`/`Although`/`Whereas`/`雖然`/`尽管`), hollow synthesis tails, dense abstract tricolons, 5-paragraph length/structure uniformity, and CJK sentence cadence/connector uniformity. All diagnostic only.
- **`ANALYSIS007` waiver-vs-failing-audit conflict guard** and `.research` directory symlink/junction check in `scripts/audit_analysis_report.py`.
- **Scholarly Human Voice & Epistemic Commitment Contract** in `references/prose-and-citation-editing.md` (explicitly banning general blog humanizers on scholarly manuscripts).

### Fixed
- Fixed `audit_prose_patterns.py` CJK sentence splitting (`。！？`), `MULTIWORD_TRANSITION_RE` comma-word-boundary bug on `Beyond X, ...`, and synced `DEFAULT_STOCK_PHRASES` / `CJK_STOCK_PHRASES` with `references/banned_words.md` (exempting markdown headings and short lines `<= 18` chars).
- Demoted `PROSE017` from blocking to diagnostic in `run_scoped_manuscript_pass.py` and suppressed it when the paragraph already contains an explanatory cue.
- Relaxed `While [prior], [new]` scope-contrast bridge guidance in `prose-and-citation-editing.md` from preferred default to sparing option (max 1 in abstract, never consecutive paragraphs).

### Changed
- Bumped plugin manifest and `adapter.json` `skill_version` to `2.6.0` (`adapter_version: "1.0.0"` unchanged).

## [2.5.0] - 2026-12-20

### Added
- Pure-stdlib Stage 4 → Stage 7 empirical analysis audit gate (`scripts/audit_analysis_report.py`, mirrored byte-identically across EN, `zh-TW`, and `zh-CN`) wired into `scripts/manuscript_check.py` via `--analysis-audit`, `--require-analysis-audit`, `--analysis-waiver "not-applicable: <reason>"`, and `--analysis-accept-warn <codes>`.
- Fail-closed checks `ANALYSIS001`–`ANALYSIS006`: empirical-indicator gating, `research-hub >= 1.15.0` snapshot field validation (`schema_version` `"analysis_verifier.v1"`), `SKIP`/empty-audit blocking, explicit per-code `WARN` acceptance, `project_scopes` & placeholder ID rejection, streaming 1 MiB SHA-256 + `size` pre-check (never trusting `report["project_root"]`), Windows junction/reserved-name rejection, and `discovery` replay for newly added files.
- Added `tests/test_v250_analysis_audit_gate.py` covering all rules, 3-locale byte parity, explicit `--project-root` auto-discovery boundaries, and shared unsafe path vectors.

### Changed
- Bumped plugin manifest and `adapter.json` `skill_version` to `2.5.0` (exact six named operations and `adapter_version: "1.0.0"` unchanged).

## [2.4.0] - 2026-12-19

### Added

- Candidate, manuscript and scoped revision checks now locate possible breaks in English prose. They leave existing scanner status and exit codes intact. Each suggestion requires a reader's judgment.
- The optional `--review-record` input keeps self, scientific and independent reading separate, with evidence specific to each version and unit. A completed scan alone cannot establish coverage.
- The English and Chinese guides and regression tests cover paragraph purpose, order of explanations and legitimate short units.

## [2.3.0] - 2026-12-17

### Changed

- **Default `(a)` / `(b)` Panel Tags & Multi-Domain Visual Routing (`publication_figure_template.py`, `figures-tables-and-supplements.md`, `SKILL.md`):** changed `add_panel_label()` default to parenthesized lowercase `(a)`, `(b)`, `(c)` with optional domain switching (`nature` -> `a`, `science-cell` -> `A`) and `axis_label_with_direction()`, positioned `academic-writing-skills` as the manuscript prose/caption/display audit entry point with lightweight built-in `(a)`/`(b)` plotting, and routed complex multi-domain plots, tables, 4-step hybrid concept/architecture diagrams, and progressive talk sequences to `WenyuChiou/technical-visual-explainer` (`diagram-design`), with explicit citations to `xzx34/PaperDraw`, `ChenLiu-1996/figures4papers`, and `garrettj403/SciencePlots`.
- **TrueType Vector PDF Export & `/Type3` PDF Preflight (`publication_clean.mplstyle`, `audit_figure_style.py` `FIG010`):** added `pdf.fonttype: 42`, `ps.fonttype: 42`, and `svg.fonttype: path` across all trilingual stylesheets, added `lint_pdf_file()` (`FIG010`) failing closed on `/Type3` bitmap or corrupt PDFs (with and without `pymupdf`), refined O(N) negative scientific mathtext `FIG003` exemptions (`r'$-1.5\times 10^{-3}$'`, `r'$-0.5 \leq x$'`), and regenerated `ex1_multipanel_after_*` (`(a)` / `(b)`) and `ex4_table_after_*` (`Table 1.` / `表 1.` with grouped spanner headers and `^a` footnote) across `en`, `zh-TW`, and `zh-CN` (`43` regression checks + unit tests).

## [2.2.0] - 2026-12-17

### Added

- **Publication Plotting Stylesheet & Helper Template (`assets/publication_clean.mplstyle` & `assets/publication_figure_template.py`):** clean-room MIT stylesheet and reusable helpers implementing minimalist Open L-axes (`axes.spines.top: False`, `axes.spines.right: False`, `axes.grid: False`), outward ticks, generous `13–15 pt` typography, safe trilingual font stacks (`en`, `zh-tw`, `zh-cn`), direct `A`/`B` + group/facet tags (`add_panel_label`), translucent CI bands with white-haloed markers (`plot_trajectory_with_band`), and tight export (`export_publication_figure`).
- **Automated Micro-Text & Bar-Label Lints (`audit_figure_style.py` `FIG008`–`FIG009`):** AST diagnostics flagging `< 11 pt` font sizes and small named sizes (`xx-small`, `x-small`, `small`) in Matplotlib calls/`rcParams` (`FIG008`) and `.bar_label()` clutter (`FIG009`), with `# intentional-small-text` / `# intentional-bar-label` escape hatches plus `.mplstyle` / `apply_publication_style()` recognition for `FIG003`.
- **Deterministic Example Figure Generator & Re-Rendered Showcase (`scripts/generate_example_figures.py` & `docs/images/examples/ex{1..3}_*`):** regenerated all 18 quantitative Before/After examples across English, Traditional Chinese, and Simplified Chinese (`test_v220_publication_figures.py` + regression test #42), synced `.mplstyle` bundle support (`build_adapter_bundle.py`), flat host shim assets (`install_flat_host_shims.py`), trilingual docs, and references (`figures4papers` and `SciencePlots` as external design inspiration).

## [2.1.2] - 2026-12-16

### Fixed

- **Supplementary Display Range Token Extraction (`scripts/build_context_envelope.py`):** blanked out matched `(start, end)` range spans in `_extract_ext_display_tokens_from_prose()` before scanning residual single display tokens so supplementary ranges such as `Figures S1–3` and `Tables S2-4` emit `{FIG:S1, FIG:S2, FIG:S3}` / `{TAB:S2, TAB:S3, TAB:S4}` without leaking bare `FIG:3` or `TAB:4`, while trailing standalone items (`Figures S1–3 and 5`) still emit `FIG:5`. Synced `TOOL_VERSION = "2.1.2"` across EN, `zh-TW`, `zh-CN`, plugin/adapter manifests, docs, and README badges.

## [2.1.1] - 2026-12-16

### Fixed

- **Target-Aware `.paper/` Memory Ingestion & Ranking (`scripts/build_context_envelope.py`):** raised `.paper/claims.yml` and `.paper/figures.yml` ingestion from `20` to `250` deduplicated structured records (`paper_claim_records`, `paper_figure_records`) and added `_select_target_external_memory()` to rank locks, claims, and figures by target block/subsection anchors, cited displays (`TabS5` / `FigS1` / `Table (T01)` safe), and lexical/numeric overlap while prioritizing target-matching `status: gap` claims over sibling subsections.
- **Category Quota Reservation & Omission Audit Note (`scripts/build_context_envelope.py`):** reserved Section 4 quotas (`(5, 3, 2)` normal / `(2, 1, 1)` `ultra_compact`, backfilling `claims -> figures -> state_locks`) so early `state_locks` never starve target claims or figures, appending a concise `[Note] +N lower-relevance locks/claims/figures omitted for budget (...)` summary when truncated.
- **Envelope Provenance Isolation & Locale Parity (`scripts/verify_delegate_numbers.py`):** stripped Section 4 `[Note] +N ...` lines (LF and CRLF) from plain-text envelope numeric provenance and synced EN, `zh-TW`, `zh-CN`, and `adapter.json`.

## [2.1.0] - 2026-12-05

### Added

- **Bidirectional `.docx` / `.md` / `.txt` Citation Reconciler (`scripts/audit_citations.py`):** deterministic stdlib reconciler supporting both **Author-Year** (APA / AGU / Harvard / CJK, compound particles, `[ACRONYM]` aliases, APA `(YYYY, Month Day)` dates, multi-year lists `2026a, b`) and **Numeric** (`[1]`, `[2, 4]`, `[3-5]`) styles with auto-detection, tracked-deletion (`<w:del>`) and field-code (`<w:instrText>`) immunity, footnote/endnote extraction, and post-References `Tables`/`Figures` body recovery (`CIT001`–`CIT004`, optional `--check-doi`).
- **Automated Display Hygiene Lints (`FIG007` & `COMP010`):**
  - `audit_figure_style.py` (`FIG007`): AST detector flagging in-figure `Note:` / `註：` / `注：` text and generic `Panel A` / `Panel B` headers across `.text()`, `.figtext()`, `.annotate()`, and titles, with `# intentional-note` and `# intentional-panel-label` escape hatches.
  - `audit_companion_limits.py` (`COMP010` + `--table-notes`): non-blocking diagnostic flagging verbose multi-sentence prose notes beneath Markdown, LaTeX (`tablenotes`), and Word `.docx` tables.
- **Unified Integration & Tests (`tests/test_v210_citations_and_display_lints.py`):** integrated `audit_citations` (promoting uncited `CIT002` to blocking at `--stage submission`) and `check_table_notes` into `scripts/manuscript_check.py`, registered `audit_citations.py` in `scripts/install_flat_host_shims.py`, synced EN / `zh-TW` / `zh-CN` scripts and `SKILL.md` entrypoints, and added regression test #41 plus 7 unit/integration tests.

## [2.0.3] - 2026-12-05

### Changed

- **Figure Panel Labeling & Title/Note Removal (`figures-tables-and-supplements.md`, `README*.md`, `docs/USER_GUIDE*.md`):** updated the default quantitative figure standard across EN, `zh-TW`, and `zh-CN` to forbid both baked-in main titles (`Model ...`) and in-figure `Note:` text, and to use direct `A`, `B`, `C` panel tags paired with concise group/facet labels instead of generic `Panel A`/`Panel B` headers or bare labels.
- **Concise Data-Only Table Notes by Default:** updated `Default Three-Line Data Table Standard` and `Deliverable Formats` across all three locales to keep table notes brief and limited to essential data metadata (`N`, runs/source, `95% CI`), keeping interpretive prose in the main text.
- **Updated Before/After Visual Examples (`docs/images/examples/`):** regenerated `ex1_multipanel_after_{en,zh-TW,zh-CN}.png` (paired `A`/`B` + group panel labels, no baked titles/notes) and `ex4_table_after_{en,zh-TW,zh-CN}.png` (clean three-line format with a single concise data-info note line), alongside `TOOL_VERSION = "2.0.3"` sync in `build_context_envelope.py`, `plugin.json`, and `adapter.json`.

## [2.0.2] - 2026-12-04

### Changed

- **User-First READMEs & Personal/Cloud Agent Setup (PR #62):** added 5-second researcher value bullets above the fold and a 4-row AI-tool setup table across `README.md`, `README.zh-TW.md`, and `README.zh-CN.md` covering **Claude Code**, **Codex**, **Cursor**, **Antigravity**, **OpenCode**, **Hermes Agent**, **OpenClaw (Clawdbot)**, **Meta Muse / Muse Code**, **Factory Droid**, and rules-only **ChatGPT / Claude.ai / Meta Muse App** web chat, guarded by `tests/test_readme_assets.py`.
- **Envelope Tool Version Sync:** aligned `TOOL_VERSION` to `2.0.2` in `skills/academic-writing-skills*/scripts/build_context_envelope.py` alongside `plugin.json`, `adapter.json`, and `docs/workspace-adapter.md`.

## [2.0.1] - 2026-12-03

### Fixed

- **Workspace `--project-root` Support in `manuscript_check.py`:** added optional `--project-root` (defaulting to the `--state` directory when omitted) and passed it to `audit_manuscript_state` and `audit_text_consistency`, resolving `FILE002` and `TEXT000` false missing-file errors when `manuscript_state.json` lives under `.research/projects/<id>/` rather than the workspace root.

## [2.0.0] - 2026-12-02

### Breaking Changes

- **De-personalized Advisor-Strict Overlay (`skills/paper-review*/references/advisor-strict-overlay.md`):** renamed `ethan-style-overlay.md` to `advisor-strict-overlay.md` across EN / zh-TW / zh-CN, removed named-advisor references across `SKILL.md`, `review-checklist-and-cases.md`, `docs/USER_GUIDE*.md`, `evals/paper-review.json`, and `scripts/run_regression_tests.py` synthetic fixtures (`"Advisor Reviewer"`), while preserving the `MUST / SHOULD / QUERY / PREFERENCE` and draft-response protocol for any strict advisor or PI review workflow.

### Changed

- **Slimmer Core `SKILL.md` Across EN / zh-TW / zh-CN:** compressed `skills/academic-writing-skills*/SKILL.md` from ~288–301 lines to ~132–148 lines (~52% shorter) for faster prompt ingestion while retaining 100% of writing contracts, universal integrity gates, reference routes, script descriptions, and four-pass/retrospective protocols.
- **Calibrated `manuscript_check.py` Blocking vs. Diagnostic Severity:** moved stylistic, cadence, and contextual prose hints (`PROSE002`, `PROSE004`–`PROSE010`, `PROSE012`–`PROSE015`, plus `PROSE019`–`PROSE022`) to `diagnostic_findings` (`PASS_WITH_DIAGNOSTICS`, exit `0`) so legitimate em-dashes (`PROSE007`) or rhetorical framing no longer block runs, while hard defects (`PROSE000`, `PROSE001`, `PROSE003`, `PROSE011`, `PROSE016`–`PROSE018`, `COMP*`, `DOCX001`–`DOCX005`, `STATE*`, `TRIAD*`, and consistency conflicts) remain blocking (`FINDINGS`, exit `1`).

## [1.9.0] - 2026-12-02

### Added

- **One-Command Manuscript Doctor (`scripts/manuscript_check.py`):** automatically dispatches prose, `.docx` OOXML, table/caption hygiene (`COMP009`), LaTeX/BibTeX (`COMP007`/`COMP008`), companion CSV/caption sync, state/consistency, and revision-triad audits by file extension and `--stage {draft,revision,submission}` with concise 1-page summaries and structured `--json` output.
- **Fail-Closed Delegated Write-Back (`scripts/apply_verified_pass.py`) & `--preset` Runner (`scripts/run_scoped_manuscript_pass.py`):** completes the `Agent A -> Agent B` loop after `PASS*` receipts; verifies source and per-block SHA-256 hashes, blocks frozen-block or unsafe inline OOXML overwrites (`UNSAFE_INLINE_XML`), emits `<stem>.revised.docx` with Word Track Changes by default (`--docx-mode clean-replace` / `--in-place` / `--dry-run` optional), and re-verifies written `.docx` packages via `audit_docx_structure.py`.
- **CJK Academic Prose Diagnostics (`PROSE021`, `PROSE022` in `scripts/audit_prose_patterns.py`):** non-blocking diagnostics flagging half-width ASCII punctuation mixed into Chinese prose (`PROSE021`, excluding URLs, inline code, numbers, and parenthetical citations) and overly long unbroken sentences (`>= 85` chars) or dense `"的"` nominal chains (`>= 4` in `<= 35` chars, `PROSE022`).
- **Public Onboarding Sandbox & House-Rule Template (`examples/quickstart/`, `examples/lab-overlay-template.md`):** provides a 3-minute zero-risk sandbox manuscript + reviewer comments and a reusable lab-overlay template.

### Changed

- **User-First Entry & Public Neutrality (`SKILL.md`, `README*.md`, `docs/USER_GUIDE*.md`, `scripts/install_flat_host_shims.py`):** added a 3-row Start Small scope-to-ceremony table, replaced private project-name references in public `SKILL.md` with generic optional overlay guidance, documented Web ChatGPT/Claude.ai no-CLI usage and an honest Turnitin/AI-detector FAQ across all three READMEs, fixed Traditional-char leaks in `README.zh-CN.md`, indexed `manuscript_check.py` / `apply_verified_pass.py` / `init_writing_ledger.py` / `audit_revision_triad.py`, and bundled the new scripts into `manuscript-delegate-pass`.

## [1.8.0] - 2026-12-01

### Added

- **Non-Contiguous Multi-Block `prepare -> verify` Contract & Guarded Previews (`scripts/run_scoped_manuscript_pass.py`, `scripts/build_context_envelope.py`):** supports `--target-blocks` + `--frozen-blocks` with `pass_manifest.json` (`source_sha256`, `envelope_sha256`, per-block `before_sha256` and `content_anchor`), `MULTI_BLOCK_RESPONSE_SCHEMA`, offline `--verify-reply` reconciliation (`missing_ids`, `duplicate_ids`, `stale_hash_ids`, `extra_ids`, `frozen_block_touched`), per-block numeric/prose verification, `GROUP_VALUE_SWAP` entity-number binding detection in `verify_delegate_numbers.py`, `agy`-scoped `--disable-slash-commands` + `observed_model` telemetry, opt-in `--outbound-guard`, and fail-safe previews (`revised_target_preview.md` is emitted ONLY on `PASS*`, writing `rejected_candidate_preview.md` on failure).
- **Calibrated Diagnostic Opener & Cadence Telemetry + Standalone Diff CLI (`scripts/audit_prose_patterns.py`, `scripts/audit_candidate_text.py`):** unifies scholarly sentence splitting via `split_sentences_unified()` (`See Sec. 2.`, `We used the U.S.`), adds calibrated non-blocking `PROSE019` (opener monotony & normalized entropy) and `PROSE020` (metronome cadence collapse & `While` cross-paragraph overlap) diagnostics with CJK-aware scoping, expands `PROSE003` with `"obvious"`/`"obviously"` (respecting `protected_phrases`), and exposes `audit_candidate_text.py --no-state --before <file> --prose-diff` + `compute_prose_diff()`.
- **Opt-In Writing Outline & Principles Ledger (`scripts/init_writing_ledger.py`) & Layered Cache Keys (`scripts/build_context_envelope.py`):** provides explicit `.writing/<stem>.ledger.json` + readable `<stem>.outline.md` (separating `human_authored` vs `auto_snapshot`, active style caps, and lifecycle-managed `learned_anti_regression_rules` with `pass_history` isolated in `.writing/<stem>.history.jsonl`), preserving zero-file single-pass hygiene while separating `spine_inputs_sha256` from `envelope_inputs_sha256` and trimming optional style hints before scientific locks.
- **Fail-Closed OOXML Verification & Journal Revision Triad Auditor (`scripts/audit_docx_structure.py`, `scripts/audit_companion_limits.py`, `scripts/audit_revision_triad.py`):** stops silent `ET.ParseError` skipping on corrupt `.docx` XML, adds `--mode {default,clean-submission,clean-labeled,track-changes}`, extends `audit_companion_limits.py` with structural `<m:oMath>` extraction, deleted paragraph mark merging, deleted table-row pruning, `Figure R#`/`Table R#` duplicate/order checks, and `extract_docx_accepted_report()` (`covered_parts` + `unverified_parts`), and introduces `audit_revision_triad.py` for normalized Clean/Response/Track-Change parity and `--stage final` response checks.

### Changed

- **Complete Flat Delegate Shim Dependencies & Adapter Stability (`scripts/install_flat_host_shims.py`, `docs/workspace-adapter.md`, trilingual references):** expands `DELEGATE_REQUIRED_SCRIPTS`, `DELEGATE_REQUIRED_REFERENCES`, and `manuscript_state_template.json` assets in `manuscript-delegate-pass`, updates trilingual `banned_words.md`, `professor-teaching-cases.md` (explicitly preserving advisor overlays as opt-in), and `reviewer-response-workflow.md`, and preserves `adapter_version: "1.0.0"` exact 6-operation compatibility.

## [1.7.1] - 2026-12-01

### Fixed

- **Multi-list YAML record loading in `scripts/build_context_envelope.py` (`_load_simple_yaml_records`):** fixed the PyYAML `dict` branch returning early on the first list-of-dicts key (e.g., `figures: []`), which caused subsequent `tables:` records to be dropped when `.paper/figures.yml` had an empty `figures:` list or both `figures:` and `tables:` populated. Now collects dict records across all list-of-dicts values and returns `[loaded]` only when no dict-record list key is present, mirrored byte-identically across `en`, `zh-TW`, and `zh-CN`.

## [1.7.0] - 2026-11-27

### Added

- **Deterministic Manuscript Architecture Spine & Scoped Context Envelope (`scripts/build_context_envelope.py`):** extracts a `<= 4,500`-token structured global anchor (hierarchical section map, closing Introduction gap and verbatim `RQ/SQ/Hypothesis` locks, abbreviation-safe `Methods` formula/sign/bootstrap/bundle locks, untruncated target `Figure`/`Table`/`SM` slices, `Abstract`/`Highlights`, `downstream_empirical_dependencies`, and read-only `manuscript_state.json` + `.paper/claims.yml` / `.paper/figures.yml` fusion) across `.docx` (custom `word/styles.xml` `outlineLvl`, `<w:numPr>`, `<m:oMath>`, `<w:tbl>`, `w:del` exclusion, and `References` truncation), `.tex` (recursive `\input`/`\include`), and `.md`.
- **Partitioned Numeric & Downstream Orphan Verifier (`scripts/verify_delegate_numbers.py`):** supports `strict_preservation` (`proofread` / `Class D` multiset conservation with explicit negative-sign to negative-polarity-verb equivalence) and `curated_salience` (entity- and sign-bound provenance, bootstrap-vs-generative integer drift detection, `Mode R` partitioned conservation via `declared_omitted_to_display`, and `Class B` downstream orphan alerts across `Abstract`, `Highlights`, `Discussion`, and `Conclusion`).
- **Host- & Model-Agnostic `Agent A -> Agent B` Runner (`scripts/run_scoped_manuscript_pass.py`) & `manuscript-delegate-pass` Flat Alias:** supports `--backend agy`, `codex`, `claude`, `command`, and `envelope-only` (paired with `--verify-reply` for host-native subagents), enforces a four-field dual-channel JSON schema (`revised_target_prose`, `declared_omitted_to_display`, `cross_section_sync_alerts`, `unverified_context_locks`), intercepts silent CLI timeouts (`finished_reason == "print_timeout"` with exit `0` -> exit `124`), writes SHA-256 `evidence_refs`, and emits `<= 200`-word receipts; `scripts/install_flat_host_shims.py` also installs the standalone `manuscript-delegate-pass` flat entry point and auto-refreshes installed locale shims.
- **Zero-False-Positive Numeric Overload Diagnostic (`PROSE018`):** added `inline-numeric-overload-candidate` to `scripts/audit_prose_patterns.py` (with literature citation `[1, 2]` immunity and configurable `style_profile` thresholds) plus selective numeric reporting manual checks in `scripts/audit_candidate_text.py` and 7 new deterministic offline regression suites (`40` total checks) mirrored byte-identically across `en`, `zh-TW`, and `zh-CN`.

### Changed

- **Two-Stage Evidence-Value Triage, Selective Numeric Reporting & `Edit Scope != Context Anchor Scope` (`en`, `zh-TW`, `zh-CN`):** updated `SKILL.md`, `results-and-explanation.md` (Step 3 + `Pre-writing evidence-value triage and display–prose division of labor`, Missing-Context Fail-Safe, and Anti-Methods-Echo Rule), `execution-and-acceptance.md`, `lifecycle-and-routing.md`, `universal-integrity.md`, `paper-review/SKILL.md`, and `paper-review/references/display-notation-provenance.md` to separate result salience (Stage A) from three-condition numeric reporting (Stage B: magnitude calibration, verdict-shifting intervals, substantive subgroup exceptions) while restricting neighbor-only inspection to `Class D` surface repairs.

## [1.6.0] - 2026-11-26

### Added

- **Guided 5-Step Results Arc & Macro-to-Micro / Shallow-to-Deep Progression** across `SKILL.md`, `results-and-explanation.md`, `universal-integrity.md`, and `USER_GUIDE*.md` (`en`, `zh-TW`, `zh-CN`): requires non-specialist orientation (analytical purpose + plain-language axis/direction guide) before bare numbers, immediate `"so what"` closure, and cumulative progression from aggregate benchmarks to subgroups/limits and back to the study's Hypothesis, `SQ/RQ`, and Overarching Goal.
- **Second-Wave AI-Tell, Given-to-New Flow, Anti-Echo & Polysemous Modifier Rules** in `banned_words.md` and `prose-and-citation-editing.md` (`en`, `zh-TW`, `zh-CN`): contextual diagnostics for negative parallelisms, dangling `-ing` trailers, copula avoidance, synonym cycling, Chinese academic/buzzword stock phrases (`賦能`, `抓手`, `閉環`, `在當今…背景下`, `值得注意的是`, `綜上所述`), `While ...` anti-echo limits (`<= 8` words), plural-subject single-number qualifiers, and disambiguation of everyday cross-disciplinary terms (`local`, `conditioning`, `calibration`, `agent`).
- **Deterministic Linters & Host Discovery Helpers** (`scripts/audit_companion_limits.py`, `scripts/audit_figure_style.py`, `scripts/install_flat_host_shims.py`) and extended `audit_prose_patterns.py` (`PROSE014`–`PROSE017`, plus LaTeX `.tex` prose unwrapping) / `audit_text_consistency.py` (`.bib` + comment-stripped `.tex`) / `audit_candidate_text.py` / `run_regression_tests.py` (33 checks) mirrored byte-identically across all three locales.
- **Antigravity Host Support & Standalone Large Visuals / LaTeX/Word Output Support:** Documented explicit **Antigravity** workspace/global discovery and one-level `scripts/install_flat_host_shims.py` installation across `README.md`, `README.zh-TW.md`, and `README.zh-CN.md`; added 24 banner-free standalone PNG comparison figures rendered in two-column `Before` | `After` README tables across `en`, `zh-TW`, and `zh-CN`; explicit LaTeX (`.tex`/`.bib`, `booktabs`, `threeparttable`, vector `.pdf`), Word (`.docx` OOXML three-line tables & `w:tblHeader`), and Markdown deliverable guidance backed by `COMP007`–`COMP009` checks in `audit_companion_limits.py`.

## [1.5.0] - 2026-11-26

### Added

- Mandatory Pre-Draft Alignment Blueprint (`Pause Before Full Section Prose`) for new Introductions, core sections, and structural reorganizations: outputs a first-sentence outline, `WHAT / WHY / HOW` + claim/evidence/boundary/bridge table, and host-journal register with plain-language first-use onboarding of borrowed terms before drafting full paragraphs.
- Four-move Introduction narrative funnel and scope-contrast transition pattern across English, Traditional Chinese, and Simplified Chinese guides.
- Default scientific data-figure and three-line table conventions (zero baked-in figure titles, `(a)` `(b)` `(c)` panel tags, generous print-size typography and `wspace`, outside-axis legends, no in-plot value/threshold text clutter, dedicated cutoff ticks, boxplot+jitter for >10 compatible pre-grouped items or dot-plot/table fallback, `-$40K` formatting, caption clarity when test target differs from plotted summary, and CJK-safe font stacks), while excluding conceptual/architecture flowcharts from Matplotlib and routing them to diagram workflows (`diagram-design`).
- Ten-Point Anti-Miss Pre-Delivery Ledger across `execution-and-acceptance.md`, `paper-review/SKILL.md`, and the psychometric/LLM domain modules, plus chunked anti-timeout review discipline and synthetic Before/After walkthroughs in all three READMEs and usage guides.

### Changed

- Extended `audit_candidate_text.py` manual checks and `run_regression_tests.py` (now 28 checks, mirrored identically across `-zh-tw` and `-zh-cn`) to cover host-journal term onboarding and cross-surface propagation of bundled condition caveats.

## [1.4.3] - 2026-11-12

### Fixed

- Require source-version-bound layout evidence for each formatted candidate in
  a stage-aware handoff; catch missing companion renders and stale renders
  even after a candidate's declared hash is refreshed. Mixed-format companions
  require evidence unless explicitly identified as non-layout deliverables.
- Catch common formatted document candidates mislabeled as text-only in stage-aware records, while
  keeping a Word file used only as context outside the layout gate.
- Label plain-text scan results as configured checks and keep manual syntax
  and reader-flow review visible. Identify legacy handoff coverage explicitly.

## [1.4.2] - 2026-11-08

### Changed

- Make the existing Results walkthrough distinguish necessary first-use decoding
  from a supported comparative interpretation and a joint cross-layer finding.
  Keep reference direction and inferential levels explicit without requiring
  a speculative mechanism or a closing sentence after every value.
- Plan the shared question's answer before rewriting across Results layers;
  bind its evidence to the current figures, supplement and analysis definition.
  Check proposed external interpretations against the current sources, and
  reconcile numbered citations in both directions without certifying partial reads.
- Carry measurement/scoring caveats and repeated-run reporting rules into
  dependent claims. Distinguish ranges, median p-values and significant-run
  counts; inspect existing supplementary coverage before reporting omissions.
- Align interpretation placement with an author-approved integrated or separate
  Results/Discussion arrangement, and disclose an unavailable project overlay.
  Mirror the scoped guidance in Traditional and Simplified Chinese.

### Added

- Fourteen fictional editorial cases covering interpretation, measurement,
  cross-layer synthesis, replication, citation reconciliation, source and
  selection identity, partial evidence and narrow no-change controls. Their
  deterministic tests check input integrity, not semantic task performance.

### Fixed

- Report undecodable, empty, missing or malformed inputs as source-read
  findings in consistency and prose scans. Avoid a clean scan with no
  readable material, and withhold missing-lock conclusions for unread scopes.

## [1.4.1] - 2026-11-06

### Changed

- Verify each in-scope Word data table and continuation page at handoff using
  the exact saved Word layout. Record printable borders, heading spans,
  continuation headers and notes separately from verified venue requirements.

## [1.4.0] - 2026-10-29

### Added

- Traditional and Simplified Chinese entries for academic writing and paper
  review, with 64 translated entry/reference documents and Chinese usage guides.
- Source-bound locale integrity checks for stale translations, protected English
  examples, local references, and exact safe helper/asset mirrors.

### Changed

- Publish plugin 1.4.0 metadata and six-entry adapter packaging. The English
  guidance, six audit operations, manuscript-state schema and review-only
  permissions are unchanged. Marketplace catalog and local cache updates remain
  separate from this release.

## [1.3.24] - 2026-10-28

### Changed

- Make the existing Results reader walkthrough inspect the boundary between a
  finding and its explanation as continuous prose. Identify the observed
  comparison being interpreted; repair missing relations through a named
  referent, necessary comparison, premise order or appropriate clause joining.
- Preserve useful short sentences and existing clear prose. Sentence length,
  added connectors and fluent wording do not establish logical continuity;
  missing evidence must not be replaced with an invented mechanism.
- Route repeated result-explanation discontinuities through the existing
  independent cold-reader procedure, with located findings rather than a
  generic fluency verdict. No new mandatory agent count, review round, state
  schema, audit operation or manuscript-wide rewrite is introduced.

### Added

- Eight fictional cross-design writing requests covering average/tail error,
  means/spread, qualitative attribution, model-rule versus explanation,
  normalization, conceptual reasoning and no-change/grammar-only controls.
  Fixture and route checks validate packaging only; actual paired writing and
  anonymous reader findings are assessed separately, not as semantic unit tests
  or a guarantee that future writing will be error-free.

## [1.3.23] - 2026-10-27

### Changed

- Make the existing summary route recover the current research goal, work,
  comparison units/dimensions/levels and scope before choosing sentences.
  Preserve clear author wording and the requested paragraph functions;
  recruitment, geography or a model comparison must not replace the goal.
- Apply that distinction in the existing exact-candidate reader walkthrough.
  A sequence of correct steps, SQ labels, a stored plan or a clean word scan
  does not establish that the completed paragraph communicates the study.
  Surface-only edits, already clear prose, conceptual and qualitative designs
  retain their scope; no fixed question count or opening template is introduced.
- Separate concern closure from edit completion in the existing comment ledger
  and handoff: preserve the original selection/question, locate the current
  answer, and record addressed/partial/open/unverifiable with a reason without
  replacing manuscript-state statuses or resolving Word comments. Language scans
  and preservation checks do not certify that a reader's original doubt is gone.
- Clarify bilingual README inputs/outputs for passage, section and whole-paper
  work, with compact navigation across sections and companion files. Shorten
  the writing skill and plugin descriptions without changing skill identities,
  adapter operations, permissions or invocation policy.

### Added

- One hypothetical research-identity teaching case with transfer and no-change
  controls; seven public fictional writing requests and structural route/link/
  bilingual table checks. Private application prose and unapproved candidates
  remain task-local. Structural coverage is not a semantic quality certificate.
- A concern-closure teaching case and six hypothetical cross-design controls
  covering rationale, connector-only edits, distinct tests, no-change, multi-part
  requests and unavailable sources. Actual private-case reader reports remain
  separate from the fixture/routing tests; no manuscript or comment was changed.

## [1.3.22] - 2026-10-24

### Changed

- Bind comment-driven revisions to the current effective selection and full
  thread. Preserve usable unselected wording and distinguish reading scope from
  edit scope; explicit larger instructions and demonstrated minimal dependencies
  remain valid exceptions. Check the exact candidate diff and its reader functions.
- Treat source changes, missing/deleted/multiple anchors and unresolved thread
  mappings as uncertainty, not permission to guess. Keep file editing, proposed
  wording, replies and resolution separately authorized; older examples supply
  style and argument structure rather than current study facts.
- Make the existing reader walkthrough recover a comparison layer's contribution,
  supported finding and relevance to the next comparison from the actual prose.
  Correct sentence pairs, values and question labels alone do not establish that
  relation; no fixed roadmap or analysis-permission gate is introduced.

### Added

- An optional read-only comment-target inspector with snapshot SHA256 binding,
  revised-text projection, range/point/overlap diagnostics and reply relationships.
  It is not a new registered adapter operation, an editor or a quality certificate.
- Synthetic OOXML/CLI tests and sixteen hypothetical revision cases, including
  no-change, explicit expansion, true dependencies, locked neighbors, conceptual
  prose, stale sources and proposal-only controls. Structural passes and actual
  revision behavior are assessed separately; no general improvement is claimed.
- Ten synthetic comparison-layer controls cover empty sequence labels, numerical
  inventories, interrupted explanations, unsupported analysis gates, source drift,
  no-change, limited scope, missing evidence and a non-survey application.

### Fixed

- Preserve lexical nonbreaking hyphens in comment selections; mark font-specific
  symbols, conditional hyphens and complex-field spans as uncertain instead of
  silently treating an incomplete projection as a plain text range. Use XML order
  to avoid flagging protected content outside the selection at the same text offset.
- Return ASCII-safe JSON on CLI success and error paths, preserving decoded Unicode
  text and paths under non-UTF-8 output encodings. Add direct regression controls.

## [1.3.21] - 2026-10-20

### Changed

- Make process descriptions traceable through inputs, actions, outputs, and
  paragraph handoffs. Distinguish configuration from repeated actions and
  optional additions from prerequisites, diagnostics, and stopping branches.
- Integrate the existing reader walkthrough with a source-bound workflow test
  and a hypothetical worked example. Keep grammar-only work narrow, preserve
  clear conceptual or procedural prose, and expose unavailable method facts.
- Keep automated scan results, parent walkthrough findings, and actual
  independent-reader evidence separate without another checklist or ledger.

### Added

- Twelve hypothetical cross-domain cases, including no-change, locked-wording,
  missing-evidence, local-neighbor, and grammar-only controls. Fixture and public
  file checks do not establish semantic correctness or human comprehension.

## [1.3.20] - 2026-10-19

### Changed

- Explain each supplementary item's reader function at first substantive use,
  verify its actual contents, and keep later pointers concise. Preserve useful
  parenthetical references and avoid a navigation sentence for every result.
  In review-only tasks, retain clear pointers unless a concrete reader problem
  warrants a change.
- Keep numbering dependencies, single-run inference, cross-run summaries, and
  respondent versus run-level variation distinct in supplementary references.

### Added

- Ten hypothetical supplementary-reference cases with retention, limited-scope,
  qualitative, unavailable-source, and statistical-reading controls. Structural
  and packaging regressions are separate from semantic behavior assessment.

## [1.3.19] - 2026-10-19

### Changed

- Make explanation timely within coherent result units, with explicit bridges
  when the quantity or analytical level changes. Keep functioning multi-value
  findings and central negative results rather than adding prose rituals.
- Strengthen existing continuity checks across literature, context, Methods,
  Discussion, and limitations; assess acronym load as well as definitions.
- Clarify shared-scale, significance, practical-importance, and whole-model
  inference boundaries without adding a new checklist or state schema.

### Added

- Sixteen hypothetical behavior cases with protected facts and no-change controls,
  plus fixture/routing regressions. Semantic behavior is assessed separately;
  deterministic checks do not certify reader comprehension or scientific accuracy.
- Worked layered-explanation examples in the existing context-case guide.

## [1.3.18] - 2026-10-16

### Changed

- Make the paragraph-opening extended-outline example explicit in the writing
  skill's routing and teaching cases. Add a reusable hierarchy grounded in an
  author-supplied example, while keeping article structure and paragraph counts
  genre-dependent and preserving source-verification boundaries.
- Align plugin, adapter, documentation, and integrity-test version metadata.

## [1.3.17] - 2026-10-16

### Changed

- Remove the testing badge from both README openings and explicitly name Codex,
  Claude Code, OpenCode, Hermes Agent, and other Agent Skills-compatible agents.
  Keep host-dependent tool/integration limits clear. The approved cover and
  social-preview images are unchanged, as are internal tests and CI behavior.
- Add regression coverage for the README presentation and align release metadata.
  Skill behavior, state schema and runtime public-file closure are unchanged.

## [1.3.16] - 2026-10-16

### Added

- A README workflow cover starting with Frame & Outline, with a shared
  terminology record across all five writing and review stages.
- A separate 1280x640 social-preview image identifying this plugin as part of
  ai-research-skills, plus regression checks for image delivery and README entry points.

### Changed

- Shorten and align the English and Traditional Chinese READMEs, explaining the
  two skills, task-scoped checks, shared records, four-pass review, installation,
  and five directly usable prompts. Update the usage-guide introductions to match.
- Refresh plugin and adapter release metadata without changing skill behavior,
  the state schema, or the portable bundle's public-file closure.

## [1.3.15] - 2026-10-15

### Added

- A task-scoped stage checklist connecting outline, pre-draft plans, post-edit
  checks, chapter closure and four-pass manuscript review to located evidence.
- Stage-aware handoff coverage schema 2 with explicit action/checkpoint routing,
  declared dependency invalidation and compatibility with legacy scope records.
- Thirty-two regression tests and eight reusable cross-domain writing probes.

### Changed

- Reuse one paper-bound state and terminology record, keeping proposed names
  separate from confirmed choices. Keep ordinary handoffs concise and expand
  records at chapter/full-review boundaries without forcing project machinery
  or JSON on a local grammar edit.
- Refresh plugin and portable-adapter metadata; coverage does not certify
  chronology, honest execution, scientific correctness or prose quality.

### Validation

- The eight-case paired synthetic writing check met the same criteria before
  and after the change (8/8 versus 8/8). It demonstrates no incremental prose
  quality or efficiency improvement and is not human-reader validation.

## [1.3.14] - 2026-10-15

### Changed

- Add on-demand context-rich evidence cases with acceptable, unsafe, and
  no-change controls; distinguish fixture integrity, coverage provenance, and
  bounded semantic behavior checks from editorial or scientific certification.
- Clarify retained-item construct lineage, statistical summary/multiplicity/count
  provenance, fixed-reference profile comparisons, and superseded subquestions.
  Preserve existing prose, limitations, SM, and exact-candidate safeguards without
  introducing universal templates or word bans.

## [1.3.13] - 2026-10-14

### Changed

- Add a category overview and grouped limitation paragraphs using an
  evidence-grounded identify/explain check; keep remedies and future plans out
  of a limitations-only section, without hiding real inference gaps.
- Distinguish first display orientation from repeated-display context, preserving
  finding-led Results and reopening changed measures or comparison units.
- Reuse source-bound terminology records across drafting sessions, keeping
  proposals distinct from confirmed choices and contextual protected names.
- Align local artifact-role checks with whole-file checks and bind candidate
  receipts to state/rule hashes; disclose empty inventories and unresolved scope
  without presenting literal scan success as semantic certification.

## [1.3.12] - 2026-10-12

### Added

- An on-demand review-checklist reference with evidence, authority, coverage and
  issue status kept distinct; supplied rubric preferences remain source-bound.
- Cross-domain cases for actual clarification versus relocation, repairs without
  replies, expected findings and methods contributions, and original-resolution
  verification of apparent diagram sign conflicts.
- Paired defect/no-change probes for generated-record screening and bounded
  equivalence, plus comparison-unit and claim traceability in existing records.

### Changed

- Route the checklist only for supplied rubrics, coded reviews or version
  comparisons, without expanding grammar-only edits into full-paper audits.
- Refresh version metadata and the complete portable adapter for version 1.3.12.

### Validation

- Registration checks verify routing and fixture integrity, not scientific or
  editorial performance. The behavioral probes are bounded synthetic checks;
  they do not establish general detection rates or submission readiness.
- Four fresh independent crop-scheduling and alloy-comparison probe decisions
  met the paired defect/no-change criteria without raw-data verification.

## [1.3.11] - 2026-10-12

### Added

- An on-demand independent-reader guide for first-use meanings, paragraph
  progression and source-grounded findings, with two cold readers and an
  optional informed precision check rather than mandatory repeated reviews.
- Fourteen scoped behavioral cases and registration regressions covering
  undefined concepts, changed denominators, caption context, legitimate deferred
  method detail, research-design differences and source-dependent questions.

### Changed

- Distinguish acronym expansion from study-specific meaning, and paraphrase
  Results patterns and their contribution without requiring stock so-what
  sentences, explicit question labels or unsupported mechanisms.
- Calibrate findings against available context and preserve no-change outcomes;
  grammar-only edits do not trigger whole-section or multi-agent review.
- Refresh plugin metadata and the complete portable adapter for version 1.3.11.

### Validation

- Scoped independent AI-reader trials informed the guide and its calibration.
  A final eight-unit paired pilot met all criteria both before and after the
  narrow clarification; it demonstrates no incremental detection improvement.
  Synthetic trials and registration checks are not human-comprehension evidence
  or a guarantee of effectiveness across all manuscripts.

## [1.3.10] - 2026-10-11

### Added

- Meaning-first checks for noun chains, short comparison labels and opaque
  possessives, preserving established technical terms and requiring focused
  clarification when a relationship is not specified.
- A cross-disciplinary plain-language gate that introduces necessary concepts
  before dependent claims and preserves quantities, comparison references,
  uncertainty and the supported strength of inference.
- Ten scoped behavioral evaluation cases and two registration regressions for
  these checks. Synthetic writing probes informed targeted repairs; neither
  these probes nor registration tests certify comprehension by all readers.

### Changed

- Route local clarity checks through the existing prose reference without
  expanding bounded edits into whole-manuscript rewrites or imposing noun-count
  bans and mechanical synonym substitutions.
- Refresh the portable adapter and plugin metadata for version 1.3.10.

## [1.3.9] - 2026-10-09

### Added

- Elevate sentence-to-sentence continuity for interdisciplinary readers to a
  first-handoff and post-substantive-revision acceptance gate.
- Add a limitation triage that separates documented data/indicator/design
  boundaries from fixable errors, with scoped behavioral probes for CFA
  interpretation and source uncertainty versus processing errors.

## [1.3.8] - 2026-10-08

### Added

- A substantive reader-continuity check for dependent sentence pairs that names
  the relation and evidence rather than relying on transition words alone.
- Limitation-allocation guidance that separates inference constraints from
  procedures and findings, distinguishes precision from measurement
  comparability, frames constraints as consequences of data/design choices
  rather than manuscript defects, and links each future-data remedy to its
  specific question.
- Behavioral probes for limitation reasoning and for preserving scope on a
  bounded copyedit.

### Changed

- Make independent cold-reader review useful for complex or repeated
  comprehension failures without requiring delegation for every local edit.

## [1.3.7] - 2026-10-07

### Added

- Contextual sentence-frame-family checks for adjacent `We first / We then /
  We next` wording, with paragraph anchors and exact-candidate coverage.
- Regression boundaries for necessary procedural order, paragraph breaks,
  wrapped prose, noninitial anchors, multiple runs, and literal rather than
  connective uses of `beyond`.

### Changed

- Review sentence-pattern families rather than only identical openings, while
  preserving technical terms, matched comparisons, and actual dependencies.
- Diagnose sentence-opening `Taken together` alongside `Beyond X,` and prefer
  concrete content without imposing a phrase ban or cosmetic synonym rotation.

## [1.3.6] - 2026-10-07

### Added

- First-draft execution and handoff checks with located findings for cumulative
  progression, intended-reader comprehension, caption/body/SM allocation,
  saved-file layout, new edit identity, and the basis for venue formatting.
- An optional read-only coverage-record checker that rejects missing or stale
  evidence and distinguishes complete coverage from editorial certification.
- Failure-case regressions and behavioral probes for the first-handoff boundary,
  without making a project-specific comparison order, caption length, spacing,
  or author identity universal.

### Changed

- Explicitly separate language-scan success from section or formatted-artifact
  acceptance. Allow useful provisional work with unavailable checks disclosed.
- Refresh the portable adapter's complete public-file closure for this release.

## [1.3.5] - 2026-10-06

### Added

- Task-loaded professor-derived teaching cases for outlines, incomplete abstracts,
  reviewer responses, and check entries into the existing ABM display examples.
- Explicit source/teaching boundaries and four scoped behavioral probes, without
  making private examples or professor-specific templates universal requirements.
- Regression checks for case structure, source boundaries, loading routes, and
  the requested teaching-category order.

## [1.3.4] - 2026-10-05

### Added

- Explicit pre-draft checks for logic within paragraphs and progression between
  paragraphs, scaled to the requested writing or revision scope.
- Pattern-first Results guidance: use necessary values to support a finding
  rather than mechanically enumerate variables, groups, or panels.
- A shared direct-syntax check that preserves technical distinctions,
  conditions, uncertainty, and coherent connections between sentences.

## [1.3.3] - 2026-10-03

### Added

- Topic-sentence forward and reverse outlines, preserving actual draft evidence
  and bounded edit scope across article genres.
- Current-gap support and independent, sequential, or hierarchical question checks.
- Explicit response draft/final states and optional response-first advisor handoffs.
- Quantity-led chart selection with a filename-versus-distribution counterexample.
- Four registered behavioral scenarios with explicit acceptance criteria and
  a regression guard for their instruction routes and rubric registration.

## [1.3.2] - 2026-10-03

### Added

- Venue-first direction, format and style checks with dated official WRR/AGU
  examples; bounded edits reuse applicable profiles without a whole-paper audit.
- Map semantics, GIS provenance, table borders and plot grids, grounded in the
  original ABM Figure 1 and inspected Table 1 Word settings, not universal rules.
- Separate claim-support and reference-format checks, with actual ABM TP and
  dataset citation examples and explicit assumption/validation boundaries.
- Source-fidelity regression guards and three registered portability probes.

## [1.3.1] - 2026-10-02

### Added

- Author-provided ABM Table 1 and Figure 6 as worked display examples, preserving
  original table entries, caption text and the extracted figure image.
- Separate teaching annotations for table titles, rationales, sources and notes,
  plus figure panel mapping, encoding and uncertainty. The example note is not
  attributed to the source manuscript; model-specific values are not templates
  for other studies.
- Source-text and image-fidelity tests and a bounded cross-study transfer probe.

## [1.3.0] - 2026-10-02

### Added

- Routed section guides for Introduction/study context, Methods and assumption
  provenance, Results and supported explanations, extension-analysis Discussion
  and Limitations, Conclusion/Abstract, and figures/tables/Supporting Material.
- Chapter-closure blind-spot checks selected by research design and content,
  with scope boundaries instead of an identical checklist for every paragraph.
- Regression guards and six registered behavioral scenarios for the new guidance.
  Static checks protect the instruction contract; behavioral probes require
  separate evaluation and do not certify arbitrary manuscripts.

### Changed

- Build SM alongside Methods and Results; preserve accepted source wording and
  propagate only necessary changes across affected artifacts.
- Treat abstract structure as information functions, not universal sentence
  counts, fixed phrases, numerical bans, or invented optimization/testbed claims.
- Require final-size visual readability, functional whitespace, short captions
  and informative table notes; keep formatting choices in project overlays.
- Reconcile response promises with actual revisions, source comparisons with
  validation claims, and line locators with the designated rendered version.
- Bump the plugin version so changed skill content satisfies the existing
  version guard. No standalone legacy skill or private project state is bundled.

## [1.2.0] - 2026-10-01

### Added

- Scope-aware checks for sentences, paragraphs, subsections, chapters, full
  manuscripts, and submission packages, with targeted dependency checks when
  a local change affects definitions or claims elsewhere.
- Six behavioral evaluation scenarios covering local edits, Results synthesis,
  figure functions, reader prerequisites, manuscript claim chains, and
  cross-artifact metric changes; CI protects their continued registration.

### Changed

- Separate task scope, writing action, scientific impact, and evidence depth;
  do not make every local edit a full manuscript audit or initialize project
  machinery for a one-off request.
- Require substantive Results conclusions, distinguish observed results from
  assumptions and possible mechanisms, and check metric denominators, units,
  aggregation, and context-specific abbreviation definitions.
- Preserve accepted wording through minimum necessary changes and report
  checked, inapplicable, out-of-scope, and unavailable checks separately.

## [1.1.6] - 2026-08-10

### Changed

- Bumped the plugin from 1.1.5 to 1.1.6 so the latest skill-content updates
  are delivered to installed clients.

## [1.1.5] - 2026-08-10

### Added

- A reader-accessibility gate for nonessential field shorthand and umbrella
  labels that obscure an otherwise simple claim.
- Context-sensitive diagnostics for sentence-opening `Beyond X,` frames and
  indirect uses of `draw on`, with direct wording retained as the default when
  no meaning would be lost.
- Regression coverage distinguishing the flagged templates from a direct
  subject–verb sentence.

## [1.1.4] - 2026-08-10

### Added

- A six-part functional prose and citation audit covering transitions,
  function-preserving concision, natural scholarly syntax, claim–citation
  alignment, observable stock patterns, and dash/hyphen style.
- A project-profile check for established open compounds so exact-candidate
  audits can flag forms such as `disaster-management` when the registered
  convention is `disaster management`.
- Regression coverage for scholarly abbreviations, demonstrative openings,
  short transition-led sentences, suspended compounds, dense hyphenation, and
  registered open compounds.
- A literature-synthesis gate that orders examples by an explicit evidentiary
  logic, with broad context to the closest precedent and gap as the default
  when it fits the paragraph's function.

### Changed

- Paragraph-boundary checks now require the closing bridge to identify which
  research questions or objectives it prepares.
- Bumped the plugin from 1.1.3 to 1.1.4 so the functional prose and open-compound
  checks are delivered to installed clients.

## [1.1.3] - 2026-08-10

### Added

- An exact-candidate audit that checks the final proposed passage against the
  active project's terminology, forbidden variants, and discouraged prose
  patterns, and records the candidate hash.
- Regression coverage for candidate rewrites, legacy terminology registries,
  accepted-view DOCX extraction, and Word comment-reply linkage.

### Changed

- Lightweight edits now retain a mandatory post-rewrite candidate gate; any
  later wording change invalidates the earlier result.
- Text consistency audits accept legacy `avoid` terminology fields, apply
  token-aware matching, exclude deleted Word text and comments, and block
  non-auditable semantic-lock schemas instead of silently passing them.
- DOCX structure reports now include revision, comment, and reply authors plus
  orphaned reply-parent identifiers.
- Bumped the plugin from 1.1.2 to 1.1.3 so the exact-candidate audit and related
  integrity fixes are delivered to installed clients.

## [1.1.2] - 2026-08-03

### Changed

- Reframed the bilingual README around the complete manuscript lifecycle, from
  research framing and argument architecture through extended outlining,
  evidence-led drafting, bidirectional alignment, four-pass top-to-bottom
  review, revision propagation, and exact-package verification.
- Documented compatibility with ChatGPT, Codex, Claude Code, OpenCode, Hermes
  Agent, and other clients that implement the open Agent Skills format.
- Replaced client-specific skill invocation prefixes in user-facing prompts and
  interface defaults with portable natural-language skill names.
- Bumped the plugin from 1.1.1 to 1.1.2 so the updated interface defaults are
  delivered to installed clients.

## [1.1.1] - 2026-08-02

### Added

- A selectively loaded display, notation, and provenance module with an
  equation-symbol ledger and an end-to-end trace for derived figure and table
  quantities.
- Routing and boundary evals for derived displays, simple descriptive displays,
  and comment replies that are not verified by the current artifacts.

### Changed

- Cross-round review now separates reviewer instructions, author replies, and
  changes verified in the active manuscript and companion files.
- A resolved comment thread or response-letter claim no longer establishes
  `RESOLVED` without current-artifact evidence.
- Bumped the plugin from 1.1.0 to 1.1.1.

## [1.1.0] - 2026-08-02

### Added

- An explicit extended-outline and paragraph-contract workflow linking function,
  claim, evidence, development, and paragraph-to-paragraph bridges.
- A project style profile for language variant, protected technical terms,
  allowed repetition, and discouraged phrases.
- `audit_prose_patterns.py` for deterministic diagnostics of exact duplication,
  repeated sentence openings and multiword phrases, stock phrasing, and
  candidate nontechnical word overuse.
- Progressive `paper-review` references for psychometrics and SEM; AI, LLM,
  ABM, and computational studies; water, CNHS, policy, and uncertainty; and
  flood, hydrodynamics, and catastrophe modeling.
- Routing and boundary evals for hybrid module selection, material ambiguity,
  neutral domain review, explicit Ethan-style composition, and cross-round
  evidence limits.

### Changed

- Generalized `paper-review` into a cross-disciplinary reviewer orchestrator
  that infers the smallest sufficient module set from the conversation and
  manuscript.
- Made Ethan-style review and named lab-project precedents explicit-only
  overlays instead of default behavior for water or modeling papers.
- Expanded the full review pass to separate necessary technical repetition from
  avoidable prose repetition and to assess observable formulaic patterns
  without inferring AI authorship.
- Bumped the plugin from 1.0.0 to 1.1.0.

## [1.0.0] - 2026-08-02

### Added

- A managed-project workflow with authority sources, semantic locks, fact and
  terminology registries, question-to-evidence alignment, issue status,
  release candidates, and exact-artifact checks.
- Study-design adapters for quantitative, experimental, qualitative, mixed,
  computational, AI/LLM, evidence-synthesis, theoretical, framework, methods,
  and data papers.
- Deterministic audits for manuscript state, text consistency, Word OOXML
  structure, and regression cases.
- A mandatory functional-completeness retrospective after every review,
  revision, audit, or release check.
- The separate `paper-review` skill, implemented as an evidence-safe
  Ethan-style water, CNHS, ABM, flood/hydrodynamics, uncertainty, and AI review
  overlay.

### Changed

- Rebuilt `academic-writing-skills` around the full manuscript lifecycle,
  bidirectional evidence alignment, change-impact classes, negative-space
  review, and blocking release gates.
- Separated universal integrity, study-design checks, domain conventions,
  reviewer preferences, venue requirements, and project-specific state.
- Replaced fixed IMRAD and section-template assumptions with reader-function
  routing across manuscript archetypes.
- Replaced unsupported “explain why” requirements with evidence-calibrated
  mechanism and interpretation rules.
- Bumped the plugin from 0.3.3 to 1.0.0 because the architecture and bundled
  skill set changed materially.

### Removed

- Legacy style checklists and fixed templates that duplicated the new
  lifecycle core or promoted project and reviewer preferences to universal
  rules.

## [0.3.3] - 2026-07-27

### Added

- A mandatory comprehensive-manuscript review for top-to-bottom,
  paper-ready, and final-release requests. The workflow records evidence while
  moving from document structure through headings, sections, paragraphs,
  sentences, terminology, displays, and evidence provenance, then repeats the
  review in reverse after editing.
- Explicit gates for orphan text between parent headings and subsections,
  author-specified paragraph counts, conceptual sentence and paragraph
  handoffs, sentence necessity, standalone-artifact abbreviations, and model
  display names versus technical identifiers.
- Rendered page-break semantics for continued tables and a reproducibility
  provenance gate for runtime, token, cost, call-count, and hardware records.
- Two behavioral evals covering hierarchical manuscript review and
  supplementary-table pagination with suspicious duplicate workload values.

### Changed

- Submission reporting now separates technical paper-ready,
  author-action-required, and fully submission-ready states.
- Plugin version bumped from `0.3.2` to `0.3.3`.

## [0.3.2] - 2026-07-27

### Added

- A reader-encounter-order rule that introduces the purpose and object of an
  assessment before its criteria or metrics, and requires source labels to
  match the actual provenance scope.
- A statistic-claim alignment gate that separates visual observations,
  descriptive summaries, and inferential claims and matches each claim to the
  estimand and hypothesis tested.
- Conditional measurement-model checks for studies using latent variables or
  multi-question measures.
- Bidirectional main-text and supplementary-material checks, removal of
  drafting scaffolds, cross-artifact invariant checks, and submission-package
  rebuild verification.
- Figure-placement and embedded-versus-standalone figure synchronization
  checks.
- Two behavioral evals covering reader order and statistic-claim alignment,
  and cross-artifact submission integrity.

### Changed

- Plugin version bumped from `0.3.1` to `0.3.2`.
- The new rules are field-agnostic and store no paper-, journal-, sample-, or
  template-specific values.

## [0.3.1] - 2026-07-21

### Added

- `references/results_writing.md`: a Results-specific workflow for selecting
  the current evidence baseline, organizing prose around patterns rather than
  inventories, avoiding Methods duplication, grounding each number in the
  source actually cited, and distinguishing descriptive, within-group, and
  formal between-group comparisons.
- Two behavioral evals covering reader-visible evidence and subgroup
  comparison boundaries.

### Changed

- Results guidance now uses `main pattern -> selective evidence -> result-level
  synthesis` as the default arc. A mechanism is included only when directly
  supported, preventing descriptive or associational findings from acquiring
  invented causal explanations.
- Figure-text and claim-evidence audits now check authoritative artifact
  versions, reader-visible support, exact source attribution, sample counts,
  model names, and run counts in both directions.
- Plugin version bumped from `0.3.0` to `0.3.1` so marketplace installs receive
  the updated skill content.

## [0.3.0] - 2026-06-30

Calibrated the skill against a corpus of a water-resources advisor group's own
published papers (the corpus analysis is kept private to the maintainer). The
rules below were verified against that corpus and passed a multi-angle
adversarial gate (contradiction, corpus-faithfulness, dogfooding, anonymization,
cross-reference, apply-time usability) followed by a skeptic adjudication pass.
All additions are field-agnostic; group-specific values belong in
`.paper/style_overrides.md`.

### Added

- **Study Area section checklist** in `references/section_checklists.md` (the
  skill previously had none): a four-move funnel (name-and-quantify or a
  first-person testbed selection, stakes via a "However" pivot, an optional
  institutional or legal layer, and a mandatory testbed justification),
  two-layer hedging, a justify-every-choice lint, and an explicit carve-out
  that the abstract "no study area first" rule does not apply here.
- **§1.9 Paragraph-To-Question Alignment** in
  `references/writing_principles.md`: align Introduction review paragraphs,
  Results threads, and Conclusion findings to the research sub-questions
  (P2 to SQ1, P3 to SQ2), stated as a default to aim for rather than a rigid
  rule.
- **`references/style_overrides_customization.md`**: a generic template for
  calibrating a group's own overrides (a corpus-measurement recipe, a
  field-native word allow-list, the universal stock-phrase hard-flag list, an
  em-dash budget method, and per-section prompts). Registered in the integrity
  test manifest.
- Introduction, Abstract, Results, Discussion, and Conclusion checklist items
  for the patterns the corpus surfaced: reporting frames, who/where/time in the
  abstract WHERE, an optional forward-looking closer, figure-first Results
  openings, an opt-in certainty-grading ladder and validation-before-projection,
  a mandatory enumerated Limitations-and-future-work subsection, and a
  conclusion that mirrors the introduction's numbered objectives with a
  capability-phrased generalizability sentence.

### Changed

- **§1.1 Findings First** now scopes its figure-first ban to the abstract and
  finding-density prose, and permits a figure-first callout in Results when the
  finding's magnitude and its mechanism follow immediately in the same
  paragraph.
- **§2.1 No Overclaim** exempts the neutral reporting frame "the results
  show/showed that ..." (the hedge lives on the interpretation that follows,
  not on the frame). An unhedged causal or predictive verb after the frame
  still trips the overclaim and causal-claim audits.
- **`references/banned_words.md`**: a new Field-Native Exemptions subsection
  turns field-native words ("robust", "comprehensive", "facilitate") into a
  density check rather than a per-occurrence ban; "novel"/"first" are
  permitted-but-hedged in body sections when fenced by "to the best of our
  knowledge" and routed to a priority check, and stay banned in the abstract.
  The §6 overclaim table and the em-dash rule cross-reference the exemptions.
- Directional expectations in the Introduction are now optional rather than
  expected, and grand-narrative openers are discouraged.

### Notes

- Anonymization: a pre-existing advisor-group name in
  `references/writing_principles.md` §4.4 was generalized to "some advisor
  groups"; no advisor, paper, or basin is named anywhere in the skill.

## [0.2.4] - 2026-06-14

### Added

- **§4.10 "Each Paragraph Hands Off To The Next"** in
  `references/writing_principles.md`: a paragraph's final sentence must set up
  the next paragraph (a consequence, limitation, or open question it raises), so
  the reader feels the next question coming. Forbids both dead-stop endings and
  connective-only bridges (a "However," bolted on the start of the next
  paragraph in place of a real handoff). Complements §4.5 (transitions as a
  post-structure polish step) and §4.8 (plain, not ornate).

## [0.2.3] - 2026-06-11

### Added

- **§1.8 "Results Answers The Questions; Discussion Extends Beyond Them"** in
  `skills/academic-writing-skills/references/writing_principles.md`, plus a
  matching Discussion checklist line in `references/section_checklists.md`
  (plugin `0.2.2 -> 0.2.3`). Makes the Results/Discussion boundary explicit:
  Results answers the research questions (finding -> mechanism -> question);
  the Discussion extends beyond them (cross-result synthesis, boundary,
  positioning, implications, limitations) and is not a paragraph-by-paragraph
  re-answer (that 1:1 mapping is the Conclusion's job). The skill already
  encoded the anti-restate spirit; this adds the explicit "beyond the
  questions" framing.

## [0.2.2] - 2026-06-07

### Added

- **§1.7 "Emphasis In The Subject (End-Focus)"** in
  `skills/academic-writing-skills/references/writing_principles.md`
  (plugin `0.2.1 → 0.2.2`). Adds a sentence-level rule to §1 (Structure
  And Logic): put the main point in the grammatical subject and main
  clause, relegate secondary information (time, place, method genealogy,
  hedges) to subordinate clauses with the heaviest/newest material at the
  end (end-weight), and never split the subject from its verb with a
  time/place adverbial. Extends §1.1 (findings first) to the sentence
  level. The principle was already carried in downstream copies
  (`~/.claude/ACADEMIC_WRITING.md`, the 0.2.0 plugin cache); committing it
  to source so it survives plugin re-sync from `@main`.

## [0.2.1] - 2026-05-23

### Fixed

- **`claim_evidence_audit.md` is now schema-aware of `.paper/claims.yml`**
  (`skills/academic-writing-skills/references/claim_evidence_audit.md`,
  plugin `0.2.0 → 0.2.1`). Cross-plugin friction surfaced by Stage 7-8
  dogfood (`~/.claude/audits/dogfood_runs/2026-05-23-paper-memory-academic-writing-stage-7-8/VERIFICATION.md`
  F-cross1): SKILL.md prominently says *"When `.paper/claims.yml` and
  `.paper/figures.yml` exist (produced by `paper-memory-builder`),
  use them as ground truth instead of re-reading the manuscript"* —
  but `claim_evidence_audit.md`, the actual workflow doc, had **zero
  mentions** of any schema field (`evidence_artifacts`, `status`,
  `risk`, `sentence_in_manuscript`, `figures[].supports_claims`).
  An agent walking the audit doc had to either re-read the manuscript
  (defeating the contract) or guess how to map the YAML.
  - Adds a new `## When .paper/claims.yml is present (schema-aware
    audit, v0.2.1+)` section that maps each schema field to an
    audit-table column.
  - Documents the **status → certainty allowed** mapping:
    `supported` → direct verbs OK; `draft` → hedged verbs only;
    `gap` → NONE, must apply Disposition (1-5).
  - Documents **status transitions during audit** (e.g. `gap → draft`
    when Disposition 5 adds evidence; `draft → supported` when audit
    confirms wording matches evidence strength) so changes can be
    recorded in `.paper/revision_history.yml`.
  - Documents the **figures.yml cross-check** — every claim with
    `figure_or_table` entries should appear in the corresponding
    `figures[].supports_claims` list; mismatches flag for
    `paper-memory-builder` refresh.
  - Includes schema-aware audit pseudocode showing how to walk
    `claims.yml` while enforcing the anti-leakage rule.
  - Same shape of fix as the v0.3.13 (PR #97) F1 fix on the
    `research-context-compressor` Output spec (consumer-side
    workflow doc gains schema awareness so the producer-side
    contract is operational at workflow level).
  - Pure additive prose change to one reference file — no schema
    changes, no SKILL.md edits, no behaviour change for users
    auditing without a `.paper/claims.yml` present (they still
    follow the legacy generic-audit workflow above).

### Added

- **CI `skill-version-guard` job** (`.github/workflows/test.yml`).
  Blocks a PR that changes `skills/` content without also bumping
  `.claude-plugin/plugin.json` `version`. The marketplace plugin
  cache is keyed on the version string, so an un-bumped skill change
  ships to `main` but never reaches user installs. The `0.2.0`
  release itself was a fix for exactly this — the `§8 step 10`
  change had merged without a version bump (dogfood finding V1b).
  This guard makes that a hard CI failure at PR time. Workflow-only
  change; no plugin version bump needed (the guard does not fire on
  `.github/` edits).

## [0.2.0] - 2026-05-21

### Added

- `.github/workflows/test.yml` — runs `python -m pytest tests/ -q` on
  push + PR to `main`.

### Changed

- **Plugin version `0.1.0` → `0.2.0`** (`.claude-plugin/plugin.json`).
  Required so the §8 step-10 change below actually reaches user
  installs: the marketplace plugin cache directory is keyed on this
  version string. A 2026-05-21 Phase 9 behavioral verification found
  step 10 was correct on `main` but absent from the cached `0.1.0`
  bundle — the change had shipped to the repo but not to installs.
  Bumping the version forces a fresh cache directory on
  `claude plugin update academic-writing-skills@ai-research-skills`.
- **§8 Self-Audit gains a mandatory claim-gap cross-reference (step 10).**
  The 2026-05-20 `ai-research-skills` dogfood found a real gap: a
  banned-word / overclaim audit could pass a sentence as
  linguistically clean while that sentence asserted a claim the
  `paper-memory-builder` memory layer recorded as `status: gap`
  (unevidenced). The skill consumed `.paper/claims.yml` as a context
  *source* (§4) but never cross-referenced audited prose against the
  `gap` status. Step 10 now makes it mandatory: every assertive
  sentence mapping to a `status: gap` claim must be flagged
  `[MATERIAL GAP]`, on overclaim / banned-word / claim-evidence
  audits alike — a clean-prose verdict never overrides a `gap`
  finding. Step 10 carries an inline `claims.yml` row-schema note
  (`id` / `text` / `status` one of `draft | supported | rejected |
  gap`) so a session that has not loaded `paper-memory-builder` can
  still execute it, plus an "assertive sentence" heuristic. Closes
  the dogfood C2 PARTIAL finding for audits orchestrated through
  `SKILL.md` §8 — a future caller that runs a banned-word pass as a
  standalone subagent without loading `SKILL.md` is out of this
  step's reach.
- **Frontmatter description surfaces the `paper-memory-builder`
  upstream-dep ordering hint.** Body text already explained the
  contract ("if `.paper/claims.yml` exists, prefer it; refresh via
  paper-memory-builder if changed", lines 96-100) and
  `WenyuChiou/ai-research-skills/CONTRIBUTING.md` §2 documents the
  cross-skill artifact contract — but the frontmatter `description`
  field never mentioned it. Auto-trigger by Claude Code routes via
  description-keyword matching, so the trigger-time hint to consider
  running `paper-memory-builder` first for multi-section /
  claim-evidence / reviewer-response work was missing. Closes the
  D6 / Phase 2 Item #6 gap surfaced by the `ai-research-skills`
  Task #27 dogfood walk.

### Fixed

- `tests/test_skill_integrity.py` — pre-existing bug: tests pointed at
  `ROOT / "SKILL.md"` and `ROOT / "references/..."`, but the
  2026-04-26 marketplace migration (commit
  [`fca3dc7`](https://github.com/WenyuChiou/academic-writing-skills/commit/fca3dc7))
  moved both under `skills/academic-writing-skills/`. Tests had never
  run in CI (none was configured) so the breakage was silent. Updated
  to use `SKILL_DIR = ROOT / "skills" / "academic-writing-skills"`.

## [0.1.0] - 2026-05-13

The initial published version. Captures the skill as it stood at
commit [`a04dee7`](https://github.com/WenyuChiou/academic-writing-skills/commit/a04dee7)
("Strengthen skill with 6 audit-driven additions"), the HEAD on
`main` when this CHANGELOG was first added.

### Included

- `SKILL.md` — Claude Code skill manifest with frontmatter + the
  full academic writing workflow (manuscript revision pipeline,
  banned-word + humanise pass, claim-evidence audit, journal-format
  check, reviewer response).
- `references/` — reference files for §4.x writing principles
  (no invented compound terms, colon/semicolon limits, domain-native
  vocabulary, …).
- `tests/test_skill_integrity.py` — pytest covering frontmatter
  validity, required-files presence, mojibake checks, eval shape,
  and bilingual README cross-reference.
- Bilingual `README.md` + `README.zh-TW.md`.
- `LICENSE` (MIT).
- `.claude-plugin/plugin.json` so the root SKILL.md is picked up by
  the `WenyuChiou/ai-research-skills` marketplace.

### Known limitations (as of 0.1.0)

- No GitHub Actions CI yet — pytest is run locally before each
  commit. (CI added in [0.2.0] above.)
- Tested by one graduate-student researcher; not corpus-scale
  validated.
- Domain lean: water-resources / agent-based modeling phrasing
  conventions surface in some references; the core workflow is
  domain-neutral.

[Unreleased]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.8.0...HEAD
[1.8.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.7.1...v1.8.0
[1.7.1]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.7.0...v1.7.1
[1.7.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.4.3...v1.5.0
[1.4.3]: https://github.com/WenyuChiou/academic-writing-skills/compare/f1e27b9b6991b898dda576b76846fc728cd2f8b0...v1.4.3
[1.4.2]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.4.1...f1e27b9b6991b898dda576b76846fc728cd2f8b0
[1.4.1]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/WenyuChiou/academic-writing-skills/releases/tag/v1.4.0
[1.3.24]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.3.23...v1.3.24
[1.3.14]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.3.13...v1.3.14
[1.3.10]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.3.9...v1.3.10
[1.1.1]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.1.0...main
[1.1.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.3.3...v1.0.0
[0.3.3]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.3.2...v0.3.3
[0.3.2]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.2.4...v0.3.0
[0.2.4]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/WenyuChiou/academic-writing-skills/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/WenyuChiou/academic-writing-skills/releases/tag/v0.1.0
