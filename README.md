# Academic Writing Skills

[![plugin version](https://img.shields.io/badge/plugin-v2.7.0-blue.svg)](./CHANGELOG.md)
[![license](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

English | [繁體中文](./README.zh-TW.md) | [简体中文](./README.zh-CN.md) · Part of [ai-research-skills](https://github.com/WenyuChiou/ai-research-skills).

**Write tighter papers grounded in your actual evidence—without risking invented citations or overwritten `.docx` formatting.**

- **Evidence-locked by default:** separates confirmed results, cited mechanisms, and author-locked terms; never fabricates numbers or references.
- **Built for real submission workflows:** one-command `.docx` / `.tex` / `.md` manuscript doctor (`manuscript_check.py`) + bidirectional `.docx`/`.md` citation audit (`audit_citations.py`) + fail-closed Word Track Changes write-back.
- **Start in 30 seconds on your tool:** zero setup files for single-paragraph edits; full four-pass review & cross-file sync for whole manuscripts.

Works across **Claude Code**, **Codex**, **Cursor**, **Antigravity**, **OpenCode**, **Hermes Agent**, **OpenClaw**, **Meta Muse**, **Factory Droid**, and other **Agent Skills** clients (or upload `SKILL.md` to **ChatGPT / Claude.ai**; available tools depend on the host).

![Academic writing workflow: Ground, Develop, Draft, Review, and Revise, with evidence linked to the manuscript and a revision loop back to development and drafting.](./docs/images/workflow-cover.png)

## Before and after

Below is a **synthetic cross-disciplinary example** (a watershed flood-adaptation survey evaluated with large language models for *Water Resources Research*).

### Paragraph revision example (bad AI draft vs. revised prose)

**Before — typical AI-generated draft (hype openers, unexplained jargon, and overclaiming):**

> In today's rapidly evolving landscape of climate resilience, large language models play a crucial role in delving into household flood-insurance decisions—not only uncovering complex mechanisms, but also unlocking transformative opportunities. Moreover, no prior hydrology study has ever examined zero-shot stochastic persona prompt-conditioning. Beyond traditional surveys, our synthetic agents achieved an RMSE of 0.04, which underscores the importance of AI; taken together, these findings prove that LLM respondents accurately replicate human adaptation behavior and can replace costly longitudinal field surveys.

**After — revised with `academic-writing-skills` + `paper-review` (domain voice, inline term onboarding, bounded claims):**

> While multi-wave household surveys track how flood-insurance adoption shifts after major storms, repeating large panels across rapidly changing basins remains expensive. Existing behavioral-hydrology agent-based models link survey regressions to aggregate adoption trajectories, yet they rely on fixed functional forms; an alternative uses zero-shot large language models (LLMs)—text models prompted with anonymized household profiles to output survey ratings without parameter retraining. Here we test whether two local LLMs prompted with prior-wave household context match both county trends and individual changes across two storm waves (*N* = 840). Under this history-augmented condition (which also lengthens the input prompt), Wave 2 group-mean error reached 0.04 on the 0–1 adoption scale, whereas individual change errors lagged a simple zero-change carry-forward baseline (assuming no change between waves), indicating that synthetic ratings cannot substitute for field probability surveys.

- **Key differences after using the skills:** (1) removes empty AI openings (*"In today's rapidly evolving..."*, em-dash hype, *"delving into"*, *"taken together"*); (2) pauses with a pre-draft blueprint first so *Water Resources Research* readers get plain-language explanations of `zero-shot` and `zero-change carry-forward baseline` at first use; (3) replaces unsupported *"no prior study"* novelty with regression-ABM precedent and keeps bundled prompt-length limits attached (`Under this history-augmented condition...`); and (4) separates county-mean trend agreement (`0.04`) from weak individual-change accuracy. See [the usage guide](./docs/USER_GUIDE.md#before-and-after-walkthrough) for the full pre-draft alignment table.

### Six representative figure and table improvements

| Before | After |
|---|---|
| **1. Multi-panel:** baked main title, in-figure Note, generic `Panel A`/`B`, inside legend & value clutter<br>![Multi-panel Before](./docs/images/examples/ex1_multipanel_before_en.png) | **1. Multi-panel `(a)` / `(b)` + group label:** Open L-axes, translucent CI bands, large typography, no baked title/Note, external legend<br>![Multi-panel After](./docs/images/examples/ex1_multipanel_after_en.png) |
| **2. Threshold bar:** colliding `0.08`/`0.10` ticks & floating text<br>![Threshold Before](./docs/images/examples/ex2_threshold_before_en.png) | **2. Threshold bar:** dedicated `0.08` cutoff tick & axis note<br>![Threshold After](./docs/images/examples/ex2_threshold_after_en.png) |
| **3. >10 tiered scenarios:** cramped 15-bar chart & `$-40K` typo<br>![Distribution Before](./docs/images/examples/ex3_distribution_before_en.png) | **3. >10 pre-grouped scenarios:** every scenario shown with its tier median & `-$40K`<br>![Distribution After](./docs/images/examples/ex3_distribution_after_en.png) |
| **4. Data table:** full gridlines, `$-40K`, missing `N` & CI<br>![Table Before](./docs/images/examples/ex4_table_before_en.png) | **4. Table 1. (`booktabs`/APA):** grouped spanner header, bold best metric, `^a` key, concise metadata note<br>![Table After](./docs/images/examples/ex4_table_after_en.png) |
| **5. Method diagram:** every component at once, small bold gray text, crossing arrows<br>![Diagram Before](./docs/images/examples/ex5_diagram_before_en.png) | **5. Method diagram:** key steps only, previous above ours, only the new step filled<br>![Diagram After](./docs/images/examples/ex5_diagram_after_en.png) |
| **6. Printed size:** 10-inch canvas shrunk into one column<br>![Printed size Before](./docs/images/examples/ex6_printsize_before_en.png) | **6. Printed size:** drawn at column width, text matches the caption<br>![Printed size After](./docs/images/examples/ex6_printsize_after_en.png) |

**Make your own from a template:** copy `general.json`, `cs.json`, or `water.json` from [figure_specs](./skills/academic-writing-skills/assets/figure_specs/), replace the labels and data (the example numbers are invented), and run:

```bash
python skills/academic-writing-skills/assets/figure_kit.py my_figures.json --out figures
```

Supports **LaTeX** (`.tex` / `.bib`, `booktabs`, vector Type-42 `.pdf` figures), **Word** (`.docx` OOXML three-line tables & tracked changes), **Markdown**, quick `(a)`/`(b)` built-in Matplotlib styling, and routing of complex multi-domain plots, tables, and 4-step hybrid diagrams to [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer) (synthesizing ideas from [PaperDraw](https://github.com/xzx34/PaperDraw), [figures4papers](https://github.com/ChenLiu-1996/figures4papers), and [SciencePlots](https://github.com/garrettj403/SciencePlots)).

## What you can do

One plugin provides two capabilities across three language entries (the writing skill selects the right section guides automatically):

| Capability | English | 繁體中文 | 简体中文 |
|---|---|---|---|
| Plan, draft and revise | [academic-writing-skills](./skills/academic-writing-skills/SKILL.md) | [academic-writing-skills-zh-tw](./skills/academic-writing-skills-zh-tw/SKILL.md) | [academic-writing-skills-zh-cn](./skills/academic-writing-skills-zh-cn/SKILL.md) |
| Review without editing by default | [paper-review](./skills/paper-review/SKILL.md) | [paper-review-zh-tw](./skills/paper-review-zh-tw/SKILL.md) | [paper-review-zh-cn](./skills/paper-review-zh-cn/SKILL.md) |

- **Frame & outline → Plan & write → Check & revise:** develop the argument architecture from questions and evidence before checking prose. Section reviews verify connected reasoning across paragraphs, while whole-paper reviews read top-to-bottom in four passes (`argument and structure; evidence and scope; scholarly writing; delivery integrity`), checking alignment top-down and bottom-up.
- **Outline first, then one paragraph at a time:** agree on one line per paragraph, choose each paragraph's order, and write. Findings run purpose → how to read the figure (first time only) → main finding → numbers → meaning → the question answered.
- **Consistent across many edits:** when you polish one section, rename a method, or replace a number, the reply lists what still needs to change elsewhere and carries it into your next request.
- **Scaled to your request:** A local grammar edit does not trigger every stage or create extra tracking files, whereas cross-file revisions synchronize captions, references, supplements, and reviewer responses.
- **One shared terminology record:** reuses confirmed definitions and preferred terms throughout. Proposed names remain separate until the author confirms them. *(Pick one language entry per task—see the [Full usage guide](./docs/USER_GUIDE.md) for section modules and install pairing.)*

## Install and quick start

Try the **[3-minute interactive sandbox](./examples/quickstart/README.md)** first, or pick your AI tool below:

| AI Tool | Setup | Capabilities |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add WenyuChiou/ai-research-skills`<br>`claude plugin install academic-writing-skills@ai-research-skills --scope user`<br>*(Update: `claude plugin update academic-writing-skills@ai-research-skills`)* | Full skills + scripts + `.docx` Track Changes |
| **Antigravity / OpenClaw (Clawdbot) / Cursor / Meta Muse Code** | Clone into `~/.agents/skills/academic-writing-skills`, then run:<br>`python scripts/install_flat_host_shims.py --dest ~/.agents/skills --include-locales`<br>*(OpenClaw also reads `~/.openclaw/skills/`)* | Full skills + scripts + `.docx` Track Changes |
| **Factory Droid / Codex / OpenCode / Hermes Agent** | Copy chosen `skills/<name>` folder(s) (with `references/`, `scripts/`, `assets/`) into `~/.factory/skills/` (or `.factory/skills/`), `.agents/skills/`, `.opencode/skills/`, or `~/.hermes/skills/` | Full skills + scripts (if host shell is enabled) |
| **ChatGPT / Claude.ai / Meta Muse App (No CLI)** | Upload or paste `skills/academic-writing-skills/SKILL.md` (or `-zh-tw` / `-zh-cn`) with your draft or reviewer comments | Rules & writing gates only (no local Python checks) |

*The commands below use paths inside a clone of this repository. With a plugin install, ask instead: "run the manuscript check on my_paper.docx".*

- **One-command manuscript check (`.docx` / `.tex` / `.md`):**
  ```bash
  python skills/academic-writing-skills/scripts/manuscript_check.py my_paper.docx --stage draft
  ```
- **List the sentences to reread after an edit, or print the paper's skeleton:**
  ```bash
  python skills/academic-writing-skills/scripts/audit_revision_coherence.py compare before.docx after.docx
  python skills/academic-writing-skills/scripts/audit_revision_coherence.py outline my_paper.docx
  ```

Four Chinese entries are included (`-zh-tw` / `-zh-cn`); need house rules? Copy [examples/lab-overlay-template.md](./examples/lab-overlay-template.md).

## Try it

Attach the active text and sources; use the skill names in ordinary language.

### Frame a paper and build an outline

```text
Use the academic-writing-skills skill to frame this paper and build an extended outline.
Identify the gap, questions, evidence, and each paragraph's purpose.
Do not draft the manuscript yet.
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

<details>
<summary>More prompts: section drafting & reviewer response alignment</summary>

### Plan and draft a section

```text
Use the academic-writing-skills skill to plan this section, then draft it paragraph by paragraph.
Before each paragraph, state its point, evidence, inference limits, and connection to adjacent text.
After writing, recheck meaning, terminology, and flow.
```

### Align a reviewer response

```text
Use the academic-writing-skills skill to align this response with the latest manuscript and supplement.
Preserve accurate author wording. Flag unmet promises and unverified cross-references.
Do not claim a change is complete unless the relevant files support it.
```

</details>

## FAQ

- **Will this lower Turnitin or AI-detector scores?** No—and we do not position it as an AI-bypass tool. It removes cliché AI phrasing (`in today's rapidly evolving`, `delve into`) and strengthens logic, citations, and numeric fidelity; however, smooth prose rewritten by an LLM can still score high on neural or web AI detectors.
- **Will it invent citations or overwrite my Word manuscript silently?** Never. Missing sources remain explicitly flagged as unverified, and the verified write-back tool (`scripts/apply_verified_pass.py`) requires a passing verification receipt (`PASS*`) plus matching SHA-256 hashes, writing `<stem>.revised.docx` with Word Track Changes by default.
- **Does it work for Chinese papers, non-IMRAD fields, or quick single-paragraph edits?** Yes. It includes `zh-TW` and `zh-CN` entries, CJK punctuation/readability diagnostics (`PROSE021`/`PROSE022`), 8 study-design adapters, and zero-config lightweight edits that touch only what you ask.

## Boundaries and further reading

Review modules adapt to the study, including equations, psychometrics/SEM, AI/LLM, water, and flood models. These skills support source verification and author judgment; they do not replace them.

- [Full usage guide](./docs/USER_GUIDE.md): inputs, prompt headers, review stages, and module guidance.
- [Display examples](./skills/academic-writing-skills/references/figures-tables-and-supplements.md): figures, captions, tables, and supplements.
- [Venue and citation guidance](./skills/academic-writing-skills/references/overlay-contract.md).
- [Release history](./CHANGELOG.md).

## License

[MIT](./LICENSE)
