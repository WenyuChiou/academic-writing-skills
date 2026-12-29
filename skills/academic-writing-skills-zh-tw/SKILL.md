---
name: academic-writing-skills-zh-tw
description: "為學術論文建立研究定位與大綱、規劃並修訂相互銜接的段落，並在稿件各章節、摘要、補充資料、參考文獻及審稿意見回覆中，確保主張與證據保持一致。適用於具特定處理範圍的起草、實質修訂、校對或跨檔案整合。保留作者的研究目標、術語、清晰措辭與推論界線；並依據所要求的段落、章節或投稿文件調整檢查規模。使用者以繁體中文溝通時選用，例如寫論文、改論文、潤稿、學位論文、投稿、看邏輯順不順；稿件本身可為任何語言。"
---

> 本檔為 academic-writing-skills 的繁體中文指引。同一功能只需選一種語言入口；指引語言不改變作者指定的稿件或交付語言。程式、schema 與英文寫作範例保留原文。

<a id="academic-writing-skills"></a>
# 學術寫作技能

<a id="governing-principle"></a>
## 指導原則

保留作者的證據、原意與已鎖定的決定，同時使學術論證清晰、可重現、內部一致，且強度不超出證據所允許的範圍。絕不可憑空捏造結果、機制、文獻引用、中繼資料、分析或領域規範。

將稿件視為持續演進的證據系統，而非孤立散文。遵循作者的寫作順序，但當後續證據改變先前章節時，應回頭重開並修訂之。

<a id="route-the-task"></a>
## 任務分流

編輯前先確認：所要求的動作（規劃、起草、審查、修訂、校對或認證就緒狀態）；產出物範圍（句子至投稿文件包），並將其與變更影響及可用驗證來源分開評估；研究原型／設計與審查成熟度；使用中檔案與歷史參考資料；使用者鎖定的措辭／事實／術語／決定；以及獲准編輯或僅限診斷。

| 請求處理範圍 | 預設模式 | 執行內容（其餘跳過） |
|---|---|---|
| 單句或單段落修改 | 零設定輕量模式 | 僅修訂要求區段；檢查局部語意、連貫與已引用術語；若改到內容、順序或連接詞，接著做改後連帶檢查；不產生設定檔 |
| 核心章節或單章編修 | 限定範圍輕量模式（新草稿含藍圖） | 若跨章節起草或委派編輯則使用 `scripts/build_context_envelope.py`；不重跑全篇審查 |
| 全文或修回投稿文件包 | 受管專案＋四輪審查 | 完整對齊、跨檔同步、`scripts/manuscript_check.py` 與交付前檢查 |

有界限的文字工作使用 **lightweight mode**；全文整合、隨附檔協調或發布認證使用 **managed-project mode**。在受管專案中進行局部工作時沿用既有脈絡，切勿將段落編修擴大為全篇審查。依 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 分流檢查項目。

**編輯範圍 ≠ 脈絡錨定範圍（`Agent A → Agent B` 跨代理交接合約）：** 輕量模式限制的是*寫入權限*，絕非切斷*全篇架構脈絡*。無論檢查或修改中段章節，或由主控對話（`Agent A`）委派子代理、Plugin 或外部 CLI（`Agent B`）編修局部單元，皆須透過 `scripts/build_context_envelope.py` 建立確定性脊椎信封（或執行 `scripts/run_scoped_manuscript_pass.py`），嚴禁僅傳遞手寫摘要；並用 `--readers` 說明讀者，讓對方寫給同一群人看，若具備專案範本設定檔則一併傳入 `--exemplar-profile`；寫入仍鎖定目標單元，回傳後須經 `scripts/verify_delegate_numbers.py` 與 `scripts/audit_candidate_text.py` 驗收後方可採納。

受管專案模式或專案術語作業請依 [state-and-authority.md](references/state-and-authority.md) 執行：沿用既有狀態，僅在持續協調確實缺乏紀錄時執行 `scripts/init_manuscript_state.py`（切勿為單次編輯或新回合重建），動筆前先讀已確認術語，新建議應與確認選擇分離，並區分設定掃描與詞彙完整性。

<a id="confirm-venue-direction-format-and-style"></a>
## 確認發表管道方向、格式與風格

