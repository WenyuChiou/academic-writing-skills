English | [繁體中文](./PAPER_REVIEW.zh-TW.md) | [简体中文](./PAPER_REVIEW.zh-CN.md) · Part of [Academic Writing Skills](../README.md)

[![plugin version](https://img.shields.io/badge/plugin-v2.6.1-blue.svg)](../CHANGELOG.md) [![license](https://img.shields.io/badge/license-MIT-green.svg)](../LICENSE)

![Paper Review workflow: inspect framing, evidence, figures, and delivery integrity without modifying your manuscript.](./images/workflow-cover.png)

# Paper Review

**Find the problems before you submit. Your files stay unchanged by default.**

<img src="./images/chips/chip-paper-review.svg" alt="Paper Review" height="28"> <img src="./images/chips/chip-claude-code.svg" alt="Claude Code" height="28"> <img src="./images/chips/chip-codex.svg" alt="Codex" height="28"> <img src="./images/chips/chip-cursor.svg" alt="Cursor" height="28"> <img src="./images/chips/chip-antigravity.svg" alt="Antigravity" height="28">

**Clear division of labor:** **Academic Writing Skills** drafts and revises prose. **Paper Review** finds validity, scope, evidence, figure, and delivery issues without editing your manuscript.

## What you get (10-second first screen)

- **Verdict:** one plain sentence on whether the draft is ready and the main bottleneck.
- **Must Fix:** every blocking issue with location, concrete problem, and smallest fix — no tag soup.
- **Your Call:** questions or trade-offs only you can decide.
- **Expand on demand:** minor suggestions, section notes, and checklist records collapse inside `<details>` in Markdown files (or stay off-screen in chat until you ask).

## Copy-paste prompt

Attach your manuscript (and supplement, if available), then run:

```text
Use the paper-review skill to review this manuscript and supplement in four passes:
argument and structure; evidence and scope; scholarly writing; delivery integrity.
Locate each finding and explain its evidence and consequence. Do not edit the files.
```

## Install

`paper-review` ships inside [Academic Writing Skills](../README.md#install-and-quick-start) (`en`, `zh-tw`, `zh-cn` entries included). For no-CLI apps (ChatGPT, Claude.ai, Meta Muse App), upload both `skills/paper-review/SKILL.md` and `skills/academic-writing-skills/SKILL.md` (base integrity rules); manual folder installs should also copy both same-language folders. To edit the draft after review, switch to [Academic Writing Skills](../README.md).
