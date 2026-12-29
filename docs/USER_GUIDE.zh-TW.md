# 完整使用指南

這份文件收錄從首頁移出的進階說明。多數使用者可直接從 README 的任務範例
prompts 開始。以下範例皆採平台中立寫法：以一般文字指定 skill 名稱，不依賴
特定 client 的調用符號。

[English](./USER_GUIDE.md) | [简体中文](./USER_GUIDE.zh-CN.md)


以下範例使用繁中入口 `academic-writing-skills-zh-tw` 與
`paper-review-zh-tw`；同一功能擇一語言即可。指引語言不決定論文交付語言，
例如可用繁中討論、保留英文正文。

## 選擇 skill

需要規劃、撰寫、修改、同步或準備投稿材料時，使用
`academic-writing-skills-zh-tw`；只需要審查與找出問題時，使用
`paper-review-zh-tw`。要求 review 預設不代表授權修改檔案。

同一項任務選一種語言入口即可，不必同時載入三種版本；手動複製資料夾安裝審查入口時，請一併安裝同語言的寫作入口。中文版翻譯的是操作指引而非自動將英文論文翻成中文，且既有的英文詞彙掃描僅針對英文散文而非中文文法檢查器。

## 建議提供的資料

| 任務 | 建議資料 |
|---|---|
| Outline | 研究目的、gap、questions、methods、現有 evidence、目標 venue，以及本稿不能提出的 claims |
| 撰寫或修改 | 核准的 outline、可使用的 sources／results、鎖定術語與前後文字 |
| 科學審查 | Exact active manuscript、figures、tables、supplement 與預定 review stage |
| Revision-round 核對 | Current manuscript、prior comments、response letter，以及可取得的 prior version |
| 投稿前檢查 | Exact submission files、目前 venue requirements 與 metadata |

涉及多個檔案或版本時，可在 prompt 前加入：

```text
TASK: [plan / draft / revise / review / submission check]
ACTIVE FILES: [這次要審查或修改的 exact versions]
AUTHORITY SOURCES: [發生衝突時應以哪些 results、data、code、approved outline 或 decisions 為準]
LOCKED DECISIONS: [不得改變的 wording、numbers、questions 或 claims]
NONCLAIMS: [本稿不能提出的 interpretations 或 conclusions]
TARGET / STAGE: [venue，以及 developmental / substantive / integration / submission]
```

`developmental` 適用於 outline 或未完成的初稿；`substantive` 表示核心科學
內容已具備；`integration` 用於完整主稿與 companion files；`submission`
只用於實際準備提交的 exact package。

需要修改時，建議提供 editable source 或 DOCX；只做 review 且內容可清楚閱讀
時，PDF 即可。Figures、tables 或 supplement 若無法在主稿內完整辨識，請另外
附上。逐項核對 citations 時需提供 source papers；檢查 reproducibility 時需
提供 code／data；檢查期刊格式時需提供目前有效的 journal guide。

## 更多 prompt 範例

### 建立 extended outline

```text
請使用 academic-writing-skills-zh-tw skill，根據附件建立 extended outline。確認 gap、
research questions、methods、現有 evidence、預定 contribution 與 nonclaims。
每個 planned paragraph 都列出 function、claim、authorized evidence、
inference limit 與 bridge。暫時不要撰寫完整正文。
```

### 撰寫 section

```text
請使用 academic-writing-skills-zh-tw skill，依照已核准的 outline 與提供的 sources 撰寫
Section 2.3。保留所有 locked terms、numbers 與 citations，並逐段檢查
claim、evidence、development 以及與前後文字的銜接。
```

### 檢查術語與流暢度

```text
請使用 academic-writing-skills-zh-tw skill 修改這一節的 terminology consistency、可避免的
非技術詞重複、stock phrasing 與 paragraph flow。保留必要的 technical
repetition，不要改變科學意義、數值、citations 或 claim strength。
```

### 套用選定的 review comments

```text
請使用 academic-writing-skills-zh-tw skill 處理 review items 1、3、5。需要 missing source
或 author decision 的項目繼續列為 open，並將每一項 material change 同步到
受影響的 sections、displays、supplement、Abstract 與 Conclusion。
```

### 驗證 revision round

```text
請使用 paper-review-zh-tw skill 比較 current manuscript、reviewer comments、response
letter 與 prior version。將每個 issue 分為 resolved、partial、open、
regressed、waived、new 或 not verifiable；不能只依 response letter 判定所有
受影響檔案都已完成修改。
```

### 檢查投稿檔案

```text
請使用 paper-review-zh-tw skill，在 submission stage 檢查 exact manuscript、supplement、
figures、tables、highlights、cover letter、declarations 與 metadata。列出
release blockers；只有實際檔案全部支持時，才能標示 SUBMISSION_READY。
```

## 章節指南

`academic-writing-skills-zh-tw` 會依請求與稿件自動選用對應的章節模組，不需手動一次載入全部指南：

