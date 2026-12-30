<a id="exemplar-style-calibration"></a>
# 范本论文风格校准

运用 3–5 篇近期可比较的论文校准符合发表园地惯例的结构、节奏、语气与术语引导，但绝不复制文字、导入外部事实或凌驾官方期刊规范。

<a id="purpose-and-precedence"></a>
## 目的与优先顺序

范本风格设定档是可重复使用的纯元数据结构参考，存放于稿件项目旁的 `.research/exemplar_style_profile.yml`。切勿将项目专属设定档存入可重复使用的核心技能目录内。

依 [overlay-contract.md](overlay-contract.md) 的优先顺序，范本规律属于严格从属的参考证据：

| 优先序 | 来源 | 效力 |
|---|---|---|
| 1–3 | 研究诚信／伦理、已验证项目事实、用户明确指示 | 具约束力；范本绝不得改动 |
| 4 | 官方发表园地指南与报告准则 | 在格式、篇幅、章节与参考文献上优先于范本 |
| 5 | 研究设计核查 | 决定必要的方法、验证与不确定性报告 |
| 6 | 领域惯例 | 共用基准规范（[field-writing-profiles.md](field-writing-profiles.md)） |
| 7 | 范本风格设定档（`exemplar_style_profile.yml`），与审稿人偏好并列 | 结构、节奏、语气与术语引导的参考校准 |

若范本论文与现行官方发表园地指南不一致（例如旧版排版或已停用的引用格式），应遵循官方指南，并以已核查网址与日期记录 `overrides_exemplars: true`。

<a id="anti-contamination-guardrails"></a>
## 防污染护栏

仅提取**可观察的结构与修辞特征**：章节顺序、标题风格、引言步骤数、段落字数区间、句长节奏、引用密度笔记、语气与谨慎措辞立场、图表图注惯例，以及默认已知与首次引导术语。

- **切勿复制散文或具辨识度的措辞：** 将范本中显著的惯用语、定位子句或标志性句式列入 `forbidden_copy_terms`，避免草稿照抄或变相仿写。
- **切勿导入范本事实：** 除非已针对本研究独立核实，否则不得沿用范本论文的主张、数据集、样本量、阈值、参数、数值结果或文献引用。
- **切勿存储原始散文摘录：** `exemplar_style_profile.yml` 仅保留元数据与精简结构／数值区间，不存入复制段落、摘要或完整原句。
- **切勿对统计平均过度拟合：** 将区间（如 `paragraph_words_range`）视为诊断参考范围，而非扭曲清晰度、证据顺序或作者语气的硬性目标。

<a id="two-input-paths"></a>
## 两条输入路径

<a id="path-1-user-supplied-exemplars"></a>
### 路径一：用户提供的范本

请用户提供 3–5 篇近期论文（PDF、DOCX、Markdown 或直接链接，`discovery_mode: user_supplied`）。提取风格笔记前，先核实可读取的内容范围：

- 可取得全文：标记 `access: user_supplied`（或 `full_text_oa`）。
- 仅有部分正文（例如只有引言与方法）：标记 `access: partial` 并注明实际查看的章节。
- 仅有摘要：标记 `access: abstract_only`；**切勿**宣称已从摘要提取章节顺序、段落节奏、语气、图注惯例或正文术语引导方式。

若用户仅提供 1–2 篇，保留该等论文并主动询问是否通过路径二补足至 3–5 篇（`discovery_mode: mixed`）。

<a id="path-2-proactive-open-access-discovery"></a>
### 路径二：主动检索公开获取论文

当用户未提供范本或少于 3 篇时，运用对话中可用的学术检索工具或技能主动检索公开来源——例如 OpenAlex、arXiv、Europe PMC、PubMed、bioRxiv/medRxiv、Semantic Scholar 或一般网页检索（`discovery_mode: proactive_oa_search`）。

