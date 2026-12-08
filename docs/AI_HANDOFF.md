# YoLab 工單與品檢｜AI 交接

2026-12-08（Asia/Taipei）· Codex 實作，Claude Code 獨立驗收。M0 文件待確認，M1–M4 未開始。

## 目標與版本

讓中小工廠以一張工單串起資料檢查、派工、人工與 AOI 抽檢、良率及交期追溯。完整設計見 [M0 計畫](PLAN.md)。

- 本機 main。計畫提交 `caa377c172f10a864d3dca7e34e87c742a1f39c6`。
- M0 最後提交以本機 Git 標籤 `m0-plan` 固定，訊息為 `docs: record M0 evidence and review instructions`，含本交接文件。執行 `git rev-parse 'refs/tags/m0-plan^{commit}'` 取得完整 SHA，後續開發不移動標籤。
- M0 只交付兩份 Markdown。未建立 GitHub repo、設定 remote、push、部署、安裝工具或更動 Windows 功能。

## 開工依據與逐項回覆

已讀 D:/case/AGENTS.md、Grok Bot/agent-guidance/WORKFLOW.md，以及 D:/case/GITHUB DOCS 內 2026-12-08 的「GitHub競爭力缺口與新作品建議」、「GitHub作品更新與驗證」和工單品檢驗收提示詞。依當次新作品需求，維持 M0–M4 分界。

`(Get-ChildItem 'D:/case/GITHUB DOCS' -Filter 'yolab-workorder-驗收-M*.md' -File | Measure-Object).Count` 回傳 0。尚無驗收報告，無必須修正項目可回覆。每次重新開工或收到修正指示先讀最新一份，依原編號記錄問題、修正 commit 與重跑結果，或異議與理由。

GitHub 連接器唯讀查詢 get_repo(Yakitori197/yolab-workorder) 回 404，list_repositories(owner=Yakitori197, page_size=100) 可見 28 個不同名稱，未見同名。無法排除連接器無權查看的私有項目。建立遠端前須再查並另獲授權。

### 既有作品的依據

在 D:/case 對下列目錄執行 `git -C $p rev-parse --show-toplevel --short HEAD`、`git -C $p status --short`、`git -C $p ls-files`。沙箱內 Git 初次回 Permission denied，經授權重跑成功，各工作目錄狀態均無輸出。下列為唯讀參考，尚未移植。

| 作品與版本 | 參考位置與採用方向 |
| --- | --- |
| CCD_System 5ed034a | core/decision.py 的 Judgment 已有判定語意。只收 OK/NG，以模擬端補工單、輪次、事件及瑕疵碼，不從自由文字推斷瑕疵。 |
| yolab-excel-auditor 60fa85c | src/core/rules/ 的 completeness、consistency、formula、integrity 等分組。保留規則碼和定位思路，後端依工單契約重驗。 |
| yolab-sales-dashboard 0f1cdd5 | src/core/aggregate.ts 的篩選、KPI 與時間桶分工，src/styles/index.css 的灰綠底與數字字體。工廠指標由後端統一計算。 |
| yolab-quote 048dec1 | pyproject.toml 的 Hatchling wheel 設定。 |
| yolab-web-watch 12b7a14 | pyproject.toml 與 .github/workflows/ci.yml 的雙 lock、雜湊安裝及兩份 pip-audit。 |

## 待確認決策

1. 同源 session、租戶條件加強制 RLS，背景工作使用 PostgreSQL 租約。M1 要驗證連線池重用及權限失效。
2. 單站、單一當前作業員、分輪抽檢。主管派工，品檢員或管理者結案，AOI 只記錄。當輪有 NG 必須退回。
3. 良率按檢測次數含重檢、排除重送。準時率按已到期工單含逾期未完。計畫附 2/3 與 1/2 算例。
4. 覆蓋率提案為前後端各自行 90%、分支 80%。M0 無測試與既有門檻變更。

## 驗證與重跑

M0 只需 PowerShell、Git 和可讀取本機 repo 的權限。無需 Python、Node、PostgreSQL、Docker 或連線憑證。

實跑摘要：在 D:/case 執行 `Test-Path yolab-workorder` 為 False。建立新目錄後 `git init -b main` 成功，`git status --short --branch` 顯示 No commits yet on main。計畫提交前 `git diff --cached --check` 成功，Git 提醒日後工作副本可能轉 CRLF。提交後 `git show --check HEAD` 無空白錯誤，`git ls-files` 當時只有 docs/PLAN.md，`git remote -v` 和 `git status --porcelain` 均無輸出。下列標題檢查列出七個二級章節。

驗收可直接在原始目錄唯讀執行。若使用乾淨副本，將第一行換成副本路徑，remote 以原始目錄為準。

```powershell
Set-Location 'D:/case/yolab-workorder'
git rev-parse --show-toplevel
git rev-parse 'refs/tags/m0-plan^{commit}'
git log -2 --format="%h %s" m0-plan
git log --check --oneline m0-plan
git ls-tree -r --name-only m0-plan
git remote -v
git status --porcelain
Select-String -Path docs/PLAN.md -Pattern '^## '
Get-Content -Encoding UTF8 docs/PLAN.md,docs/AI_HANDOFF.md
```

驗收預期為兩筆提交，標籤樹只有 docs/PLAN.md 和 docs/AI_HANDOFF.md。人工比對需求、角色矩陣、資料關聯、狀態轉移、畫面和里程碑。M0 無可破壞的權限實作，測試有效性實驗自 M1 起進行。

## 未驗證、環境與下一步

- 未跑應用、安裝、lint、型別、測試、coverage、build、audit、遷移、E2E、備份演練或 CI。無實際畫面。舊專案 CI 結果不能作為本案證據。
- 依使用者提供的環境限制，本機 Docker 引擎不可用，本次未重新測試。Compose、PostgreSQL 容器、Docker 映像與離線 smoke 預計僅在 CI 驗證，目前皆未驗證。未來須記錄對應 SHA、run 與 job 結果。
- M1 先盤點 D 槽 PostgreSQL，預計以 loopback 連線獨立開發庫與可拋棄測試庫，分開遷移及應用身分。實際埠、資料庫名稱、環境變數與重跑命令待 M1 確認。不使用 SQLite 代替隔離測試。所有新增工具放 D 槽，使用 python -m pyright 與 python -m 套件。
- 先交 Claude Code 驗收 M0，等待使用者確認繼續。若有必修，先回覆與修正。建立 GitHub repo、push、雲端部署各須事前授權，CI 不含部署。
