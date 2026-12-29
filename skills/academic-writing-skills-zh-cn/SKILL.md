---
name: academic-writing-skills-zh-cn
description: "为学术论文建立研究定位与大纲、规划并修订相互衔接的段落，并在稿件各章节、摘要、补充材料、参考文献及审稿意见回复中，确保主张与证据保持一致。适用于具特定处理范围的起草、实质修订、校对或跨文件整合。保留作者的研究目标、术语、清晰措辞与推论界线；并依据所要求的段落、章节或投稿文件调整检查规模。用户以简体中文沟通时选用，例如写论文、改论文、润色、学位论文、投稿、看逻辑顺不顺；稿件本身可为任何语言。"
---

> 本档为 academic-writing-skills 的简体中文指引。同一功能只需选一种语言入口；指引语言不改变作者指定的稿件或交付语言。程式、schema 与英文写作范例保留原文。

<a id="academic-writing-skills"></a>
# 学术写作技能

<a id="governing-principle"></a>
## 指导原则

保留作者的证据、原意与已锁定的决定，同时使学术论证清晰、可重现、内部一致，且强度不超出证据所允许的范围。绝不可凭空捏造结果、机制、文献引用、元数据、分析或领域规范。

将稿件视为持续演进的证据系统，而非孤立散文。遵循作者的写作顺序，但当后续证据改变先前章节时，应回头重开并修订之。

<a id="route-the-task"></a>
## 任务分流

编辑前先确认：所要求的动作（规划、起草、审查、修订、校对或认证就绪状态）；产出物范围（句子至投稿文件包），并将其与变更影响及可用验证来源分开评估；研究原型／设计与审查成熟度；使用中文件与历史参考资料；用户锁定的措辞／事实／术语／决定；以及获准编辑或仅限诊断。

| 请求处理范围 | 默认模式 | 执行内容（其余跳过） |
|---|---|---|
| 单句或单段落修改 | 零配置轻量模式 | 仅修订请求区段；检查局部语义、连贯与已引用术语；若改到内容、顺序或连接词，接着做改后连带检查；不生成配置文件 |
| 核心章节或单章编修 | 限定范围轻量模式（新草稿含蓝图） | 若跨章节起草或委派编辑则使用 `scripts/build_context_envelope.py`；不重跑全篇审查 |
| 全文或修回投稿文件包 | 受管项目＋四轮审查 | 完整对齐、跨档同步、`scripts/manuscript_check.py` 与交付前检查 |

有界限的文字工作使用 **lightweight mode**；全文整合、随附文件协调或发布认证使用 **managed-project mode**。在受管项目中进行局部工作时沿用既有脉络，切勿将段落编修扩大为全篇审查。依 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 分流检查项目。

**编辑范围 ≠ 脉络锚定范围（`Agent A → Agent B` 跨代理交接合约）：** 轻量模式限制的是*写入权限*，绝非切断*全篇架构脉络*。无论检查或修改中段章节，或由主控对话（`Agent A`）委派子代理、Plugin 或外部 CLI（`Agent B`）编修局部单元，皆须通过 `scripts/build_context_envelope.py` 建立确定性脊椎信封（或执行 `scripts/run_scoped_manuscript_pass.py`），严禁仅传递手写摘要；并用 `--readers` 说明读者，让对方写给同一群人看，若具备项目范本设定档则一并传入 `--exemplar-profile`；写入仍锁定目标单元，回传后须经 `scripts/verify_delegate_numbers.py` 与 `scripts/audit_candidate_text.py` 验收方可采纳。

受管项目模式或项目术语作业请依 [state-and-authority.md](references/state-and-authority.md) 执行：沿用既有状态，仅在持续协调确实缺乏记录时运行 `scripts/init_manuscript_state.py`（切勿为单次编辑或新回合重建），动笔前先读已确认术语，新建议应与确认选择分离，并区分设定扫描与词汇完整性。

<a id="confirm-venue-direction-format-and-style"></a>
## 确认发表管道方向、格式与风格

