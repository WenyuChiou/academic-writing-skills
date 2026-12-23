<div align="center">

![Paper Review workflow: inspect framing, evidence, figures, and delivery integrity without modifying your manuscript.](./images/workflow-cover.png)

**English** | [繁體中文](./PAPER_REVIEW.zh-TW.md) | [简体中文](./PAPER_REVIEW.zh-CN.md) · Part of [Academic Writing Skills](../README.md)

</div>

# Paper Review

**Find the problems before you submit. Your files stay unchanged by default.**

<sub>**Coding & CLI agents**</sub><br>
<img src="./images/chips/chip-claude-code.svg" alt="Claude Code" height="28"> <img src="./images/chips/chip-codex.svg" alt="Codex" height="28"> <img src="./images/chips/chip-antigravity.svg" alt="Antigravity" height="28"> <img src="./images/chips/chip-cursor.svg" alt="Cursor" height="28"> <img src="./images/chips/chip-openclaw.svg" alt="OpenClaw" height="28">

<sub>**Personal agents**</sub><br>
<img src="./images/chips/chip-claude-duet.svg" alt="Claude Duet" height="28"> <img src="./images/chips/chip-muse.svg" alt="Meta Muse" height="28"> <img src="./images/chips/chip-grok-bot.svg" alt="Grok Bot" height="28"> <img src="./images/chips/chip-dots.svg" alt="dots" height="28">

<sub>**Chat & web apps**</sub><br>
<img src="./images/chips/chip-claude.svg" alt="Claude" height="28"> <img src="./images/chips/chip-chatgpt.svg" alt="ChatGPT" height="28"> <img src="./images/chips/chip-gemini.svg" alt="Gemini" height="28">

<img src="./images/chips/chip-paper-review.svg" alt="Paper Review" height="28"> **Clear division of labor:** **Academic Writing Skills** drafts and revises prose. **Paper Review** finds validity, scope, evidence, figure, and delivery issues without editing your manuscript.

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
