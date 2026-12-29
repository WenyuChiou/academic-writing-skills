<a id="exemplar-style-calibration"></a>
# 範本論文風格校準

運用 3–5 篇近期可比較的論文校準符合發表園地慣例的結構、節奏、語氣與術語引導，但絕不複製文字、匯入外部事實或凌駕官方期刊規範。

<a id="purpose-and-precedence"></a>
## 目的與優先順序

範本風格設定檔是可重複使用的純中繼資料結構參考，存放於稿件專案旁的 `.research/exemplar_style_profile.yml`。切勿將專案專屬設定檔存入可重複使用的核心技能目錄內。

依 [overlay-contract.md](overlay-contract.md) 的優先順序，範本規律屬於嚴格從屬的參考證據：

| 優先序 | 來源 | 效力 |
|---|---|---|
| 1–3 | 研究誠信／倫理、已驗證專案事實、使用者明確指示 | 具拘束力；範本絕不得更動 |
| 4 | 官方發表園地指南與報告準則 | 在格式、篇幅、章節與參考文獻上優先於範本 |
| 5 | 研究設計檢核 | 決定必要的方法、驗證與不確定性報告 |
| 6 | 領域慣例 | 共用基準規範（[field-writing-profiles.md](field-writing-profiles.md)） |
| 7 | 範本風格設定檔（`exemplar_style_profile.yml`），與審稿人偏好並列 | 結構、節奏、語氣與術語引導的參考校準 |

若範本論文與現行官方發表園地指南不一致（例如舊版排版或已停用的引用格式），應遵循官方指南，並以已檢核網址與日期記錄 `overrides_exemplars: true`。

<a id="anti-contamination-guardrails"></a>
## 防污染護欄

僅擷取**可觀察的結構與修辭特徵**：章節順序、標題風格、引言步驟數、段落字數區間、句長節奏、引用密度筆記、語氣與謹慎措辭立場、圖表圖說慣例，以及預設已知與首次引導術語。

- **切勿複製散文或具辨識度的措辭：** 將範本中顯著的慣用語、定位子句或標誌性句式列入 `forbidden_copy_terms`，避免草稿照抄或變相仿寫。
- **切勿匯入範本事實：** 除非已針對本研究獨立核實，否則不得沿用範本論文的主張、資料集、樣本數、門檻值、參數、數值結果或文獻引用。
- **切勿儲存原始散文摘錄：** `exemplar_style_profile.yml` 僅保留中繼資料與精簡結構／數值區間，不存入複製段落、摘要或完整原句。
- **切勿對統計平均過度擬合：** 將區間（如 `paragraph_words_range`）視為診斷參考範圍，而非扭曲清晰度、證據順序或作者語氣的硬性目標。

<a id="two-input-paths"></a>
## 兩條輸入路徑

<a id="path-1-user-supplied-exemplars"></a>
### 路徑一：使用者提供的範本

請使用者提供 3–5 篇近期論文（PDF、DOCX、Markdown 或直接連結，`discovery_mode: user_supplied`）。擷取風格筆記前，先核實可讀取的內容範圍：

- 可取得全文：標記 `access: user_supplied`（或 `full_text_oa`）。
- 僅有部分內文（例如只有引言與方法）：標記 `access: partial` 並註明實際檢視的章節。
- 僅有摘要：標記 `access: abstract_only`；**切勿**宣稱已從摘要擷取章節順序、段落節奏、語氣、圖說慣例或正文術語引導方式。

若使用者僅提供 1–2 篇，保留該等論文並主動詢問是否透過路徑二補足至 3–5 篇（`discovery_mode: mixed`）。

<a id="path-2-proactive-open-access-discovery"></a>
### 路徑二：主動檢索公開取用論文

當使用者未提供範本或少於 3 篇時，運用對話中可用的學術檢索工具或技能主動檢索公開來源——例如 OpenAlex、arXiv、Europe PMC、PubMed、bioRxiv/medRxiv、Semantic Scholar 或一般網頁檢索（`discovery_mode: proactive_oa_search`）。

- **存取誠信：** 絕不繞過付費牆、CAPTCHA、登入關卡或反爬蟲機制。若論文為非公開取用且僅能讀取公開摘要，應誠實標記 `access: abstract_only`，切勿據此推測正文風格。
- **選取優先順序：** (1) 相同 `target_venue` 與 `article_type`，(2) 近 3–5 年內發表，(3) 研究設計相符，(4) 具公開全文（`access: full_text_oa`）。
- **鎖定前請確認：** 先列出 3–5 篇候選論文的期刊、年份、存取層級、`venue_match` 與一句選入理由，讓使用者確認、刪減或替換後再設為 `status: confirmed`。若使用者明確要求立即起草而不等待確認，則暫標為 `status: inferred_unconfirmed`，並在稿件外筆記註明為臨時參考。
- **無同刊公開全文時的誠實退路：** 擴及相近的公開取用發表園地並在該筆標記 `venue_match: adjacent`；同時搭配官方發表園地指南（若可取得）與 [field-writing-profiles.md](field-writing-profiles.md) 的對應章節，明確說明哪些期刊規範尚未核實。

<a id="reusable-profile-schema"></a>
## 可重複使用設定檔結構

將專案設定檔存於 `.research/exemplar_style_profile.yml`，僅包含中繼資料與精簡結構／數值區間：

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

保持 `style_bands` 精簡且不含原始散文摘錄。`forbidden_copy_terms` 用於記錄不得在草稿中照字重現的範本特色片語、標題或定位句式。

<a id="cross-checking-audience-and-envelope-wiring"></a>
## 與受眾契約核對及信封串接

- **受眾對齊：** 將 `style_bands.assumed_terms` 與 `style_bands.onboarded_terms` 對照 [audience-contract.md](audience-contract.md) 的 `knows` 與 `does_not_know`。即使範本因同領域讀者而未解釋某術語，只要本專案的 `does_not_know` 有列出，仍須在首次使用處解釋——作者宣告的受眾紀錄具優先權。
- **專案狀態參照：** 在 `manuscript_state.json` 中透過 `"exemplar_style_profile": ".research/exemplar_style_profile.yml"` 填入相對 POSIX 路徑（依狀態檔所在目錄安全解析；狀態內拒絕符號連結、路徑穿越與絕對路徑）。
- **受限脈絡信封：** 對 `scripts/build_context_envelope.py` 傳入 `--exemplar-profile <path>`（或由 `state["exemplar_style_profile"]` 讀取）。指令碼不需新增第三方套件即可安全驗證檔案，並將精簡的 `EXEMPLAR STYLE:` 摘要行（目標發表園地、`status`、`venue_guide_checked`、精簡 `style_bands`、若有 `abstract_only` 則附計數警示，以及僅含數量的 `forbidden_copy_terms`）與 `audience.does_not_know` 引導提醒注入信封表頭與 `envelope_inputs_sha256`。
- **審查銜接：** 在 `paper-review` 中提供設定檔時，須驗證稿件遵守官方發表園地優先於範本的順序、於首次使用處引導 `does_not_know` 術語，並避免照抄範本措辭。
