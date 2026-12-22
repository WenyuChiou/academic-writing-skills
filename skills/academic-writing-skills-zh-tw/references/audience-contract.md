# 讀者與閱讀預算契約

在決定開場角度、解釋深度、術語預算與圖表密度之前，先確立誰會閱讀此份產物。在選題、研究設計、寫作、製圖、審稿與簡報之間共用同一份讀者紀錄。

## 標準紀錄（選用 YAML／Frontmatter）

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

## 零負擔規則

- 單句或純文法編修不觸發。
- 若已有 Venue Profile，直接推斷並以一行說明，不重複提問。
- 僅當兩類合理讀者會導致實質不同的結構或寫法時，才提出一個精簡問題。
- 僅在專案已維護 `.research/` 或 `manuscript_state.json` 時寫入狀態檔。
- **硬性不變量：** 讀者設定只能調整順序、解釋深度與數值顯著性，絕不能改變事實、數字、引用支持、因果強度或已知限制。

## 六類讀者原型（預設值——期刊規範優先）

| 原型 | 開場切入 | 術語預算 | 數值顯著性與圖文分工 | 圖與圖說 | 主張與限制 |
|---|---|---|---|---|---|
| `desk_editor` | 前兩句說清問題與改變了什麼認識 | 摘要新術語 `<= 2`、縮寫 `<= 2` | 正文突出 1–2 個決定性數字，其餘交給表格／SM | Fig. 1 可獨立看懂主結論 | 一句主張加適用範圍；核心限制留在顯眼處 |
| `specialist_reviewer` | 直接點出最接近的前人研究與邊界差異 | 可使用精確領域術語 | 效應量、信賴區間、`n` 與基準齊全；完整矩陣放表格／SM | 標明 `n`、誤差線含義與檢定方法 | 正面回應最強替代解釋與排除證據 |
| `cross_field` | 先講具體現象或決策，再引出方法名稱 | 每段新概念 `<= 1`；日常雙關詞（`local`、`agent`、`calibration`）首次使用先消歧 | 每個關鍵數字配比較基準 | 解釋編碼方式與「高」代表什麼 | 明確區分模型產出與現實觀測 |
| `grant_panel` | 首頁開頭涵蓋問題、缺口、可檢驗目標與為何是現在（NSTC / NSFC / NSF / NIH） | 非本專業委員能讀懂首頁 | 突出可行性數字：初步資料、樣本、時程 | 一張總覽圖串接目標 → 方法 → 產出 | 主張寫成可證偽目標；風險配替代方案 |
| `thesis_committee` | 說明研究問題與各章節之間的銜接 | 保留完整正式定義 | 保留推導與完整敏感度細節 | 圖說完整連結正文與附錄 | 逐問明確作答並交代邊界條件 |
| `policy_practitioner` | 開頭直指具體決策與可執行權衡 | 日常語言加精簡術語表 | 將指標換算成人數、金額或頻率 | 圖上直接標註決策門檻 | 明確寫出建議**不**適用的情境 |

## 計畫書補助機構對應（輕量說明）

針對計畫書（`grant_panel`），可將 `audience-contract.md` 與簡短補助機構對應（章節頁數上限、重要性與可行性權重、初步成果期待，適用 NSTC、NSFC、NSF 或 NIH）並用。切勿捏造機構規定或預算表單；請直接核實當期徵件說明。

## 跨技能銜接

- `gap-to-topic` 記錄需要說服誰（`primary`、`decision`）。
- `research-design-helper` 記錄該讀者要求的證據。
- `academic-writing-skills` 與 `technical-visual-explainer` 直接讀取 `audience` 而不重複詢問。
- `paper-review` 在備忘錄表頭輸出 `READER:` 並據此校準審查。
- `research-talk-coach` 僅在演講聽眾與稿件讀者不同時進行改寫。
