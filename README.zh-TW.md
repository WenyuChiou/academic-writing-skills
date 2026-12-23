# Academic Writing Skills

[![plugin version](https://img.shields.io/badge/plugin-v2.7.0-blue.svg)](./CHANGELOG.md)
[![license](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)

[English](./README.md) | 繁體中文 | [简体中文](./README.zh-CN.md) · 本專案是 [ai-research-skills](https://github.com/WenyuChiou/ai-research-skills) 的一部分。

**把論文寫得更有說服力，且每個結論都鎖定真實證據——同時保護您原本的數據與 Word 排版不被誤改。**

- **證據鎖定、絕不編造：** 嚴格區分實證結果、文獻推論與作者鎖定術語；絕不捏造引文或數值。
- **為真實投稿流程打造：** 單一指令跑完整 `.docx`／`.tex`／`.md` 體檢（`manuscript_check.py`）、正文與文末參考文獻雙向對帳（`audit_citations.py`）及失敗即擋下的 Word 追蹤修訂回寫。
- **30 秒立即上手：** 單段修改零設定檔即可開始；全篇或修回階段啟用四輪審稿與跨檔同步。

支援 **Claude Code**、**Codex**、**Cursor**、**Antigravity**、**OpenCode**、**Hermes Agent**、**OpenClaw**、**Meta Muse**、**Factory Droid** 及其他 **Agent Skills** 客戶端（網頁版 **ChatGPT / Claude.ai** 亦可直接上傳 `SKILL.md`；可用工具依 host 而定）。

![學術寫作流程：以證據為基礎（Ground）、發展論證（Develop）、撰稿（Draft）、審閱（Review）、修訂（Revise），將證據連結至手稿，並回到論證與撰稿階段反覆修訂。](./docs/images/workflow-cover.png)

## 修改前與修改後對照

以下以**繁體中文合成教學案例**（以大型語言模型輔助分析社區防洪調適問卷並投稿水資源期刊）展示實際差別：

### 段落改寫對照（典型不好的 AI 中文段落 → 修訂後學術段落）

**修改前（常見 AI 八股腔、未解術語與過度推論）：**

> 在當今快速演進的氣候韌性與智慧防洪領域中，大型語言模型扮演著至關重要的核心角色——不僅深入剖析了家戶投保決策的複雜脈絡，更為流域治理帶來顛覆性的契機。此外，過去從未有任何水文研究探討過零樣本隨機角色提示條件化。超越傳統問卷調查的限制，本研究模擬代理人達成了 0.04 的極低誤差，這突顯了人工智慧的重要性；綜上所述，模擬受試者已準確複製人類真實調適行為，足以全面取代昂貴的長期田野追蹤調查。

**修改後（經 `academic-writing-skills-zh-tw` ＋ `paper-review-zh-tw` 修訂後）：**

> 雖然多波次家戶問卷能追蹤大型風災後的洪災投保行為變化，但在快速變遷的流域社區反覆施測仍具高昂成本。既有的行為水文代理人模型可透過問卷迴歸連結家戶屬性與投保趨勢，但受限於預先設定的迴歸函式；另一路徑則是導入零樣本大型語言模型（LLM——無須重新訓練模型權重、僅依去識別化家戶背景生成問卷評分的文字模型）。本研究以兩波風災問卷（*N* = 840）檢驗在地端模型於「增補前期經歷提示條件」下的表現（此條件亦同步拉長輸入提示長度）。在此提示條件下，第 2 波群體平均推估誤差為 0.04（0–1 比例尺度），但家戶個體跨波變化的平均絕對誤差仍劣於假設相鄰波次不變的「零變化基準規則」，顯示現階段僅可作為輔助探索工具，尚不足以取代實體抽樣調查。

- **使用前後的核心差別：**（1）清除「在當今快速演進…扮演至關重要角色…綜上所述」等空洞 AI 腔與冗贅破折號；（2）起草前先輸出藍圖待確認，維持水資源領域口吻並在首次提及「零樣本 LLM」與「零變化基準規則」時立即白話說明；（3）以既有迴歸代理人先例取代缺乏依據的「從未有任何研究」，同時完整交代提示變長的複合條件限制；（4）精準區隔群體均值趨勢與個體軌跡誤差。完整草稿前藍圖見[完整使用指南](./docs/USER_GUIDE.zh-TW.md#before-and-after-walkthrough)。

### 六組代表性科學圖表修改前後範例

| 修改前（Before） | 修改後（After） |
|---|---|
| **1. 多子圖：** 圖內主標題與 Note、泛用 `Panel A`/`B`、內置圖例與數值雜訊<br>![多子圖修改前](./docs/images/examples/ex1_multipanel_before_zh-TW.png) | **1. 多子圖 `(a)` / `(b)`＋組別標籤：** 開放式 L 型座標軸、半透明誤差帶、大字級無小字、去標題與 Note、圖外圖例<br>![多子圖修改後](./docs/images/examples/ex1_multipanel_after_zh-TW.png) |
| **2. 誤差門檻圖：** 柱頂撞誤差線與 `0.08`/`0.10` 刻度重疊<br>![誤差門檻圖修改前](./docs/images/examples/ex2_threshold_before_zh-TW.png) | **2. 誤差門檻圖：** `0.08` 專屬門檻刻度與座標軸註記<br>![誤差門檻圖修改後](./docs/images/examples/ex2_threshold_after_zh-TW.png) |
| **3. >10 個分組情境：** 擁擠 15 條長條圖與 `$-40K` 筆誤<br>![分布摘要修改前](./docs/images/examples/ex3_distribution_before_zh-TW.png) | **3. >10 個已分組情境：** 逐一畫出每個情境並標示中位數，採 `-$40K`<br>![分布摘要修改後](./docs/images/examples/ex3_distribution_after_zh-TW.png) |
| **4. 資料表：** 滿版直框線、`$-40K`、缺 `N` 與區間範圍<br>![三線表修改前](./docs/images/examples/ex4_table_before_zh-TW.png) | **4. 表 1.（三線表／APA）：** 跨欄表頭、最佳指標粗體、`^a` 註腳與精簡資料表註<br>![三線表修改後](./docs/images/examples/ex4_table_after_zh-TW.png) |
| **5. 方法流程圖：** 塞進所有元件、灰色粗體小字、箭頭交錯<br>![流程圖修改前](./docs/images/examples/ex5_diagram_before_zh-TW.png) | **5. 方法流程圖：** 只留關鍵步驟、上下對照原方法與本研究、只塗色新的一步<br>![流程圖修改後](./docs/images/examples/ex5_diagram_after_zh-TW.png) |
| **6. 印出大小：** 10 吋畫布縮進單欄，字小到難讀<br>![印出大小修改前](./docs/images/examples/ex6_printsize_before_zh-TW.png) | **6. 印出大小：** 直接以欄寬繪圖，字級與圖說相當<br>![印出大小修改後](./docs/images/examples/ex6_printsize_after_zh-TW.png) |

**用公版做自己的圖：** 從 [figure_specs](./skills/academic-writing-skills/assets/figure_specs/) 複製 `general.json`（通用）、`cs.json`（電腦科學）或 `water.json`（水資源），換掉標籤與資料（範例數字是虛構的），再執行：

```bash
python skills/academic-writing-skills/assets/figure_kit.py my_figures.json --out figures
```

同步支援 **LaTeX**（`.tex`／`.bib`、`booktabs` 與 Type 42 向量 `.pdf` 圖檔）、**Word**（`.docx` 三線表與追蹤修訂）、**Markdown**、內建 `(a)`/`(b)` 簡易繪圖範本，並可將複雜分領域圖表與 4 步混合架構圖路由至 [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer)（參考 [PaperDraw](https://github.com/xzx34/PaperDraw)、[figures4papers](https://github.com/ChenLiu-1996/figures4papers) 與 [SciencePlots](https://github.com/garrettj403/SciencePlots)）。

## 可以協助什麼

一個 plugin 提供兩種功能與三語入口（寫作 skill 會依請求自動載入對應章節指南）：

| 功能 | English | 繁體中文 | 简体中文 |
|---|---|---|---|
| 規劃、撰寫與修改 | [academic-writing-skills](./skills/academic-writing-skills/SKILL.md) | [academic-writing-skills-zh-tw](./skills/academic-writing-skills-zh-tw/SKILL.md) | [academic-writing-skills-zh-cn](./skills/academic-writing-skills-zh-cn/SKILL.md) |
| 審查，預設不修改檔案 | [paper-review](./skills/paper-review/SKILL.md) | [paper-review-zh-tw](./skills/paper-review-zh-tw/SKILL.md) | [paper-review-zh-cn](./skills/paper-review-zh-cn/SKILL.md) |

- **研究定位與大綱 → 規劃與撰寫 → 檢查與修改：** 先從架構發想釐清論證與證據再檢查實際文字；章節審查確認各段推理連貫，整篇審查則從頭到尾進行四輪（論證與結構、證據與主張範圍、學術表達、交付完整性），同時由上而下與由下而上核對問題與結論。
- **多次修改仍保持一致：** 潤飾某一章、更改名稱或更換數字後，會列出其他地方還要改什麼，並帶到下一次要求。
- **先定大綱，再逐段展開：** 先同意每段一行的重點，選定段內順序，再動筆。結果依序寫：目的 → 圖怎麼看（只在第一次）→ 主要發現 → 數字 → 意義 → 回答了哪個問題。
- **依任務範圍彈性縮放：** 單句文法修改不會啟動所有階段或要求新增管理檔案；跨檔案修訂則自動回查摘要、圖說、文獻與補充資料。
- **共用詞彙紀錄貫穿全程：** 持續沿用已確認定義與固定用詞，新提議的名稱須與作者已確認的選擇分開。*（同一任務擇一語言入口即可，細節與安裝搭配見[完整使用指南](./docs/USER_GUIDE.zh-TW.md)。）*

## 安裝與快速上手

想先試跑再決定？直接開 **[3 分鐘體驗範例](./examples/quickstart/README.md)**，或依您的 AI 工具選擇安裝方式：

| AI 工具 | 安裝方式 | 支援能力 |
|---|---|---|
| **Claude Code** | `claude plugin marketplace add WenyuChiou/ai-research-skills`<br>`claude plugin install academic-writing-skills@ai-research-skills --scope user`<br>*（更新：`claude plugin update academic-writing-skills@ai-research-skills`）* | 完整技能＋Python 腳本＋`.docx` 追蹤修訂 |
| **Antigravity / OpenClaw (Clawdbot) / Cursor / Meta Muse Code** | clone 到 `~/.agents/skills/academic-writing-skills`，執行：<br>`python scripts/install_flat_host_shims.py --dest ~/.agents/skills --include-locales`<br>*（OpenClaw 亦掃描 `~/.openclaw/skills/`）* | 完整技能＋Python 腳本＋`.docx` 追蹤修訂 |
| **Factory Droid / Codex / OpenCode / Hermes Agent** | 將 `skills/` 下選定的資料夾（連同 `references/`、`scripts/` 與 `assets/`）複製至 `~/.factory/skills/`（或 `.factory/skills/`）、`.agents/skills/`、`.opencode/skills/` 或 `~/.hermes/skills/` | 完整技能＋腳本（依 host 是否提供 shell 而定） |
| **ChatGPT / Claude.ai / Meta Muse App（免裝 CLI）** | 上傳或貼上 `skills/academic-writing-skills-zh-tw/SKILL.md`（或英文版）與草稿／審稿意見 | 純規則引導與檢查（不含本機 Python 腳本） |

*以下指令以本 repo 的 clone 為工作目錄。若以 plugin 安裝，直接說「幫 my_paper.docx 跑稿件檢查」即可。*

- **一鍵整篇體檢指令（`.docx` / `.tex` / `.md`）：**
  ```bash
  python skills/academic-writing-skills/scripts/manuscript_check.py my_paper.docx --stage draft
  ```
- **列出修改後該重讀的句子，或列出全文骨架：**
  ```bash
  python skills/academic-writing-skills/scripts/audit_revision_coherence.py compare before.docx after.docx
  python skills/academic-writing-skills/scripts/audit_revision_coherence.py outline my_paper.docx
  ```

本來源樹已內含繁／簡中文入口；若需設定實驗室規範，可參考範本 [examples/lab-overlay-template.md](./examples/lab-overlay-template.md)。

## 直接試用

附上目前要處理的文字與來源，用一般文字指定 skill 名稱即可。

### 研究定位與大綱

```text
請使用 academic-writing-skills-zh-tw skill，釐清這篇論文的研究定位並建立 extended outline。
確認研究缺口、問題、證據，以及每段的功能。
暫時不要撰寫正文。
```

### 修改一個段落

```text
請使用 academic-writing-skills-zh-tw skill，只修改這個段落。
需要時參照提供的引言／大綱，保留研究目標、比較關係與適用範圍。
保留清楚的作者原句及已確立的專業用詞。
檢查實際修改後的意思與連貫性；缺少的證據請指出。
```

### 審查整篇論文

```text
請使用 paper-review-zh-tw skill，對正文與補充資料進行四輪審查：
論證與結構、證據與主張範圍、學術表達、交付完整性。
定位各項問題，說明依據及影響，先不要修改檔案。
```

<details>
<summary>更多範例：逐段撰寫與對齊 reviewer response</summary>

### 規劃與逐段撰寫

```text
請使用 academic-writing-skills-zh-tw skill，先規劃這一節，再逐段撰寫。
每段寫之前，先說明重點、證據、推論界線，以及與前後文的關係。
寫完後，複查意思、術語與連貫性。
```

### 對齊 reviewer response

```text
請使用 academic-writing-skills-zh-tw skill，將 response 與最新正文及補充資料對齊。
保留作者已寫好且正確的句子，指出未達成的承諾與無法核實的交叉引用。
只有相關檔案確實支持時，才能說某項修改已完成。
```

</details>

## 常見問題（FAQ）

- **套用這個 skill 能降低 Turnitin 或 AI 偵測率嗎？** **不能，也不以此為目標。** 本工具專門消除空洞 AI 八股詞並把關論證、引用與數值正確性；然而由 LLM 改寫後的流暢學術段落，在神經網路或網頁 AI 偵測器上仍可能出現高 AI 分數。
- **會不會亂編文獻或直接蓋掉我的 Word 原稿？** **不會。** 缺少證據時會明確標示為未核實；若使用安全回寫工具（`scripts/apply_verified_pass.py`），必須先通過 `PASS*` 驗證與 SHA-256 比對，預設只輸出新檔 `<stem>.revised.docx` 並保留 Word 追蹤修訂。
- **支援中文論文、非 IMRAD 領域，或只想改一小段嗎？** **都支援。** 內含繁／簡中文入口與中文散文診斷（`PROSE021`/`PROSE022`）、8 種研究設計配接器；只改一兩段時全程零設定檔。

## 適用界線與進一步說明

審查模組依研究內容選用，包含方程式、psychometrics／SEM、AI／LLM、水資源與洪水模型。這些 skills 協助來源核對及作者判斷，不取代它們。

- [完整使用指南](./docs/USER_GUIDE.zh-TW.md)：輸入資料、Prompt 標頭、審查階段與模組指南。
- [圖表實例](./skills/academic-writing-skills-zh-tw/references/figures-tables-and-supplements.md)：圖、caption、表格與補充資料。
- [期刊與引用準則](./skills/academic-writing-skills-zh-tw/references/overlay-contract.md)。
- [版本紀錄](./CHANGELOG.md)。

## 授權

[MIT](./LICENSE)
