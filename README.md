# Academic Writing Skills

[![plugin version](https://img.shields.io/badge/plugin-v2.3.0-blue.svg)](./CHANGELOG.md)
[![license](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

Part of [ai-research-skills](https://github.com/WenyuChiou/ai-research-skills).

**Write tighter papers grounded in your actual evidence—without risking invented citations or overwritten `.docx` formatting.**

- **Evidence-locked by default:** separates confirmed results, cited mechanisms, and author-locked terms; never fabricates numbers or references.
- **Built for real submission workflows:** one-command `.docx` / `.tex` / `.md` manuscript doctor (`manuscript_check.py`) + bidirectional `.docx`/`.md` citation audit (`audit_citations.py`) + fail-closed Word Track Changes write-back.
- **Start in 30 seconds on your tool:** zero setup files for single-paragraph edits; full four-pass review & cross-file sync for whole manuscripts.

Use with **Claude Code**, **Codex**, **Cursor**, **Antigravity**, **OpenCode**, **Hermes Agent**, **OpenClaw (Clawdbot)**, **Meta Muse / Muse Code**, **Factory Droid**, and other **Agent Skills** clients—or upload `SKILL.md` to **ChatGPT / Claude.ai** web chat. Available tools and script execution depend on the host.

[繁體中文](./README.zh-TW.md) | [简体中文](./README.zh-CN.md)

![Academic writing workflow: Ground, Develop, Draft, Review, and Revise, with evidence linked to the manuscript and a revision loop back to development and drafting.](./docs/images/workflow-cover.png)

*Cover illustration created with ChatGPT’s built-in image generation (raster PNG).*

## What you can do

One plugin provides two capabilities, with English, Traditional Chinese and Simplified Chinese entries:

- [academic-writing-skills](./skills/academic-writing-skills/SKILL.md): plan, draft, revise, and coordinate manuscript changes.
- [paper-review](./skills/paper-review/SKILL.md): assess the manuscript and report located findings; review-only by default.

| Capability | English | 繁體中文 | 简体中文 |
|---|---|---|---|
| Plan, draft and revise | [academic-writing-skills](./skills/academic-writing-skills/SKILL.md) | [academic-writing-skills-zh-tw](./skills/academic-writing-skills-zh-tw/SKILL.md) | [academic-writing-skills-zh-cn](./skills/academic-writing-skills-zh-cn/SKILL.md) |
| Review without editing by default | [paper-review](./skills/paper-review/SKILL.md) | [paper-review-zh-tw](./skills/paper-review-zh-tw/SKILL.md) | [paper-review-zh-cn](./skills/paper-review-zh-cn/SKILL.md) |

Choose one language entry per capability; do not load all three for the same task.
For manual installs, a review entry also needs the writing entry in the same language.
The Chinese entries translate the guidance, not the manuscript automatically.
Keep the author's requested output language, confirmed terminology and scope.
Executable helpers, schemas and English editing examples retain their original form.
English word-pattern audits remain English-language checks, not a Chinese grammar checker.

| Scope | Provide | Receive |
|---|---|---|
| One passage | Current text, relevant neighbors/sources and wording to preserve | A bounded proposal or edit, located checks and unresolved evidence needs |
| One section | Current purpose/outline, evidence and paragraph roles | A function plan, connected prose or a scoped review—not a whole-paper rewrite |
| Whole paper or revision package | Exact active manuscript and relevant companion files | Four-pass findings, affected cross-file checks and explicit unverified items |

### Coverage and guide selection

The writing skill selects the relevant guide from the request and manuscript;
you do not need to load every section or choose technical modules manually.

| Work | Relevant guidance |
|---|---|
| Framing, outline, Introduction and study context | [Lifecycle](./skills/academic-writing-skills/references/lifecycle-and-routing.md) and [Introduction/context](./skills/academic-writing-skills/references/introduction-and-study-context.md) |
| Methods, data and assumptions | [Methods and assumptions](./skills/academic-writing-skills/references/methods-and-assumptions.md) |
| Results, Discussion and Limitations | [Results](./skills/academic-writing-skills/references/results-and-explanation.md) and [Discussion/limitations](./skills/academic-writing-skills/references/discussion-and-limitations.md) |
| Conclusion and Abstract | [Study identity, synthesis and compression](./skills/academic-writing-skills/references/conclusion-and-abstract.md) |
| Figures, tables, SM and references | [Displays/SM](./skills/academic-writing-skills/references/figures-tables-and-supplements.md) and [prose/citations](./skills/academic-writing-skills/references/prose-and-citation-editing.md) |
| Reviewer response and revision alignment | [Response workflow](./skills/academic-writing-skills/references/reviewer-response-workflow.md) |

## From research architecture to submission

The workflow is **Frame & outline → Plan & write → Check & revise**. Develop the argument architecture from the paper's purpose and evidence, then check the actual prose—not only a plan or language scan. Distinguish the goal from the methods used to pursue it. Section reviews check the argument across paragraphs; comment-driven reviews distinguish a completed edit from an answered concern.

Full-paper review reads top-to-bottom in four passes: **argument and structure; evidence and scope; scholarly writing; delivery integrity**. Check alignment top-down, from questions to evidence, and bottom-up, from evidence to conclusions. Revisit affected sections when a material issue is found.

**One shared terminology record runs throughout.** For sustained work, reuse the paper's definitions, preferred terms, and allowed variants. Read confirmed entries before writing and record agreed updates. Proposed names remain separate until the author confirms them.

Checks scale to the task. A local grammar edit does not trigger every stage or require a new management file. Cross-file changes also reopen affected summaries, references, and supplements.

## Install and quick start

Try the **[3-minute interactive sandbox](./examples/quickstart/README.md)** first, or pick your AI tool below:

| AI Tool | Setup | Capabilities |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add WenyuChiou/ai-research-skills`<br>`claude plugin install academic-writing-skills@ai-research-skills --scope user`<br>*(Update: `claude plugin update academic-writing-skills@ai-research-skills`)* | Full skills + scripts + `.docx` Track Changes |
| **Antigravity / OpenClaw (Clawdbot) / Cursor / Muse Code** | Clone into `~/.agents/skills/academic-writing-skills`, then run:<br>`python scripts/install_flat_host_shims.py --dest ~/.agents/skills --include-locales`<br>*(OpenClaw also reads `~/.openclaw/skills/`)* | Full skills + scripts + `.docx` Track Changes |
| **Factory Droid / Codex / OpenCode / Hermes Agent** | Copy chosen `skills/<name>` folder(s) (with `references/`, `scripts/`, `assets/`) into `~/.factory/skills/` (or `.factory/skills/`), `.agents/skills/`, `.opencode/skills/`, or `~/.hermes/skills/` | Full skills + scripts (if host shell is enabled) |
| **ChatGPT / Claude.ai / Meta Muse App (No CLI)** | Upload or paste `skills/academic-writing-skills/SKILL.md` (or `-zh-tw` / `-zh-cn`) with your draft or reviewer comments | Rules & writing gates only (no local Python checks) |

- **One-command manuscript check (`.docx` / `.tex` / `.md`):**
  ```bash
  python skills/academic-writing-skills/scripts/manuscript_check.py my_paper.docx --stage draft
  ```

Four Chinese entries are included (`-zh-tw` / `-zh-cn`); check your installed plugin version after updating, since marketplace metadata, GitHub releases, and local caches update separately. Need house rules? Copy [examples/lab-overlay-template.md](./examples/lab-overlay-template.md).

## Try it

Attach the active text and sources. Add figures, tables, the supplement, review comments, or venue guidance only when relevant. Use the skill names in ordinary language.

### Frame a paper and build an outline

```text
Use the academic-writing-skills skill to frame this paper and build an extended outline.
Identify the gap, questions, evidence, and each paragraph's purpose.
Do not draft the manuscript yet.
```

### Plan and draft a section

```text
Use the academic-writing-skills skill to plan this section, then draft it paragraph by paragraph.
Before each paragraph, state its point, evidence, inference limits, and connection to adjacent text.
After writing, recheck meaning, terminology, and flow.
```

### Revise one paragraph

```text
Use the academic-writing-skills skill to revise only this paragraph.
Use the supplied Introduction/outline when needed to preserve the research goal,
comparisons and scope. Keep clear author wording and established technical terms.
Check the exact revision for meaning and flow; identify missing evidence.
```

### Review the whole paper

```text
Use the paper-review skill to review this manuscript and supplement in four passes:
argument and structure; evidence and scope; scholarly writing; delivery integrity.
Locate each finding and explain its evidence and consequence. Do not edit the files.
```

### Align a reviewer response

```text
Use the academic-writing-skills skill to align this response with the latest manuscript and supplement.
Preserve accurate author wording. Flag unmet promises and unverified cross-references.
Do not claim a change is complete unless the relevant files support it.
```

## Before and after

Below is a **synthetic cross-disciplinary example** (a watershed flood-adaptation survey evaluated with large language models for *Water Resources Research*).

### Paragraph revision example (bad AI draft vs. revised prose)

**Before — typical AI-generated draft (hype openers, unexplained jargon, and overclaiming):**

> In today's rapidly evolving landscape of climate resilience, large language models play a crucial role in delving into household flood-insurance decisions—not only uncovering complex mechanisms, but also unlocking transformative opportunities. Moreover, no prior hydrology study has ever examined zero-shot stochastic persona prompt-conditioning. Beyond traditional surveys, our synthetic agents achieved an RMSE of 0.04, which underscores the importance of AI; taken together, these findings prove that LLM respondents accurately replicate human adaptation behavior and can replace costly longitudinal field surveys.

**After — revised with `academic-writing-skills` + `paper-review` (domain voice, inline term onboarding, bounded claims):**

> While multi-wave household surveys track how flood-insurance adoption shifts after major storms, repeating large panels across rapidly changing basins remains expensive. Existing behavioral-hydrology agent-based models link survey regressions to aggregate adoption trajectories, yet they rely on fixed functional forms; an alternative uses zero-shot large language models (LLMs)—text models prompted with anonymized household profiles to output survey ratings without parameter retraining. Here we test whether two local LLMs prompted with prior-wave household context match both county trends and individual changes across two storm waves (*N* = 840). Under this history-augmented condition (which also lengthens the input prompt), Wave 2 group-mean error reached 0.04 on the 0–1 adoption scale, whereas individual change errors lagged a simple zero-change carry-forward baseline (assuming no change between waves), indicating that synthetic ratings cannot substitute for field probability surveys.

- **Key differences after using the skills:** (1) removes empty AI openings (*"In today's rapidly evolving..."*, em-dash hype, *"delving into"*, *"taken together"*); (2) pauses with a pre-draft blueprint first so *Water Resources Research* readers get plain-language explanations of `zero-shot` and `zero-change carry-forward baseline` at first use; (3) replaces unsupported *"no prior study"* novelty with regression-ABM precedent and keeps bundled prompt-length limits attached (`Under this history-augmented condition...`); and (4) separates county-mean trend agreement (`0.04`) from weak individual-change accuracy. See [the usage guide](./docs/USER_GUIDE.md#before-and-after-walkthrough) for the full pre-draft alignment table.

### Four representative figure and table improvements

| Before | After |
|---|---|
| **1. Multi-panel:** baked main title, in-figure Note, generic `Panel A`/`B`, inside legend & value clutter<br>![Multi-panel Before](./docs/images/examples/ex1_multipanel_before_en.png) | **1. Multi-panel `(a)` / `(b)` + group label:** Open L-axes, translucent CI bands, large typography, no baked title/Note, external legend<br>![Multi-panel After](./docs/images/examples/ex1_multipanel_after_en.png) |
| **2. Threshold bar:** colliding `0.08`/`0.10` ticks & floating text<br>![Threshold Before](./docs/images/examples/ex2_threshold_before_en.png) | **2. Threshold bar:** dedicated `0.08` cutoff tick & axis note<br>![Threshold After](./docs/images/examples/ex2_threshold_after_en.png) |
| **3. >10 tiered scenarios:** cramped 15-bar chart & `$-40K` typo<br>![Distribution Before](./docs/images/examples/ex3_distribution_before_en.png) | **3. >10 pre-grouped scenarios:** boxplot + jitter & `-$40K` (dot plot if ungrouped)<br>![Distribution After](./docs/images/examples/ex3_distribution_after_en.png) |
| **4. Data table:** full gridlines, `$-40K`, missing `N` & CI<br>![Table Before](./docs/images/examples/ex4_table_before_en.png) | **4. Table 1. (`booktabs`/APA):** grouped spanner header, bold best metric, `^a` key, concise metadata note<br>![Table After](./docs/images/examples/ex4_table_after_en.png) |

Supports **LaTeX** (`.tex` / `.bib`, `booktabs`, vector Type-42 `.pdf` figures), **Word** (`.docx` OOXML three-line tables & tracked changes), **Markdown**, quick `(a)`/`(b)` built-in Matplotlib styling, and routing of complex multi-domain plots, tables, and 4-step hybrid diagrams to [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer) (synthesizing ideas from [PaperDraw](https://github.com/xzx34/PaperDraw), [figures4papers](https://github.com/ChenLiu-1996/figures4papers), and [SciencePlots](https://github.com/garrettj403/SciencePlots)).

## FAQ

- **Will this lower Turnitin or AI-detector scores?** No—and we do not position it as an AI-bypass tool. It removes cliché AI phrasing (`in today's rapidly evolving`, `delve into`) and strengthens logic, citations, and numeric fidelity; however, smooth prose rewritten by an LLM can still score high on neural or web AI detectors.
- **Will it invent citations or overwrite my Word manuscript silently?** Never. Missing sources remain explicitly flagged as unverified, and the verified write-back tool (`scripts/apply_verified_pass.py`) requires a passing verification receipt (`PASS*`) plus matching SHA-256 hashes, writing `<stem>.revised.docx` with Word Track Changes by default.
- **Does it work for Chinese papers, non-IMRAD fields, or quick single-paragraph edits?** Yes. It includes `zh-TW` and `zh-CN` entries, CJK punctuation/readability diagnostics (`PROSE021`/`PROSE022`), 8 study-design adapters, and zero-config lightweight edits that touch only what you ask.

## Boundaries and further reading

Review modules adapt to the study, including equations, psychometrics/SEM, AI/LLM, water, and flood models. These skills support source verification and author judgment; they do not replace them. Missing results or sources remain unverified, not invented.

- [Full usage guide](./docs/USER_GUIDE.md): inputs, more prompts, review stages, and project records.
- [Display examples](./skills/academic-writing-skills/references/figures-tables-and-supplements.md): figures, captions, tables, and supplements.
- [Venue and citation guidance](./skills/academic-writing-skills/references/overlay-contract.md).
- [Release history](./CHANGELOG.md).

## License

[MIT](./LICENSE)