**起草或更动任何内容之前，即使只有一段，也先用一行写明目标读者：他们是谁、知道什么、不知道什么。** 依论文要投到哪里决定，不依题目决定；两群可能的读者需要不同写法时，先问作者（[audience-contract.md](references/audience-contract.md)）。针对发表管道导向规划、实质重组、图表／文献格式或投稿检查，先确认目标期刊、文章类型、读者群与出版阶段，并运用 [overlay-contract.md](references/overlay-contract.md) 的 **Venue Profile** 与 [audience-contract.md](references/audience-contract.md) 的六类 **Audience & Reading-Budget Contract**。沿用现行设定档、核实已变更之官方规范、未选定期刊时保持临时性建议，且勿因纯语法编修触发重选期刊。将 ABM 范例作为立足于来源的推理辅助，而非通用范本。为特定领域起草或重组时，加载 [field-writing-profiles.md](references/field-writing-profiles.md) 中对应的一节（计算机科学、水资源，或供其他领域填写的空白配置）。若需依 3–5 篇可比较论文校准风格（用户未提供或少于 3 篇时主动检索公开获取论文），请加载 [exemplar-style-calibration.md](references/exemplar-style-calibration.md)（官方发表园地规范始终优先于范本）。

针对扩展大纲或所要求的摘要／审稿回复／图表呈现示范，参阅 [professor-teaching-cases.md](references/professor-teaching-cases.md)（优先遵循作者范例；以附有引文与证据需求的清晰主题句串连论点）；切勿一次载入全部范例或将纯语法编辑扩大为章节审查。

<a id="follow-the-manuscript-lifecycle"></a>
## 遵循稿件生命周期

将工作对应至生命周期（不强求成文顺序等同写作顺序）：(1) 项目权威来源、原型与发表管道；(2) 扩展大纲、Introduction、缺口、问题与贡献；(3) 背景、资料、理论与 Methods；(4) 依核实分析／图表／证据建构 Results；(5) Discussion、替代解释、意涵、限制与未来工作；(6) 依稳定证据图谱归纳 Conclusion；(7) 重建标题、Abstract、highlights 与总结；(8) 调和参考文献、平行 SM、元数据与投稿文件；(9) 通过针对具体交付物的发布检查。

每阶段皆须检验**由上而下**（缺口 → 问题 → 方法 → 预期证据）与**由下而上**（证据 → 结果 → 解读 → 贡献与总结主张）双向对齐，并参阅 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 的关卡、成熟度与变更影响类别。仅依当前读者功能或相依项目选择性载入指南：

