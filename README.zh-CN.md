<div align="center">

[English](./README.md) | [繁體中文](./README.zh-TW.md) | 简体中文 · 本项目是 [ai-research-skills](https://github.com/WenyuChiou/ai-research-skills) 的一部分。

[![plugin version](https://img.shields.io/badge/plugin-v2.7.2-blue.svg)](./CHANGELOG.md) [![license](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

![学术写作流程：以证据为基础（Ground）、发展论证（Develop）、撰稿（Draft）、审阅（Review）、修订（Revise），将证据连结至手稿，并回到论证与撰稿阶段反复修订。](./docs/images/workflow-cover.png)

</div>

# Academic Writing Skills

**把草稿改成论点清楚、证据对得上的论文——同时保护你原本的 Word 排版不被误改。**

- **证据锁定：** 严格区分实证结果、文献推论与作者锁定术语；缺少来源或数值时标出交由你补齐。
- **为真实投稿流程打造：** 单一命令跑完整 `.docx`／`.tex`／`.md` 体检（`manuscript_check.py`）、双向文献对账（`audit_citations.py`）与失败即挡下的 Word 修订追踪回写。
- **30 秒立即上手：** 单段修改零配置文件即可开始；全篇或修回阶段启用四轮审稿与跨档同步。

**编程与命令行助手**

<img src="./docs/images/chips/chip-claude-code.svg" alt="Claude Code" height="28"> <img src="./docs/images/chips/chip-codex.svg" alt="Codex" height="28"> <img src="./docs/images/chips/chip-gemini.svg" alt="Gemini" height="28"> <img src="./docs/images/chips/chip-antigravity.svg" alt="Antigravity" height="28"> <img src="./docs/images/chips/chip-cursor.svg" alt="Cursor" height="28"> <img src="./docs/images/chips/chip-openclaw.svg" alt="OpenClaw" height="28">

<sub>同时兼容 **OpenCode**、**Hermes Agent**、**Factory Droid** 与其他 **Agent Skills** 客户端。</sub>

**个人助手**

<img src="./docs/images/chips/chip-claude-duet.svg" alt="Claude Duet" height="28"> <img src="./docs/images/chips/chip-muse.svg" alt="Meta Muse" height="28"> <img src="./docs/images/chips/chip-grok-bot.svg" alt="Grok Bot" height="28"> <img src="./docs/images/chips/chip-dots.svg" alt="dots" height="28">

**网页对话助手**

<img src="./docs/images/chips/chip-claude.svg" alt="Claude" height="28"> <img src="./docs/images/chips/chip-chatgpt.svg" alt="ChatGPT" height="28"> <img src="./docs/images/chips/chip-gemini.svg" alt="Gemini" height="28">

## 修改前与修改后对照

<sub>合成防洪适应问卷教学示例（*Water Resources Research*）。完整蓝图见[使用指南](./docs/USER_GUIDE.zh-CN.md#before-and-after-walkthrough)。</sub>

**修改前（常见 AI 八股腔、未解术语与过度推论）：**

> 在当今快速发展的气候韧性与智慧水利时代背景下，大语言模型正发挥着至关重要的核心作用——不仅深入挖掘了家庭投保决策的内在机理，更为流域治理赋能了全新的研究范式。此外，目前尚无任何水文学研究探索过零样本随机角色提示词条件化。超越传统问卷调查的局限，本研究合成智能体取得了 0.04 的优异误差表现，这进一步凸显了人工智能的巨大潜力；总而言之，合成受访者已精准复现人类真实适应行为，完全可以替代高成本的长期实地追踪调查。

**修改后（经 `academic-writing-skills-zh-cn` 修订后）：**

> 尽管多波次家庭问卷能够追踪强降雨事件后的防洪投保变化，但在快速演变的洪泛社区反复开展抽样调查仍面临较高成本。既有的行为水文智能体模型依托问卷回归将家庭特征与群体投保趋势相联系，但受限于预设方程形式；另一种探索路径则是引入零样本大语言模型（LLM——无需重训模型参数、仅依据去标识化家庭档案生成问卷评分的通用文本模型）。本研究基于两波暴雨调查样本（*N* = 840），检验本地部署模型在“增补前期经历提示条件”下的模拟表现（该条件亦同步增加了输入提示词长度）。在该提示条件下，第 2 波群体均值误差达到 0.04（0–1 比例尺度），但家庭个体跨波变化的平均绝对误差仍高于假设相邻波次保持不变的“零变化基线规则”，表明现阶段其仅可作为辅助探索工具，尚不能替代概率抽样实地调查。

| 修改前（Before） | 修改后（After） |
|---|---|
| **1. 多子图：** 图内主标题与 Note、泛用 `Panel A`/`B`、内置图例与数值杂讯<br>![多子图修改前](./docs/images/examples/ex1_multipanel_before_zh-CN.png) | **1. 多子图 `(a)` / `(b)`＋组别标签：** 开放式 L 型轴、误差带、大字号、图外图例<br>![多子图修改后](./docs/images/examples/ex1_multipanel_after_zh-CN.png) |

<details>
<summary>展开更多图表修改前后示例（5 组）</summary>

| 修改前（Before） | 修改后（After） |
|---|---|
| **2. 误差阈值图：** 柱顶撞误差线与 `0.08`/`0.10` 刻度重叠<br>![误差阈值图修改前](./docs/images/examples/ex2_threshold_before_zh-CN.png) | **2. 误差阈值图：** `0.08` 专属阈值刻度与坐标轴注释<br>![误差阈值图修改后](./docs/images/examples/ex2_threshold_after_zh-CN.png) |
| **3. >10 个分组情景：** 拥挤 15 条柱状图与 `$-40K` 笔误<br>![分布汇总修改前](./docs/images/examples/ex3_distribution_before_zh-CN.png) | **3. >10 个已分组情景：** 逐一画出每个情景并标示中位数，采用 `-$40K`<br>![分布汇总修改后](./docs/images/examples/ex3_distribution_after_zh-CN.png) |
| **4. 数据表：** 全框竖线、`$-40K`、缺 `N` 与区间范围<br>![三线表修改前](./docs/images/examples/ex4_table_before_zh-CN.png) | **4. 表 1.（三线表／APA）：** 跨栏表头、最佳指标加粗、`^a` 脚注<br>![三线表修改后](./docs/images/examples/ex4_table_after_zh-CN.png) |
| **5. 方法流程图：** 塞进所有组件、灰色粗体小字、箭头交错<br>![流程图修改前](./docs/images/examples/ex5_diagram_before_zh-CN.png) | **5. 方法流程图：** 只留关键步骤、上下对照原方法与本研究、只给新的一步填色<br>![流程图修改后](./docs/images/examples/ex5_diagram_after_zh-CN.png) |
| **6. 印出大小：** 10 英寸画布缩进单栏，字小到难读<br>![印出大小修改前](./docs/images/examples/ex6_printsize_before_zh-CN.png) | **6. 印出大小：** 直接以栏宽绘图，字号与图注相当<br>![印出大小修改后](./docs/images/examples/ex6_printsize_after_zh-CN.png) |

</details>

**用模板做自己的图：** 从 [figure_specs](./skills/academic-writing-skills/assets/figure_specs/) 复制 `general.json`（通用）、`cs.json`（计算机科学）或 `water.json`（水资源），换掉标签与数据（范例数字是虚构的），再运行：

```bash
python skills/academic-writing-skills/assets/figure_kit.py my_figures.json --out figures
```

同步支持 **LaTeX**、**Word**（`.docx` 三线表与修订追踪）、**Markdown**、内置 `(a)`/`(b)` 绘图模板与 [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer) 复杂图表路由。

## 可以协助什么

<img src="./docs/images/chips/chip-academic-writing.svg" alt="Academic Writing" height="28"> **负责动笔改稿；** &nbsp; <img src="./docs/images/chips/chip-paper-review.svg" alt="Paper Review" height="28"> **专注挑问题，默认不改文件**（[Paper Review 指南](./docs/PAPER_REVIEW.zh-CN.md)）。

| 功能 | English | 繁体中文 | 简体中文 |
|---|---|---|---|
| 规划、撰写与修改 | [academic-writing-skills](./skills/academic-writing-skills/SKILL.md) | [academic-writing-skills-zh-tw](./skills/academic-writing-skills-zh-tw/SKILL.md) | [academic-writing-skills-zh-cn](./skills/academic-writing-skills-zh-cn/SKILL.md) |
| 审查，默认不修改文件 | [paper-review](./skills/paper-review/SKILL.md) | [paper-review-zh-tw](./skills/paper-review-zh-tw/SKILL.md) | [paper-review-zh-cn](./skills/paper-review-zh-cn/SKILL.md) |

- **研究定位与大纲 → 规划与撰写 → 检查与修改：** 先从架构发想厘清论证与证据再检查文字；章节审查确认各段推理连贯，整篇审查则从头到尾进行四轮，同时由上而下与由下而上核对问题与结论。
- **先定大纲，再逐段展开：** 先同意每段一行的重点，选定段内顺序，再动笔。结果依序写：目的 → 图怎么看（只在第一次）→ 主要发现 → 数字 → 意义 → 回答了哪个问题。
- **多次修改仍保持一致：** 润饰某一章、更改名称或更换数字后，会列出其他地方还要改什么，并带到下一次要求。
- **依任务范围弹性缩放：** 单句语法修改不会启动所有阶段或新增管理文件；跨文件修订则自动回查摘要、图注、文献与补充材料。
- **共用词汇纪录贯穿全程：** 持续沿用已确认定义，新提议的名称须与作者已确认的选择分开。

## 安装与快速上手

先跑 **[3 分钟体验示例](./examples/quickstart/README.md)**，或按您的 AI 工具选择安装方式：

| AI 工具 | 安装方式 | 支持能力 |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add WenyuChiou/ai-research-skills`<br>`claude plugin install academic-writing-skills@ai-research-skills --scope user` | 完整技能＋脚本＋`.docx` 修订追踪 |
| **Antigravity / OpenClaw / Cursor / Meta Muse Code** | clone 到 `~/.agents/skills/academic-writing-skills`，运行：<br>`python scripts/install_flat_host_shims.py --dest ~/.agents/skills --include-locales` | 完整技能＋脚本＋`.docx` 修订追踪 |
| **Factory Droid / Codex / OpenCode / Hermes Agent** | 将 `skills/academic-writing-skills-zh-cn/`（审查加复制 `skills/paper-review-zh-cn/`）复制至 `.factory/skills/`、`.agents/skills/`、`.opencode/skills/` 或 `~/.hermes/skills/` | 完整技能＋脚本（需 shell） |
| **ChatGPT / Claude.ai / Meta Muse App** | 上传 `skills/academic-writing-skills-zh-cn/SKILL.md` 或 `skills/paper-review-zh-cn/SKILL.md` 与草稿 | 纯规则引导（不含本地脚本） |

*以下命令以本 repo 的 clone 为工作目录。若以 plugin 安装，直接说“帮 my_paper.docx 跑稿件检查”即可。*

```bash
python skills/academic-writing-skills/scripts/manuscript_check.py my_paper.docx --stage draft
python skills/academic-writing-skills/scripts/audit_revision_coherence.py compare before.docx after.docx
```

<sub>**安装版本：** marketplace 跟踪 `main`，GitHub release 与本地缓存分别更新，更新后请确认实际安装版本。</sub>

## 直接试用

附上要处理的文字与来源，用一般文字指定 skill 名称即可。

### 研究定位与大纲

```text
请使用 academic-writing-skills-zh-cn skill，厘清这篇论文的研究定位并建立 extended outline。
确认研究缺口、问题、证据，以及每段的功能。
暂时不要撰写正文。
```

### 修改一个段落

```text
请使用 academic-writing-skills-zh-cn skill，只修改这个段落。
保留研究目标、比较关系、适用范围与已确立的专业用词。
检查修改后的意思与连贯性；缺少的证据请指出。
```

### 审查整篇论文

```text
请使用 paper-review-zh-cn skill，对正文与补充材料进行四轮审查：
论证与结构、证据与主张范围、学术表达、交付完整性。
定位各项问题，说明依据及影响，先不要修改文件。
```

<details>
<summary>更多范例：逐段撰写与对齐 reviewer response</summary>

### 规划与逐段撰写

```text
请使用 academic-writing-skills-zh-cn skill，先规划这一节，再逐段撰写。
每段写之前，先说明重点、证据、推论界线，以及与前后文的关系。
写完后，复查意思、术语与连贯性。
```

### 对齐 reviewer response

```text
请使用 academic-writing-skills-zh-cn skill，将 response 与最新正文及补充材料对齐。
保留作者已写好且正确的句子，指出未达成的承诺与无法核实的交叉引用。
只有相关文件确实支持时，才能说某项修改已完成。
```

</details>

## 常见问题（FAQ）

- **能保证降低 Turnitin 或 AI 检测分数吗？** 不保证检测分数；本工具专注改进文字、逻辑与引用准确性，不以规避检测为目标。
- **会直接覆盖我的 Word 原稿吗？** 不会。`scripts/apply_verified_pass.py` 会先验证 `PASS*` 与 SHA-256，默认输出 `<stem>.revised.docx` 并保留修订追踪。
- **支持中文论文与非 IMRAD 领域吗？** 支持。内置繁／简中文入口、中文散文诊断（`PROSE021`/`PROSE022`）与 8 种研究设计适配器。

## 适用界线与进一步说明

审查模块依研究内容渐进载入，包含方程式、psychometrics／SEM、AI／LLM、水资源与洪水模型。

- [Paper Review 指南](./docs/PAPER_REVIEW.zh-CN.md) · [完整使用指南](./docs/USER_GUIDE.zh-CN.md) · [课题组规范模板](./examples/lab-overlay-template.md)
- [图表实例](./skills/academic-writing-skills-zh-cn/references/figures-tables-and-supplements.md) · [叠加层规则](./skills/academic-writing-skills-zh-cn/references/overlay-contract.md) · [版本纪录](./CHANGELOG.md) · [MIT 授权](./LICENSE)
