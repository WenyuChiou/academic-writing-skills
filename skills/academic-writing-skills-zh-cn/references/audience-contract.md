# 读者与阅读预算契约

在决定开场角度、解释深度、术语预算与图表密度之前，先确立谁会阅读此份产物。在选题、研究设计、写作、制图、审稿与简报之间共用同一份读者记录。

## 标准记录（选用 YAML／Frontmatter）

```yaml
audience:
  primary: desk_editor | specialist_reviewer | cross_field | grant_panel | thesis_committee | policy_practitioner
  secondary: null            # at most one
  decision: "what decision the reader makes after reading"
  budget: "90s | 10min | full read"
  knows: []
  does_not_know: []
  likely_misreading: ""
  source: user | venue_profile | inferred
```

## 零负担规则

- 单句或纯语法编修不触发。
- 若已有 Venue Profile，直接推断并以一行说明，不重复提问。
- 仅当两类合理读者会导致实质不同的结构或写法时，才提出一个精简问题。
- 仅在项目已维护 `.research/` 或 `manuscript_state.json` 时写入状态文件。
- **硬性不变量：** 读者设定只能调整顺序、解释深度与数值显著性，绝不能改变事实、数字、引用支持、因果强度或已知限制。

## 六类读者原型（默认值——期刊规范优先）

| 原型 | 开场切入 | 术语预算 | 数值显著性与图文分工 | 图与图注 | 主张与限制 |
|---|---|---|---|---|---|
| `desk_editor` | 前两句说清问题与改变了什么认识 | 摘要新术语 `<= 2`、缩写 `<= 2` | 正文突出 1–2 个决定性数字，其余交给表格／SM | Fig. 1 可独立看懂主结论 | 一句主张加适用范围；核心限制留在显眼处 |
| `specialist_reviewer` | 直接点出最接近的前人研究与边界差异 | 可使用精确领域术语 | 效应量、置信区间、`n` 与基准齐全；完整矩阵放表格／SM | 标明 `n`、误差线含义与检验方法 | 正面回应最强替代解释与排除证据 |
| `cross_field` | 先讲具体现象或决策，再引出方法名称 | 每段新概念 `<= 1`；日常双关词（`local`、`agent`、`calibration`）首次使用先消歧 | 每个关键数字配比较基准 | 解释编码方式与「高」代表什么 | 明确区分模型产出与现实观测 |
| `grant_panel` | 首页开头涵盖问题、缺口、可检验目标与为何是现在（NSTC / NSFC / NSF / NIH） | 非本专业委员能读懂首页 | 突出可行性数字：初步数据、样本、时程 | 一张总览图串接目标 → 方法 → 产出 | 主张写成可证伪目标；风险配替代方案 |
| `thesis_committee` | 说明研究问题与各章节之间的衔接 | 保留完整正式定义 | 保留推导与完整敏感度细节 | 图注完整链接正文与附录 | 逐问明确作答并交代边界条件 |
| `policy_practitioner` | 开头直指具体决策与可执行权衡 | 日常语言加精简术语表 | 将指标换算成人数、金额或频率 | 图上直接标注决策门槛 | 明确写出建议**不**适用的情境 |

## 申报书资助机构对应（轻量说明）

针对申报书（`grant_panel`），可将 `audience-contract.md` 与简短资助机构对应（章节页数上限、重要性与可行性权重、初步成果期待，适用 NSTC、NSFC、NSF 或 NIH）并用。切勿捏造机构规定或预算表单；请直接核实当期申报指南。

## 跨技能衔接

- `gap-to-topic` 记录需要说服谁（`primary`、`decision`）。
- `research-design-helper` 记录该读者要求的证据。
- `academic-writing-skills` 与 `technical-visual-explainer` 直接读取 `audience` 而不重复询问。
- `paper-review` 在备忘录表头输出 `READER:` 并据此校准审查。
- `research-talk-coach` 仅在演讲听众与稿件读者不同时进行改写。