- [introduction-and-study-context.md](references/introduction-and-study-context.md)：章节功能与配置，不设固定段数（局部语言编辑改用散文检查）。
- [methods-and-assumptions.md](references/methods-and-assumptions.md)：以研究为主体与角色先于细节的顺序；区分规则／数值出处、应用假设与验证证据；假设性范例仅供推理辅助。
- [results-and-explanation.md](references/results-and-explanation.md)：面向非领域读者的五步结果弧线、由大到小与由浅至深推进、图表引导、立即点出「so what」、假设／`SQ`／目标扣合、实证与程式设定机制之区分、跨图表重写前之[共同答案规划](references/results-and-explanation.md#plan-the-joint-answer-before-rewriting)，以及针对拟议解读的现行证据核对。
- [discussion-and-limitations.md](references/discussion-and-limitations.md)：解读与延伸分析模式、敏感度边界与特定限制优先原则。
- [conclusion-and-abstract.md](references/conclusion-and-abstract.md)：动笔前先回溯研究目标、工作、比较层级与范围；保留作者清晰措辞并区分研究主体定位与发现。
- [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md)：最终尺寸清晰度、图注／注记、平行 SM、编号与项目格式。

在章节完成或实质修订时执行 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 的条件式章节结尾盲点检查（纯语法编辑不执行，且不声称穷尽未知的未知）。限定范围的读取不扩张编辑权限。

<a id="draft-from-explicit-writing-contracts"></a>
## 依据明确的写作契约起草

起草前先订明读者功能、最窄可防守主张、获授权证据与数值价值（以[证据价值分流](references/results-and-explanation.md#pre-writing-evidence-value-triage-and-displayprose-division-of-labor)区分正文与图表／SM 分工）、不臆测机制的展开，以及段落桥接；并依范围执行 [universal-integrity.md](references/universal-integrity.md) 的草稿前逻辑检查。

针对**全新 Introduction、多段落核心章节起草或实质性章节重组**（排除纯语法修正、单段局部修订及明确要求立即产出全文者），先输出**草稿前对齐蓝图（Pre-Draft Alignment Blueprint）**并**暂停等待作者确认**：

1. **首句式延伸大纲：** 以编号主题句呈现从宏观问题、分流文献综述到研究缺口与回应的完整逻辑链。
2. **段落蓝图表（`WHAT / WHY / HOW`）：** 逐段列出读者功能（`WHAT`）、设立理由（`WHY`）、分析推进（`HOW`）、最窄核心主张、获授权证据、推论界线／不主张事项与衔接关系；Results 章节一并标明对照假设／`SQ/RQ`／总目标之由大到小、由浅至深阶梯与两阶段证据价值分流。
   确认后，依 [outline-to-paragraph.md](references/outline-to-paragraph.md) 一次展开一段：选定段落写法、为每句注明作用，再动笔。图表只在第一次出现时解释；每组结果以意义及其回答的问题收尾。
3. **目标期刊语境与跨领域术语首次引导表：** 锁定目标读者，列出借用的跨学科、AI／LLM 或统计术语之首次出现位置、功能角色与数值方向；删除非必要行话。

若作者要求过载实证草稿改写预览（`Mode R`），产出不改动原档的 `.md` 预览稿，并附图表省略对账单与下游（`Abstract`、`Highlights`、`Discussion`、`Conclusion`）`Class B` 同步清单；数值精简仅适用于 `plan`、`draft` 或获授权的实质 `revise`（`proofread` 与定稿保留已核实数值）。若段落功能、证据或位置未过关，切勿仅润饰语气使其显得流畅。

- **批注／选取范围编修：** 依 [comment-scoped-revision.md](references/comment-scoped-revision.md) 核对选取范围与讨论串，区分阅读与编辑范围、比对授权边界、分开评估疑虑解答与字面改动，切勿将选区扩大为整段或将标题定位的广义指示缩为仅改标题。
- **实质起草或格式化文件编修：** 起草前先读 [execution-and-acceptance.md](references/execution-and-acceptance.md)，依读者路径与图注／本文／SM 配置执行，优先保留作者主要比较，并维持与项目状态互通的阶段记录（局部精简、章节／全面审查边界扩充）。
- **读者连贯与跨领域可读性：** 将句间连贯列为首次交付前与任何实质修订后的高优先关卡；套用 [workflow handoff test](references/prose-and-citation-editing.md#workflow-handoff-test) 与 [discussion-and-limitations.md](references/discussion-and-limitations.md) 的限制／缺陷分类（纯语法局部编辑跳过扩展关卡）。于首次出现处补足最小必要脉络，并在明确要求独立可读性审查、概念密集章节或反复理解卡关时载入 [independent-reader-review.md](references/independent-reader-review.md)（切勿将 AI 读者充当人类验证）。
- **改后连带检查。** 单个段落改好了，前后文仍可能因此断掉。凡是改到内容、顺序或连接词，依 [structure-and-flow-review.md](references/structure-and-flow-review.md) 执行：记下这段承接什么、交出什么；连同前后段重读；在全文搜索依赖旧写法的文字。获准范围以外需要联动的地方要报告，不可默默修改。两个版本都有文件时，运行 `scripts/audit_revision_coherence.py`，并逐句判断重读清单；模式提示抓不到多数语义改变。
- **跨多次要求的修改。** 作者持续修改同一篇论文时，依 [revising-across-requests.md](references/revising-across-requests.md) 运行。改之前先留备份（LaTeX 备份整个文件夹）；新对话先找 `revision_notes.md` 或项目纪录。每次修改后，列出其他地方已不一致的*待改清单*，并把未完成项目带到下一次要求，直到作者套用或拒绝。更改名称、更换数字、文本读起来像 AI、改写，以及完整审稿前的一致性检查，也用这份指引。
- **深层架构检核。** 用户问到逻辑、架构或顺畅度，或审查章节与全文时，先完成 [structure-and-flow-review.md](references/structure-and-flow-review.md) 的五轮阅读，再润色句子，并以稿件本身的语言判读。
- **段落与读者审查。** 实质修订时，先将各段首句连起来读，指出每段的任务、证据如何支持重点，以及读者为何要接着看下一段。修复拆段或调序造成的断点，保留功能完整的短段。先交代尚待解答的问题，再说研究计划。关键信息应在使用前说明。自动检查的 `PASS` 与 `reader_review` 分开报告，逐位说明读者实际看过的范围。

<a id="apply-universal-integrity-gates"></a>
## 套用通用诚信关卡

依所要求范围与直接相依性评估适用关卡，勿因局部编辑重跑全文检查：

1. **权威来源与契约：** 事实仅取自已确认来源（不从版式或旧草稿推断）；除非授权语义变更，保留已锁定的缺口、任务、问题、结果、贡献与不主张事项。
2. **对齐与方法–证据：** 将受影响问题连结至方法、证据、实质答案与假设边界。
3. **主张处理范围：** 严格区分方向、幅度、不确定性、显著性、等价性、因果、机制、预测与通用性。
4. **跨产出物、版本与发布：** 传播重大变更至所有受影响文件；确立单一使用中版本；存在高风险阻碍或未解必要来源时，绝不使用 `FINAL`、`VERIFIED` 或 `SUBMISSION_READY`。
5. **散文诚信：** 保持一概念一术语，依 [prose-and-citation-editing.md](references/prose-and-citation-editing.md) 核查跨领域理解与名词串清晰度，区分必要技术重复与可避免重复，且不使用同义词轮替掩盖重复。

完整段落、摘要、结论、引文与四轮规则见 [universal-integrity.md](references/universal-integrity.md)。

<a id="select-study-design-adapters-and-overlays"></a>
## 选择研究设计配接器与叠加规则

依研究设计而非学科标签载入 [study-design-adapters.md](references/study-design-adapters.md) 的适用章节（量化／问卷、实验／准实验、质性、混合方法、计算／模拟、AI/LLM、证据整合／统合分析、理论／方法／资料论文）；混合设计应组合套用，并将检查视为待证据回答的问题。

套用任何领域技能、审稿规准、指导教授清单、报告标准或期刊指南前，先读 [overlay-contract.md](references/overlay-contract.md) 并将规则归类为研究设计要求、领域惯例、审稿者偏好／语调、发表要求或项目特定事实。切勿将叠加规则升格为通用规则；若与证据、作者指示或伦理冲突，应保留证据并回报冲突。已确认的项目／实验室叠加规则仅可与上述通用关卡并用（将文件名、偏好与分级方案隔离于叠加层内），声称已套用前须先确认实际存在，且不得自行捏造未提供的团队规则。

<a id="handle-reviewer-responses"></a>
## 处理审稿意见回复

针对反驳信、审稿回复或指导教授编修后的回复草稿，依 [reviewer-response-workflow.md](references/reviewer-response-workflow.md) 核对意见账本、回复顺序、证据、交叉参照与格式检查，并区分审稿人回复、稿件／SM 修改与给指导教授的内部回复。首次实质回复须涵盖变更内容、证据、解读、对稿件影响与尚余边界。

<a id="control-material-changes"></a>
## 管控重大变更

编辑前为每项变更分类：

- **Class A — 语义契约：** 缺口、任务、问题、结果、贡献、因果或验证定位（重开全链与所有总结）
- **Class B — 证据或方法：** 资料、样本、模型、分析、数值、图表与研究限制（重开受影响方法、结果、视觉、SM 与总结）
- **Class C — 元数据：** 作者、机构、资助、角色、声明与连结（重开全部投稿产出物与元数据）
- **Class D — 表面层次：** 不改动科学意义的语法、标点、排版与局部清晰度（需局部语义差异与格式检查）

跨方程式、功能变数、引文、XML 或元数据进行全域替换前，必先执行受保护脉络检查与变更后差异比对。

<a id="use-deterministic-audits-as-evidence-not-judgment"></a>
## 将确定性审查作为证据而非评判

受管流程在适用时运行随附指令码（所有相符项皆须在脉络中判读；指令码通过绝不取代实质阅读）：

- `scripts/manuscript_check.py`：统一单一入口体检工具，按扩展名与 `--stage` 自动串跑散文、`.docx` OOXML、表格／图注、LaTeX／BibTeX、状态一致性与三件套核查
- `scripts/audit_manuscript_state.py`：验证状态完整性、来源连结、问题对齐、维度覆盖率与发布阻碍
- `scripts/audit_text_consistency.py`：撷取支援格式文本并扫描已锁定字串、禁用异体词与事实冲突
- `scripts/audit_prose_patterns.py`：检报完全重复、句首／片语重复、陈腔滥调、非技术字词过度使用、图表关联行内数值过载（`PROSE018`）、中文节奏／句首单调（`PROSE027`）、跨段让步句首依赖（`PROSE023`）、空洞段尾（`PROSE024`）、三件套密度（`PROSE025`）与均匀段落群（`PROSE026`），不声称 AI 撰写
- `scripts/audit_epistemic_diff.py`：比对改前改后文字，检测未授权因果／情态强度漂移（`EPIST001`–`EPIST002`）、否定翻转（`EPIST003`）与数字／引用／方向漂移（`EPIST004`）
- `scripts/audit_revision_coherence.py`：`compare` 列出需对照修改重读的未改句子，另附少数模式提示（`COHER001`–`COHER008`、`COHER010`–`COHER013`：指代对象消失、句间关系改变、旧数字残留、定义丢失、项数不符、章节指向失效、顺序变动、重复叙述、名称更改不完全、标题或分段改变、表格内容改变、图说／公式／文献改变）；`outline` 抽出章节与段落骨架；中英文提供完整提示，其他语言仅提供不依赖语言的提示
- `scripts/audit_candidate_text.py`：依项目术语、禁用异体词与散文设定档扫描提议段落并记录杂凑值
- `scripts/build_context_envelope.py`：抽取确定性架构脊椎与受限脉络信封（含只读 `.paper/`、状态与下游依赖锁）
- `scripts/verify_delegate_numbers.py`：验证 `strict_preservation` 或 `curated_salience` 数值溯源、正负号、省略对账与 `Class B` 下游孤儿警示
- `scripts/run_scoped_manuscript_pass.py`：执行／验证跨代理编修（`agy`、`codex`、`claude`、`command`、`envelope-only`）并提供双通道 JSON 隔离
- `scripts/apply_verified_pass.py`：失败关闭回写器，将通过 `PASS*` 验证的编修写入 `.docx`（默认修订追踪）、`.tex` 或 `.md`
- `scripts/init_writing_ledger.py` 与 `scripts/audit_handoff.py`：选用之 `.writing/<stem>.ledger.json`／`<stem>.outline.md` 与范围杂凑记录（`COVERAGE_COMPLETE` ≠ 编辑认证）
- `scripts/audit_revision_triad.py`：核对 Clean Revision、Track-Change Final 与 Response Document 一致性（`working-draft` 或 `final`）
- `scripts/audit_docx_structure.py`：依精确 OOXML 标签检查修订追踪、修订者、批注、父项回复连结、功能变数与预留位置
- `scripts/audit_citations.py`：针对 `.docx` 与 `.md` 稿件执行正文引文与参考文献双向对账（支持作者年份制与编号制）
- `scripts/audit_companion_limits.py`：检查 Highlights（`<= 85` 字符）、Abstract 字数、图注同步、`-$40K` 符号、CSV `available`/`NA`、子量表步长与 `COMP007`–`COMP010`
- `scripts/audit_figure_style.py`：检查 Matplotlib 绘图码、PNG 宽度与导出 PDF 矢量字体，侦测图内标题／图例、字形陷阱、刻度碰撞、轴尺度漂移、图内 `Note:` 与 `Panel A/B` 标签（`FIG007`）、`< 11 pt` 微小文字（`FIG008`）、`.bar_label()` 柱顶杂讯（`FIG009`）与 `/Type3` 位图 PDF 字体（`FIG010`）
- `scripts/run_regression_tests.py`：以随附失败案例验证各审查指令码

<a id="gate-the-exact-candidate-and-run-four-passes"></a>
## 交付前把关具体候选文字并执行四轮审查

最后一次措辞更动后冻结具体交付文本（切勿以旧草稿或无关历史代检），对照写作契约、锁定语义、相邻段落、引文与文献表、术语、禁用异体词、重复与陈腔滥调（散文流畅／破折号／双向引文核对参阅 [prose-and-citation-editing.md](references/prose-and-citation-editing.md)；实质章节、摘要、反驳或禁用词审计并参阅 [banned_words.md](references/banned_words.md)，一律视作脉络诊断），在脉络中解决或记录作者核准之保留理由并记下杂凑值。于首次交付前依 [execution-and-acceptance.md](references/execution-and-acceptance.md) 记录可读性、图注、版面、发表规范与编辑／回复身分；过关后的任何编辑均使结果失效，且未检具体文本前切勿回报 `academic-writing-skills-zh-cn` 已通过。

全篇或投稿文件包审查（或实质章节及其受影响相依项目）须完成四轮独立审查：(1) **论点与结构**、(2) **证据与处理范围**、(3) **学术写作**（勿仅凭风格推断 AI 生成）与 (4) **交付诚信**（含口语朗读测试）；后续若修订重大问题，须重跑受影响之上游与下游检查。

<a id="end-every-check-with-a-functional-completeness-retrospective"></a>
## 每次检查皆以功能完整性回顾作结

回报完成前须于约定范围内逐项检视：(1) 生命周期阶段与产出物全数涵盖；(2) 锁定语义与权威来源受尊重；(3) 问题、方法、结果、解读、限制与总结维持对齐；(4) 适用配接器与叠加层已执行且未泛化；(5) 上下游与随附文件影响扫描完成；(6) 列出未知事项、不可得来源、豁免与阻碍；(7) 说明确定性／结构／视觉检查及限制；(8) 受检者为具体交付物本身；(9) 编辑后精确候选通过适用设定档或已记保留理由；(10) 实质多产出物或投稿前工作皆已通过 [execution-and-acceptance.md](references/execution-and-acceptance.md) 的**十项防漏核查清单**。明确标示 **已检查**、**不适用**、**超出所要求的处理范围** 或 **来源无法取得/未核实**；负空间测试、严重度与就绪标准见 [reviewer-red-team-and-release.md](references/reviewer-red-team-and-release.md)。

<a id="work-with-formatted-files-and-report-the-outcome"></a>
## 处理格式化文件并回报成果

含数据表或图表之交付须遵循 [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md)、运行 `scripts/audit_companion_limits.py`（当交付包含 `.py`、`.png` 或 `.pdf` 图表时并运行 `scripts/audit_figure_style.py`，`.svg`／`.docx` 则用对应格式工具检查）并将渲染检查纳入 [execution-and-acceptance.md](references/execution-and-acceptance.md)（文件操作与逐页视觉验证使用专属文件／表格／简报／PDF 技能；常见图表、简单流程图与三线表从 `assets/figure_kit.py` 搭配 `assets/figure_specs/` 中最接近的领域文件开始；自定义 `(a)`/`(b)` 图可采用 `assets/publication_figure_template.py`，复杂分领域绘图／表格、4 步混合概念／架构图与简报演示图组请路由至 `technical-visual-explainer` 搭配 `diagram-design`；纯局部文字编辑不触发整套逐表审查）。报告开头先陈述就绪状态与阻碍，并列明变更与保留内容、Class A–D 对语义／证据／数值／引文／元数据之影响、已核查与未核实项目、未解豁免及回顾结果——证据仅支持部分审查时绝不称已定稿。
