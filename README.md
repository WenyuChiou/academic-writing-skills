<div align="center">

English | [繁體中文](./README.zh-TW.md) | [简体中文](./README.zh-CN.md) · Part of [ai-research-skills](https://github.com/WenyuChiou/ai-research-skills)

[![plugin version](https://img.shields.io/badge/plugin-v2.7.3-blue.svg)](./CHANGELOG.md) [![license](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

![Academic writing workflow: Ground, Develop, Draft, Review, and Revise, with evidence linked to the manuscript and a revision loop back to development and drafting.](./docs/images/workflow-cover.png)

</div>

# Academic Writing Skills

**Turn drafts into clear papers backed by your evidence—without overwriting your `.docx` formatting.**

- **Evidence-locked:** separates confirmed results, cited mechanisms, and author-locked terms; flags missing sources and numbers for you to fill in.
- **Submission-ready checks:** one-command `.docx` / `.tex` / `.md` check (`manuscript_check.py`), bidirectional citation audit (`audit_citations.py`), and fail-closed Word Track Changes write-back.
- **Fast at any scale:** zero config for single-paragraph edits; four-pass review and cross-file sync for whole manuscripts.

**Coding & CLI agents**

<img src="./docs/images/chips/chip-claude-code.svg" alt="Claude Code" height="28"> <img src="./docs/images/chips/chip-codex.svg" alt="Codex" height="28"> <img src="./docs/images/chips/chip-gemini.svg" alt="Gemini" height="28"> <img src="./docs/images/chips/chip-antigravity.svg" alt="Antigravity" height="28"> <img src="./docs/images/chips/chip-cursor.svg" alt="Cursor" height="28"> <img src="./docs/images/chips/chip-openclaw.svg" alt="OpenClaw" height="28">

<sub>Also compatible with **OpenCode**, **Hermes Agent**, **Factory Droid**, and other **Agent Skills** clients.</sub>

**Personal agents**

<img src="./docs/images/chips/chip-claude-duet.svg" alt="Claude Duet" height="28"> <img src="./docs/images/chips/chip-muse.svg" alt="Meta Muse" height="28"> <img src="./docs/images/chips/chip-grok-bot.svg" alt="Grok Bot" height="28"> <img src="./docs/images/chips/chip-dots.svg" alt="dots" height="28">

**Chat & web apps**

<img src="./docs/images/chips/chip-claude.svg" alt="Claude" height="28"> <img src="./docs/images/chips/chip-chatgpt.svg" alt="ChatGPT" height="28"> <img src="./docs/images/chips/chip-gemini.svg" alt="Gemini" height="28">

## Before and after

<sub>Synthetic watershed flood-adaptation example (*Water Resources Research*). Full blueprint in [the usage guide](./docs/USER_GUIDE.md#before-and-after-walkthrough).</sub>

**Before — typical AI-generated draft (hype openers, unexplained jargon, overclaiming):**

> In today's rapidly evolving landscape of climate resilience, large language models play a crucial role in delving into household flood-insurance decisions—not only uncovering complex mechanisms, but also unlocking transformative opportunities. Moreover, no prior hydrology study has ever examined zero-shot stochastic persona prompt-conditioning. Beyond traditional surveys, our synthetic agents achieved an RMSE of 0.04, which underscores the importance of AI; taken together, these findings prove that LLM respondents accurately replicate human adaptation behavior and can replace costly longitudinal field surveys.

**After — revised with `academic-writing-skills` (domain voice, inline definitions, bounded claims):**

> While multi-wave household surveys track how flood-insurance adoption shifts after major storms, repeating large panels across rapidly changing basins remains expensive. Existing behavioral-hydrology agent-based models link survey regressions to aggregate adoption trajectories, yet they rely on fixed functional forms; an alternative uses zero-shot large language models (LLMs)—text models prompted with anonymized household profiles to output survey ratings without parameter retraining. Here we test whether two local LLMs prompted with prior-wave household context match both county trends and individual changes across two storm waves (*N* = 840). Under this history-augmented condition (which also lengthens the input prompt), Wave 2 group-mean error reached 0.04 on the 0–1 adoption scale, whereas individual change errors lagged a simple zero-change carry-forward baseline (assuming no change between waves), indicating that synthetic ratings cannot substitute for field probability surveys.

| Before | After |
|---|---|
| **1. Multi-panel:** baked main title, in-figure Note, `Panel A`/`B`, inside legend & value clutter<br>![Multi-panel Before](./docs/images/examples/ex1_multipanel_before_en.png) | **1. Multi-panel `(a)` / `(b)` + group label:** open L-axes, CI bands, large type, external legend<br>![Multi-panel After](./docs/images/examples/ex1_multipanel_after_en.png) |

<details>
<summary>More figure and table examples (5)</summary>

| Before | After |
|---|---|
| **2. Threshold bar:** colliding `0.08`/`0.10` ticks & floating text<br>![Threshold Before](./docs/images/examples/ex2_threshold_before_en.png) | **2. Threshold bar:** dedicated `0.08` cutoff tick & axis note<br>![Threshold After](./docs/images/examples/ex2_threshold_after_en.png) |
| **3. >10 tiered scenarios:** cramped 15-bar chart & `$-40K` typo<br>![Distribution Before](./docs/images/examples/ex3_distribution_before_en.png) | **3. >10 pre-grouped scenarios:** every scenario shown with its tier median & `-$40K`<br>![Distribution After](./docs/images/examples/ex3_distribution_after_en.png) |
| **4. Data table:** full gridlines, `$-40K`, missing `N` & CI<br>![Table Before](./docs/images/examples/ex4_table_before_en.png) | **4. Table 1. (`booktabs`/APA):** grouped spanner header, bold best metric, `^a` key<br>![Table After](./docs/images/examples/ex4_table_after_en.png) |
| **5. Method diagram:** every component at once, small bold gray text, crossing arrows<br>![Diagram Before](./docs/images/examples/ex5_diagram_before_en.png) | **5. Method diagram:** key steps only, previous above ours, only the new step filled<br>![Diagram After](./docs/images/examples/ex5_diagram_after_en.png) |
| **6. Printed size:** 10-inch canvas shrunk into one column<br>![Printed size Before](./docs/images/examples/ex6_printsize_before_en.png) | **6. Printed size:** drawn at column width, text matches the caption<br>![Printed size After](./docs/images/examples/ex6_printsize_after_en.png) |

</details>

**Make your own from a template:** copy `general.json`, `cs.json`, or `water.json` from [figure_specs](./skills/academic-writing-skills/assets/figure_specs/), replace the labels and data (the example numbers are invented), and run:

```bash
python skills/academic-writing-skills/assets/figure_kit.py my_figures.json --out figures
```

Supports **LaTeX**, **Word** (`.docx` three-line tables & tracked changes), **Markdown**, built-in `(a)`/`(b)` Matplotlib styling, and complex diagram routing to [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer).

## What you can do

<img src="./docs/images/chips/chip-academic-writing.svg" alt="Academic Writing" height="28"> **drafts and revises.** &nbsp; <img src="./docs/images/chips/chip-paper-review.svg" alt="Paper Review" height="28"> **finds problems without editing your files** ([Paper Review guide](./docs/PAPER_REVIEW.md)).

| Capability | English | 繁體中文 | 简体中文 |
|---|---|---|---|
| Plan, draft and revise | [academic-writing-skills](./skills/academic-writing-skills/SKILL.md) | [academic-writing-skills-zh-tw](./skills/academic-writing-skills-zh-tw/SKILL.md) | [academic-writing-skills-zh-cn](./skills/academic-writing-skills-zh-cn/SKILL.md) |
| Review without editing by default | [paper-review](./skills/paper-review/SKILL.md) | [paper-review-zh-tw](./skills/paper-review-zh-tw/SKILL.md) | [paper-review-zh-cn](./skills/paper-review-zh-cn/SKILL.md) |

- **Frame & outline → Plan & write → Check & revise:** develop the argument architecture before checking prose. Section reviews verify connected reasoning; whole-paper reviews read top-to-bottom in four passes, checking alignment top-down and bottom-up.
- **Outline first, then one paragraph at a time:** agree on one line per paragraph, choose each paragraph's order, and write. Findings run purpose → how to read the figure (first time only) → main finding → numbers → meaning → the question answered.
- **Consistent across many edits:** when you polish one section, rename a method, or replace a number, the reply lists what still needs to change elsewhere and carries it into your next request.
- **Scaled to your request:** A local grammar edit does not trigger every stage or create tracking files; cross-file revisions synchronize captions, references, supplements, and reviewer responses.
- **One shared terminology record:** reuses confirmed definitions throughout. Proposed names remain separate until the author confirms them.

## Install and quick start

Try the **[3-minute interactive sandbox](./examples/quickstart/README.md)**, or pick your tool:

| AI Tool | Setup | Capabilities |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add WenyuChiou/ai-research-skills`<br>`claude plugin install academic-writing-skills@ai-research-skills --scope user` | Full skills + scripts + `.docx` Track Changes |
| **Antigravity / OpenClaw / Cursor / Meta Muse Code** | Clone into `~/.agents/skills/academic-writing-skills`, then run:<br>`python scripts/install_flat_host_shims.py --dest ~/.agents/skills --include-locales` | Full skills + scripts + `.docx` Track Changes |
| **Factory Droid / Codex / OpenCode / Hermes Agent** | Copy `skills/academic-writing-skills/` (and `skills/paper-review/` for review) into `.factory/skills/`, `.agents/skills/`, `.opencode/skills/`, or `~/.hermes/skills/` | Full skills + scripts (with host shell) |
| **ChatGPT / Claude.ai / Meta Muse App** | Upload `skills/academic-writing-skills/SKILL.md` or `skills/paper-review/SKILL.md` (or `-zh-tw` / `-zh-cn`) with your draft | Writing & review rules only |

*The commands below use paths inside a clone of this repository. With a plugin install, ask instead: "run the manuscript check on my_paper.docx".*

```bash
python skills/academic-writing-skills/scripts/manuscript_check.py my_paper.docx --stage draft
python skills/academic-writing-skills/scripts/audit_revision_coherence.py compare before.docx after.docx
```

## Try it

Attach the active text and sources; name the skill in ordinary language.

### Frame a paper and build an outline

```text
Use the academic-writing-skills skill to frame this paper and build an extended outline.
Identify the gap, questions, evidence, and each paragraph's purpose.
Do not draft the manuscript yet.
```

### Revise one paragraph

```text
Use the academic-writing-skills skill to revise only this paragraph.
Preserve the research goal, comparisons, scope, and established technical terms.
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

- **Will this lower Turnitin or AI-detector scores?** No guarantees on detector scores. It improves wording, logic, and citations rather than trying to bypass Turnitin or AI detectors.
- **Will it overwrite my Word file silently?** No. `scripts/apply_verified_pass.py` verifies `PASS*` receipts and SHA-256 hashes first, writing `<stem>.revised.docx` with Word Track Changes by default.
- **Does it support Chinese papers and non-IMRAD fields?** Yes — `zh-TW` and `zh-CN` entries, CJK prose checks (`PROSE021`/`PROSE022`), and 8 study-design adapters.

## Boundaries and further reading

Review modules load progressively for equations, psychometrics/SEM, AI/LLM, water, and flood studies.

- [Paper Review guide](./docs/PAPER_REVIEW.md) · [Full usage guide](./docs/USER_GUIDE.md) · [Lab overlay template](./examples/lab-overlay-template.md)
- [Display examples](./skills/academic-writing-skills/references/figures-tables-and-supplements.md) · [Overlay rules](./skills/academic-writing-skills/references/overlay-contract.md) · [Changelog](./CHANGELOG.md) · [MIT License](./LICENSE)