| 工作 | 對應指南 |
|---|---|
| 研究定位、大綱、引言與研究背景 | [生命週期](../skills/academic-writing-skills-zh-tw/references/lifecycle-and-routing.md)及[引言／背景](../skills/academic-writing-skills-zh-tw/references/introduction-and-study-context.md) |
| 方法、資料與假設 | [方法與假設](../skills/academic-writing-skills-zh-tw/references/methods-and-assumptions.md) |
| 結果、討論與研究限制 | [結果](../skills/academic-writing-skills-zh-tw/references/results-and-explanation.md)及[討論／限制](../skills/academic-writing-skills-zh-tw/references/discussion-and-limitations.md) |
| 結論與摘要 | [研究身分、綜整與濃縮](../skills/academic-writing-skills-zh-tw/references/conclusion-and-abstract.md) |
| 圖、表、SM 與參考文獻 | [圖表／SM](../skills/academic-writing-skills-zh-tw/references/figures-tables-and-supplements.md)及[文字／引用](../skills/academic-writing-skills-zh-tw/references/prose-and-citation-editing.md) |
| Reviewer response 與修回對照 | [回覆流程](../skills/academic-writing-skills-zh-tw/references/reviewer-response-workflow.md) |

## Review stages

| Stage | 用途 |
|---|---|
| Developmental | Outline 或未完成初稿的結構、gap、questions 與 planned evidence |
| Substantive | 科學有效性、methods、evidence、interpretation 與 reproducibility |
| Integration | 完整稿件的跨 section 與跨檔案一致性 |
| Submission | 實際投稿檔案的 release readiness |

## 自動選擇 review modules

`paper-review-zh-tw` 會根據稿件本身選擇最小且足夠的技術 references，使用者不需
手動指定 modules。現有涵蓋範圍包括：

- equations、notation 與 derived-display provenance；
- surveys、psychometrics、CFA、SEM、mediation 與 multi-group comparison；
- simulation、ABM、ML、GenAI、LLMs 與 synthetic respondents；
- water resources、coupled human-natural systems、policy 與 uncertainty；
- flood risk、hydrodynamics、catastrophe modeling、exposure、vulnerability 與
  loss；
- prior-comment 與 revision-round regression checks。

單一 keyword 或 study-area mention 不足以啟用模組。Advisor-strict 或
project-precedent overlay 只有在相關 context 被明確要求或確認時才會使用。

## 長期專案

一次性的修改不需額外設定。反覆修改的多檔案專案可以建立 manuscript state：

以下指令以完整 checkout 的根目錄為起點，使用其中的英文共用工具。
若只手動安裝某語言的 skill，請將 script 路徑改成該資料夾實際安裝的位置；
後面的 pytest 範例只適用於完整 checkout，不是一般使用者的必要步驟。

```bash
python skills/academic-writing-skills/scripts/init_manuscript_state.py manuscript_state.json
```

State 會記錄 active artifacts、authority sources、locked wording、facts、
terminology、decisions、open issues 與 release checks，不會保存每一次局部用字。

可使用的 diagnostics（建議優先用 `manuscript_check.py` 一鍵體檢）：

使用 `manuscript_check.py` 時，完整圖說清單用 `--companion`。獨立的 UTF-8 補充目錄或摘錄（.txt、.md、.markdown、.tex）用 `--supplement`，僅檢查文字格式，略過與主文逐條比對圖說。各引用項目是否支持主張仍須另行核對。

```bash
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --supplement index.txt extracts.md --json
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --stage draft
python skills/academic-writing-skills/scripts/manuscript_check.py manuscript.docx --stage submission --project-root . --require-analysis-audit  # 實證投稿；非實證可用 --analysis-waiver "not-applicable: <reason>"
python skills/academic-writing-skills/scripts/audit_manuscript_state.py manuscript_state.json
python skills/academic-writing-skills/scripts/audit_text_consistency.py manuscript_state.json
python skills/academic-writing-skills/scripts/audit_prose_patterns.py manuscript_state.json
python skills/academic-writing-skills/scripts/build_context_envelope.py manuscript.docx --target "4.2" --mode revise --output workdir/context_envelope.txt
python skills/academic-writing-skills/scripts/run_scoped_manuscript_pass.py --manuscript manuscript.docx --target "4.2" --preset revise --backend envelope-only --workdir workdir --json
python skills/academic-writing-skills/scripts/apply_verified_pass.py --manuscript manuscript.docx --workdir workdir --json
python skills/academic-writing-skills/scripts/verify_delegate_numbers.py --mode curated_salience --before before_passage.txt --reply-json delegate_reply.json --spine workdir/spine.json --json
python skills/academic-writing-skills/scripts/audit_docx_structure.py manuscript.docx
python skills/academic-writing-skills/scripts/audit_companion_limits.py --highlights highlights.txt --abstract abstract.txt --tex manuscript.tex --bib references.bib --docx-tables manuscript.docx
python skills/academic-writing-skills/scripts/audit_revision_triad.py --clean-revision manuscript.docx --response response.docx --stage final
python skills/academic-writing-skills/scripts/audit_figure_style.py figure_script.py figure.png
python skills/academic-writing-skills/scripts/run_regression_tests.py
```