- **访问诚信：** 绝不绕过付费墙、CAPTCHA、登录关卡或反爬虫机制。若论文为非公开获取且仅能读取公开摘要，应诚实标记 `access: abstract_only`，切勿据此推测正文风格。
- **选取优先顺序：** (1) 相同 `target_venue` 与 `article_type`，(2) 近 3–5 年内发表，(3) 研究设计相符，(4) 具公开全文（`access: full_text_oa`）。
- **锁定前请确认：** 先列出 3–5 篇候选论文的期刊、年份、访问层级、`venue_match` 与一句选入理由，让用户确认、删减或替换后再设为 `status: confirmed`。若用户明确要求立即起草而不等待确认，则暂标为 `status: inferred_unconfirmed`，并在稿件外笔记注明为临时参考。
- **无同刊公开全文时的诚实退路：** 扩及相近的公开获取发表园地并在该条标记 `venue_match: adjacent`；同时搭配官方发表园地指南（若可取得）与 [field-writing-profiles.md](field-writing-profiles.md) 的对应章节，明确说明哪些期刊规范尚未核实。

<a id="reusable-profile-schema"></a>
## 可重复使用设定档结构

将项目设定档存于 `.research/exemplar_style_profile.yml`，仅包含元数据与精简结构／数值区间：

```yaml
schema_version: 1
target_venue: "Journal or Conference Name"
article_type: "Research Article"
venue_guide_checked:
  url: "https://example.org/author-guidelines"
  checked_date: "YYYY-MM-DD"
  overrides_exemplars: true
status: confirmed                  # confirmed | inferred_unconfirmed
discovery_mode: proactive_oa_search # user_supplied | proactive_oa_search | mixed
exemplars:
  - title: "Short verified article title"
    authors_short: "FirstAuthor et al."
    year: 2025
    venue: "Journal or Conference Name"
    doi_or_url: "https://doi.org/10.xxxx/xxxxx"
    access: full_text_oa           # full_text_oa | user_supplied | partial | abstract_only
    venue_match: exact             # exact | adjacent
    why_selected: "Same venue, article type, and study design"
style_bands:
  section_order: ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusions"]
  heading_style: "numbered sentence case"
  intro_move_count: "4 moves"
  paragraph_words_range: "120-210"
  sentence_rhythm: "mean 18-24w; varied short pivots"
  citation_style_notes: "parenthetical author-year; clustered after synthesis"
  voice_and_stance: "active first-person plural; hedged causal claims"
  figure_table_norms: "standalone captions with units and n"
  assumed_terms: []
  onboarded_terms: []
forbidden_copy_terms: []
```

保持 `style_bands` 精简且不含原始散文摘录。`forbidden_copy_terms` 用于记录不得在草稿中照字重现的范本特色短语、标题或定位句式。

<a id="cross-checking-audience-and-envelope-wiring"></a>
## 与受众契约核对及信封串接

- **受众对齐：** 将 `style_bands.assumed_terms` 与 `style_bands.onboarded_terms` 对照 [audience-contract.md](audience-contract.md) 的 `knows` 与 `does_not_know`。即使范本因同领域读者而未解释某术语，只要本项目的 `does_not_know` 有列出，仍须在首次使用处解释——作者声明的受众记录具优先权。
- **项目状态参照：** 在 `manuscript_state.json` 中通过 `"exemplar_style_profile": ".research/exemplar_style_profile.yml"` 填入相对 POSIX 路径（依状态档所在目录安全解析；状态内拒绝符号链接、路径穿越与绝对路径）。
- **受限脉络信封：** 对 `scripts/build_context_envelope.py` 传入 `--exemplar-profile <path>`（或由 `state["exemplar_style_profile"]` 读取）。脚本无需新增第三方依赖即可安全验证文件，并将精简的 `EXEMPLAR STYLE:` 摘要行（目标发表园地、`status`、`venue_guide_checked`、精简 `style_bands`、若有 `abstract_only` 则附计数警示，以及仅含数量的 `forbidden_copy_terms`）与 `audience.does_not_know` 引导提醒注入信封表头与 `envelope_inputs_sha256`。
- **审查衔接：** 在 `paper-review` 中提供设定档时，须验证稿件遵守官方发表园地优先于范本的顺序、于首次使用处引导 `does_not_know` 术语，并避免照抄范本措辞。