**起草或更動任何內容之前，即使只有一段，也先用一行寫明目標讀者：他們是誰、知道什麼、不知道什麼。** 依論文要投到哪裡決定，不依題目決定；兩群可能的讀者需要不同寫法時，先問作者（[audience-contract.md](references/audience-contract.md)）。針對發表管道導向規劃、實質重組、圖表／文獻格式或投稿檢查，先確認目標期刊、文章類型、讀者群與出版階段，並運用 [overlay-contract.md](references/overlay-contract.md) 的 **Venue Profile** 與 [audience-contract.md](references/audience-contract.md) 的六類 **Audience & Reading-Budget Contract**。沿用現行設定檔、核實已變更之官方規範、未選定期刊時保持臨時性建議，且勿因純文法編修觸發重選期刊。將 ABM 範例作為立足於來源的推理輔助，而非通用範本。為特定領域起草或重組時，載入 [field-writing-profiles.md](references/field-writing-profiles.md) 中對應的一節（電腦科學、水資源，或供其他領域填寫的空白設定）。若需依 3–5 篇可比較論文校準風格（使用者未提供或少於 3 篇時主動檢索公開取用論文），請載入 [exemplar-style-calibration.md](references/exemplar-style-calibration.md)（官方發表園地規範始終優先於範本）。

針對擴展大綱或所要求的摘要／審稿回覆／圖表呈現示範，參閱 [professor-teaching-cases.md](references/professor-teaching-cases.md)（優先遵循作者範例；以附有引文與證據需求的清晰主題句串連論點）；切勿一次載入全部範例或將純文法編輯擴大為章節審查。

<a id="follow-the-manuscript-lifecycle"></a>
## 遵循稿件生命週期

將工作對應至生命週期（不強求成文順序等同寫作順序）：(1) 專案權威來源、原型與發表管道；(2) 擴展大綱、Introduction、缺口、問題與貢獻；(3) 背景、資料、理論與 Methods；(4) 依核實分析／圖表／證據建構 Results；(5) Discussion、替代解釋、意涵、限制與未來工作；(6) 依穩定證據圖譜歸納 Conclusion；(7) 重建標題、Abstract、highlights 與總結；(8) 調和參考文獻、平行 SM、中繼資料與投稿檔案；(9) 通過針對具體交付物的發布檢查。

每階段皆須檢驗**由上而下**（缺口 → 問題 → 方法 → 預期證據）與**由下而上**（證據 → 結果 → 解讀 → 貢獻與總結主張）雙向對齊，並參閱 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 的關卡、成熟度與變更影響類別。僅依當前讀者功能或相依項目選擇性載入指南：