這些 scripts 只找出需進一步判讀的 candidates，不會自行認定文字由 AI 生成，
也不會直接判定 technical term 過度重複。

## 使用邊界

- Skills 不會編造 assumptions、analyses、results、citations、mechanisms、
  thresholds、reviewer preferences 或 metadata。
- Technical terms 不會為了表面變化而進行 synonym rotation。
- AI-like prose patterns 只是 editing diagnostics，不是 authorship 的證據。
- Response letter 不能證明修改已出現在所有受影響檔案中。
- 本 plugin 是 source verification、statistical software、reference managers、
  rendering 與 tracked-change tools 的補充，不會取代它們。

## 測試

```bash
python -m pytest tests/ -q
python skills/academic-writing-skills/scripts/run_regression_tests.py
```

<a id="before-and-after-walkthrough"></a>
## 修改前與修改後實戰範例（繁體中文合成案例）

假設你將一篇結合問卷調查與 LLM 模擬推估的調適行為論文投往水資源管理期刊：

1. **撰寫正文前（`Pre-Draft Alignment Blueprint`）：** `academic-writing-skills-zh-tw` 會先暫停並產出對齊藍圖：
   - **段落功能表（`WHAT / WHY / HOW`）：** 步驟 1（流域調適風險與多波問卷成本）→ 步驟 2（分流文獻評述：統計外推與代理人模型之優勢及結構限制）→ 步驟 3（跨波次群體與個體更新的具體缺口）→ 步驟 4（增補歷史提示條件評估與 `SQ1–SQ2`，並明確標記不得推論「足以取代實體受試者」）。
   - **期刊口吻與術語首次引導：** 全文以流域管理與家戶調適決策為主語，首次提到「零樣本 LLM」時以功能白話說明其為「無須微調權重、依去識別化家戶背景生成問卷評分的文字模型」。
2. **繁中壞 AI 段落與修訂結果：**
   - **修改前（AI 空洞套語＋未解術語＋越界結論）：**「在當今快速演進的防洪領域中，LLM 扮演著至關重要的核心角色……過去從未有任何研究探討過零樣本隨機角色提示條件化……模型達成 0.04 誤差，證明模擬受試者已完美複製人類行為並可全面取代實體調查。」
   - **修改後（水資源主軸＋白話引導＋條件與推論邊界）：**「雖然多波次問卷能追蹤風災後投保變化，反覆施測成本仍高；既有的迴歸代理人受限於預設函式，因此本研究測試零樣本大型語言模型（依去識別化背景生成評分的文字模型）於增補前期經歷條件（伴隨提示變長）下對 *N* = 840 家戶的推估表現。第 2 波群體均值誤差為 0.04，但個體跨波變化誤差仍劣於零變化基準規則，尚不足以取代實體抽樣調查。」
3. **四張代表性科學圖表修改前後獨立大圖（`./images/examples/`）：** 採用內建 `assets/publication_clean.mplstyle`（`pdf.fonttype: 42`）與 `assets/publication_figure_template.py` 產出獨立 `*_before_zh-TW.png` 與 `*_after_zh-TW.png` 對照圖，示範極簡開放式 L 型座標軸（無頂／右框線與雜訊網格）、大字級無小字（`FIG008`）、半透明誤差帶與白框標記點、多子圖去圖內標題／`Note:` 並採 `(a)`／`(b)`＋組別標籤與圖外圖例（`ex1_multipanel_*_zh-TW.png`）、誤差門檻專屬刻度 `0.08` 與無 `.bar_label()` 雜訊（`FIG009`，`ex2_threshold_*_zh-TW.png`）、超過 10 個具明確分組依據情境逐點呈現並標示中位數與 `-$40K` 格式（無合理分組時改用點圖，`ex3_distribution_*_zh-TW.png`），以及具備跨欄表頭、最佳指標粗體、`N`、`95% CI` 與精簡表註之 `表 1.`（`ex4_table_*_zh-TW.png`），並附上 LaTeX（`booktabs`、受 `FIG010` 驗證之 Type 42 向量 `.pdf`）、Word（`.docx`）範本，且複雜分領域圖表與 4 步混合架構圖一律路由至 [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer)（致謝 [PaperDraw](https://github.com/xzx34/PaperDraw)、[figures4papers](https://github.com/ChenLiu-1996/figures4papers) 與 [SciencePlots](https://github.com/garrettj403/SciencePlots)）。
4. **五步引導式 Results 敘事（由大到小、由淺至深）：** 報出 `RMSE = 0.041` 與 `0.29` 前，先寫清該段欲驗證的目的、為領域外讀者解釋圖 2A/B 比什麼與誤差高低方向，依「群體趨勢 → 個體變動」報告關鍵數值後立即點出 `so what`，並收束回答研究假設、`SQ1` 或論文總目標（Overarching Goal）。