- [introduction-and-study-context.md](references/introduction-and-study-context.md)：章節功能與配置，不設固定段數（局部語言編輯改用散文檢查）。
- [methods-and-assumptions.md](references/methods-and-assumptions.md)：以研究為主體與角色先於細節的順序；區分規則／數值出處、應用假設與驗證證據；假設性範例僅供推理輔助。
- [results-and-explanation.md](references/results-and-explanation.md)：面向非領域讀者的五步結果弧線、由大到小與由淺至深推進、圖表引導、立即點出「so what」、假設／`SQ`／目標扣合、實證與程式設定機制之區分、跨圖表重寫前之[共同答案規劃](references/results-and-explanation.md#plan-the-joint-answer-before-rewriting)，以及針對擬議解讀的現行證據核對。
- [discussion-and-limitations.md](references/discussion-and-limitations.md)：解讀與延伸分析模式、敏感度邊界與特定限制優先原則。
- [conclusion-and-abstract.md](references/conclusion-and-abstract.md)：動筆前先回溯研究目標、工作、比較層級與範圍；保留作者清晰措辭並區分研究身分定位與發現。
- [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md)：最終尺寸清晰度、圖說／註記、平行 SM、編號與專案格式。

在章節完成或實質修訂時執行 [lifecycle-and-routing.md](references/lifecycle-and-routing.md) 的條件式章節結尾盲點檢查（純文法編輯不執行，且不聲稱窮盡未知的未知）。限定範圍的讀取不擴張編輯權限。

<a id="draft-from-explicit-writing-contracts"></a>
## 依據明確的寫作契約起草

起草前先訂明讀者功能、最窄可防守主張、獲授權證據與數值價值（以[證據價值分流](references/results-and-explanation.md#pre-writing-evidence-value-triage-and-displayprose-division-of-labor)區分正文與圖表／SM 分工）、不臆測機制的展開，以及段落橋接；並依範圍執行 [universal-integrity.md](references/universal-integrity.md) 的草稿前邏輯檢查。

針對**全新 Introduction、多段落核心章節起草或實質性章節重組**（排除純文法修正、單段局部修訂及明確要求立即產出全文者），先輸出**草稿前對齊藍圖（Pre-Draft Alignment Blueprint）**並**暫停等待作者確認**：

1. **首句式延伸大綱：** 以編號主題句呈現從整體問題、分流文獻回顧到研究缺口與回應的完整邏輯鏈。
2. **段落藍圖表（`WHAT / WHY / HOW`）：** 逐段列出讀者功能（`WHAT`）、設立理由（`WHY`）、分析推進（`HOW`）、最窄核心主張、獲授權證據、推論界線／不主張事項與銜接關係；Results 章節一併標明對照假設／`SQ/RQ`／總目標之由大到小、由淺至深階梯與兩階段證據價值分流。
   確認後，依 [outline-to-paragraph.md](references/outline-to-paragraph.md) 一次展開一段：選定段落寫法、為每句註明作用，再動筆。圖表只在第一次出現時解釋；每組結果以意義及其回答的問題收尾。
3. **目標期刊口吻與跨領域術語首次引導表：** 鎖定目標讀者，列出借用的跨學科、AI／LLM 或統計術語之首次出現位置、功能角色與數值方向；刪除非必要行話。

若作者要求過載實證草稿改寫預覽（`Mode R`），產出不改動原檔的 `.md` 預覽稿，並附圖表省略對帳單與下游（`Abstract`、`Highlights`、`Discussion`、`Conclusion`）`Class B` 同步清單；數值精簡僅適用於 `plan`、`draft` 或獲授權的實質 `revise`（`proofread` 與定稿保留已核實數值）。若段落功能、證據或位置未過關，切勿僅潤飾語氣使其顯得流暢。

- **批註／選取範圍編修：** 依 [comment-scoped-revision.md](references/comment-scoped-revision.md) 核對選取範圍與討論串，區分閱讀與編輯範圍、比對授權邊界、分開評估疑慮解答與字面改動，切勿將選區擴大為整段或將標題定位的廣義指示縮為僅改標題。
- **實質起草或格式化檔編修：** 起草前先讀 [execution-and-acceptance.md](references/execution-and-acceptance.md)，依讀者路徑與圖說／本文／SM 配置執行，優先保留作者主要比較，並維持與專案狀態互通的階段紀錄（局部精簡、章節／全面審查邊界擴充）。
- **讀者連貫與跨領域可讀性：** 將句間連貫列為首次交付前與任何實質修訂後的高優先關卡；套用 [workflow handoff test](references/prose-and-citation-editing.md#workflow-handoff-test) 與 [discussion-and-limitations.md](references/discussion-and-limitations.md) 的限制／缺陷分類（純文法局部編輯跳過擴展關卡）。於首次出現處補足最小必要脈絡，並在明確要求獨立可讀性審查、概念密集章節或反覆理解卡關時載入 [independent-reader-review.md](references/independent-reader-review.md)（切勿將 AI 讀者充當人類驗證）。
- **改後連帶檢查。** 單一段落改好了，前後文仍可能因此斷掉。凡是改到內容、順序或連接詞，依 [structure-and-flow-review.md](references/structure-and-flow-review.md) 執行：記下這段承接什麼、交出什麼；連同前後段重讀；在全文搜尋依賴舊寫法的文字。獲准範圍以外需要連動的地方要回報，不可默默修改。兩個版本都有檔案時，執行 `scripts/audit_revision_coherence.py`，並逐句判斷重讀清單；樣式提示抓不到多數語意改變。
- **跨多次要求的修改。** 作者持續修改同一篇論文時，依 [revising-across-requests.md](references/revising-across-requests.md) 執行。改之前先留備份（LaTeX 備份整個資料夾）；新對話先找 `revision_notes.md` 或專案紀錄。每次修改後，列出其他地方已不一致的*待改清單*，並把未完成項目帶到下一次要求，直到作者套用或拒絕。更改名稱、更換數字、文字讀起來像 AI、改寫，以及完整審稿前的一致性檢查，也用這份指引。
- **深層架構檢核。** 使用者問到邏輯、架構或順暢度，或審查章節與全文時，先完成 [structure-and-flow-review.md](references/structure-and-flow-review.md) 的五輪閱讀，再潤飾句子，並以稿件本身的語言判讀。
- **段落與讀者審查。** 實質修訂時，先將各段首句連起來讀，指出每段的任務、證據如何支持重點，以及讀者為何要接著看下一段。修復拆段或調序造成的斷點，保留功能完整的短段。先交代尚待解答的問題，再說研究計畫。關鍵資料應在使用前說明。自動檢查的 `PASS` 與 `reader_review` 分開回報，逐位說明讀者實際看過的範圍。

<a id="apply-universal-integrity-gates"></a>
## 套用通用誠信關卡

依所要求範圍與直接相依性評估適用關卡，勿因局部編輯重跑全文檢查：

1. **權威來源與契約：** 事實僅取自已確認來源（不從版式或舊草稿推斷）；除非授權語意變更，保留已鎖定的缺口、任務、問題、結果、貢獻與不主張事項。
2. **對齊與方法–證據：** 將受影響問題連結至方法、證據、實質答案與假設邊界。
3. **主張處理範圍：** 嚴格區分方向、幅度、不確定性、顯著性、等價性、因果、機制、預測與通用性。
4. **跨產出物、版本與發布：** 傳播重大變更至所有受影響檔案；確立單一使用中版本；存在高風險阻礙或未解必要來源時，絕不使用 `FINAL`、`VERIFIED` 或 `SUBMISSION_READY`。
5. **散文誠信：** 保持一概念一術語，依 [prose-and-citation-editing.md](references/prose-and-citation-editing.md) 檢核跨領域理解與名詞串清晰度，區分必要技術重複與可避免重複，且不使用同義詞輪替掩蓋重複。

完整段落、摘要、結論、引文與四輪規則見 [universal-integrity.md](references/universal-integrity.md)。

<a id="select-study-design-adapters-and-overlays"></a>
## 選擇研究設計配接器與疊加規則

依研究設計而非學科標籤載入 [study-design-adapters.md](references/study-design-adapters.md) 的適用章節（量化／問卷、實驗／準實驗、質性、混合方法、計算／模擬、AI/LLM、證據整合／統合分析、理論／方法／資料論文）；混合設計應組合套用，並將檢查視為待證據回答的問題。

套用任何領域技能、審稿規準、指導教授清單、報告標準或期刊指南前，先讀 [overlay-contract.md](references/overlay-contract.md) 並將規則歸類為研究設計要求、領域慣例、審稿者偏好／語調、發表要求或專案特定事實。切勿將疊加規則升格為通用規則；若與證據、作者指示或倫理衝突，應保留證據並回報衝突。已確認的專案／實驗室疊加規則僅可與上述通用關卡並用（將檔名、偏好與分級方案隔離於疊加層內），聲稱已套用前須先確認實際存在，且不得自行捏造未提供的團隊規則。

<a id="handle-reviewer-responses"></a>
## 處理審稿意見回覆

針對反駁信、審稿回覆或指導教授編修後的回覆草稿，依 [reviewer-response-workflow.md](references/reviewer-response-workflow.md) 核對意見帳本、回覆順序、證據、交叉參照與格式檢查，並區分審稿人回覆、稿件／SM 修改與給指導教授的內部回覆。首次實質回覆須涵蓋變更內容、證據、解讀、對稿件影響與尚餘邊界。

<a id="control-material-changes"></a>
## 管控重大變更

編輯前為每項變更分類：

- **Class A — 語意契約：** 缺口、任務、問題、結果、貢獻、因果或驗證定位（重開全鏈與所有總結）
- **Class B — 證據或方法：** 資料、樣本、模型、分析、數值、圖表與研究限制（重開受影響方法、結果、視覺、SM 與總結）
- **Class C — 中繼資料：** 作者、機構、資助、角色、聲明與連結（重開全部投稿產出物與中繼資料）
- **Class D — 表面層次：** 不改動科學意義的文法、標點、排版與局部清晰度（需局部語意差異與格式檢查）

跨方程式、功能變數、引文、XML 或中繼資料進行全域替換前，必先執行受保護脈絡檢查與變更後差異比對。

<a id="use-deterministic-audits-as-evidence-not-judgment"></a>
## 將確定性審查作為證據而非評判

受管流程在適用時執行隨附指令碼（所有相符項皆須在脈絡中判讀；指令碼通過絕不取代實質閱讀）：

- `scripts/manuscript_check.py`：統一單一入口體檢工具，依副檔名與 `--stage` 自動串跑散文、`.docx` OOXML、表格／圖說、LaTeX／BibTeX、狀態一致性與三件套檢核
- `scripts/audit_manuscript_state.py`：驗證狀態完整性、來源連結、問題對齊、維度覆蓋率與發布阻礙
- `scripts/audit_text_consistency.py`：擷取支援格式文本並掃描已鎖定字串、禁用異體詞與事實衝突
- `scripts/audit_prose_patterns.py`：檢報完全重複、句首／片語重複、陳腔濫調、非技術字詞過度使用、圖表關聯行內數值過載（`PROSE018`）、中文節奏／句首單調（`PROSE027`）、跨段讓步句首依賴（`PROSE023`）、空洞段尾（`PROSE024`）、三件套密度（`PROSE025`）與均勻段落群（`PROSE026`），不聲稱 AI 撰寫
- `scripts/audit_epistemic_diff.py`：比對改前改後文字，偵測未授權因果／情態強度漂移（`EPIST001`–`EPIST002`）、否定翻轉（`EPIST003`）與數字／引用／方向漂移（`EPIST004`）
- `scripts/audit_revision_coherence.py`：`compare` 列出需對照修改重讀的未改句子，另附少數樣式提示（`COHER001`–`COHER008`、`COHER010`–`COHER013`：指代對象消失、句間關係改變、舊數字殘留、定義遺失、項數不符、章節指向失效、順序變動、重複敘述、名稱更改不完全、標題或分段改變、表格內容改變、圖說／公式／文獻改變）；`outline` 抽出章節與段落骨架；中英文提供完整提示，其他語言僅提供不依賴語言的提示
- `scripts/audit_candidate_text.py`：依專案術語、禁用異體詞與散文設定檔掃描提議段落並記錄雜湊值
- `scripts/build_context_envelope.py`：抽取確定性架構脊椎與受限脈絡信封（含唯讀 `.paper/`、狀態與下游依賴鎖）
- `scripts/verify_delegate_numbers.py`：驗證 `strict_preservation` 或 `curated_salience` 數值溯源、正負號、省略對帳與 `Class B` 下游孤兒警示
- `scripts/run_scoped_manuscript_pass.py`：執行／驗證跨代理編修（`agy`、`codex`、`claude`、`command`、`envelope-only`）並提供雙通道 JSON 隔離
- `scripts/apply_verified_pass.py`：失敗關閉回寫器，將通過 `PASS*` 驗證的編修寫入 `.docx`（預設追蹤修訂）、`.tex` 或 `.md`
- `scripts/init_writing_ledger.py` 與 `scripts/audit_handoff.py`：選用之 `.writing/<stem>.ledger.json`／`<stem>.outline.md` 與範圍雜湊記錄（`COVERAGE_COMPLETE` ≠ 編輯認證）
- `scripts/audit_revision_triad.py`：核對 Clean Revision、Track-Change Final 與 Response Document 一致性（`working-draft` 或 `final`）
- `scripts/audit_docx_structure.py`：依精確 OOXML 標籤檢查修訂追蹤、修訂者、批註、父項回覆連結、功能變數與預留位置
- `scripts/audit_citations.py`：針對 `.docx` 與 `.md` 稿件執行正文引文與參考文獻雙向對帳（支援作者年份制與編號制）
- `scripts/audit_companion_limits.py`：檢查 Highlights（`<= 85` 字元）、Abstract 字數、圖說同步、`-$40K` 符號、CSV `available`/`NA`、子量表步長與 `COMP007`–`COMP010`
- `scripts/audit_figure_style.py`：檢查 Matplotlib 繪圖碼、PNG 寬度與匯出 PDF 向量字體，偵測圖內標題／圖例、字形陷阱、刻度碰撞、軸尺度漂移、圖內 `Note:` 與 `Panel A/B` 標籤（`FIG007`）、`< 11 pt` 微小文字（`FIG008`）、`.bar_label()` 柱頂雜訊（`FIG009`）與 `/Type3` 點陣 PDF 字體（`FIG010`）
- `scripts/run_regression_tests.py`：以隨附失敗案例驗證各審查指令碼

<a id="gate-the-exact-candidate-and-run-four-passes"></a>
## 交付前把關具體候選文字並執行四輪審查

最後一次措辭更動後凍結具體交付文本（切勿以舊草稿或無關歷史代檢），對照寫作契約、鎖定語意、相鄰段落、引文與文獻表、術語、禁用異體詞、重複與陳腔濫調（散文流暢／破折號／雙向引文核對參閱 [prose-and-citation-editing.md](references/prose-and-citation-editing.md)；實質章節、摘要、反駁或禁用詞稽核並參閱 [banned_words.md](references/banned_words.md)，一律視作脈絡診斷），在脈絡中解決或記錄作者核准之保留理由並記下雜湊值。於首次交付前依 [execution-and-acceptance.md](references/execution-and-acceptance.md) 記錄可讀性、圖說、版面、發表規範與編輯／回覆身分；過關後的任何編輯均使結果失效，且未檢具體文本前切勿回報 `academic-writing-skills-zh-tw` 已通過。

全篇或投稿文件包審查（或實質章節及其受影響相依項目）須完成四輪獨立審查：(1) **論點與結構**、(2) **證據與處理範圍**、(3) **學術寫作**（勿僅憑風格推斷 AI 生成）與 (4) **交付誠信**（含口語朗讀測試）；後續若修訂重大問題，須重跑受影響之上游與下游檢查。

<a id="end-every-check-with-a-functional-completeness-retrospective"></a>
## 每次檢查皆以功能完整性回顧作結

回報完成前須於約定範圍內逐項檢視：(1) 生命週期階段與產出物全數涵蓋；(2) 鎖定語意與權威來源受尊重；(3) 問題、方法、結果、解讀、限制與總結維持對齊；(4) 適用配接器與疊加層已執行且未泛化；(5) 上下游與隨附檔影響掃描完成；(6) 列出未知事項、不可得來源、豁免與阻礙；(7) 說明確定性／結構／視覺檢查及限制；(8) 受檢者為具體交付物本身；(9) 編輯後精確候選通過適用設定檔或已記保留理由；(10) 實質多產出物或投稿前工作皆已通過 [execution-and-acceptance.md](references/execution-and-acceptance.md) 的**十項防漏檢核清單**。明確標示 **已檢查**、**不適用**、**超出所要求的處理範圍** 或 **來源無法取得/未核實**；負空間測試、嚴重度與就緒標準見 [reviewer-red-team-and-release.md](references/reviewer-red-team-and-release.md)。

<a id="work-with-formatted-files-and-report-the-outcome"></a>
## 處理格式化檔案並回報成果

含資料表或圖表之交付須遵循 [figures-tables-and-supplements.md](references/figures-tables-and-supplements.md)、執行 `scripts/audit_companion_limits.py`（當交付包含 `.py`、`.png` 或 `.pdf` 圖表時並執行 `scripts/audit_figure_style.py`，`.svg`／`.docx` 則以對應格式工具檢查）並將渲染檢查納入 [execution-and-acceptance.md](references/execution-and-acceptance.md)（檔案操作與逐頁視覺驗證使用專屬文件／表格／簡報／PDF 技能；常見圖表、簡單流程圖與三線表從 `assets/figure_kit.py` 搭配 `assets/figure_specs/` 中最接近的領域檔開始；自訂 `(a)`/`(b)` 圖可採 `assets/publication_figure_template.py`，複雜分領域繪圖／表格、4 步混合概念／架構圖與簡報演講圖組請路由至 `technical-visual-explainer` 搭配 `diagram-design`；純局部文字編輯不觸發整套逐表審查）。報告開頭先陳述就緒狀態與阻礙，並列明變更與保留內容、Class A–D 對語意／證據／數值／引文／中繼資料之影響、已核查與未核實項目、未解豁免及回顧結果——證據僅支持部分審查時絕不稱已定稿。
