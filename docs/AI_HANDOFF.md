# YoLab 工單與品檢｜AI 交接

2026-12-10（Asia/Taipei）· Codex 實作，Claude Code 獨立驗收。M3 修訂抽驗通過，M4 接案 Demo 待驗收。最新啟動方式與重跑指令見 README 及文末「M4 Demo 交接」。

## 目標與版本

讓中小工廠以一張工單串起資料檢查、派工、人工與 AOI 抽檢、良率及交期追溯。完整設計見 [M0 計畫](PLAN.md)。

- 本機 main。計畫提交 `caa377c172f10a864d3dca7e34e87c742a1f39c6`。
- M0 初驗最後提交以本機 Git 標籤 `m0-plan` 固定，訊息為 `docs: record M0 evidence and review instructions`，含本交接文件。執行 `git rev-parse 'refs/tags/m0-plan^{commit}'` 取得完整 SHA，後續開發不移動標籤。
- M0 只交付兩份 Markdown。未建立 GitHub repo、設定 remote、push、部署、安裝工具或更動 Windows 功能。

## 初驗前開工依據（歷史紀錄）

已讀 D:/case/AGENTS.md、Grok Bot/agent-guidance/WORKFLOW.md，以及 D:/case/GITHUB DOCS 內 2026-12-08 的「GitHub競爭力缺口與新作品建議」、「GitHub作品更新與驗證」和工單品檢驗收提示詞。依當次新作品需求，維持 M0–M4 分界。

`(Get-ChildItem 'D:/case/GITHUB DOCS' -Filter 'yolab-workorder-驗收-M*.md' -File | Measure-Object).Count` 回傳 0。初次提交時尚無驗收報告，無必須修正項目可回覆。每次重新開工或收到修正指示先讀最新一份，依原編號記錄問題、修正 commit 與重跑結果，或異議與理由。

GitHub 連接器唯讀查詢 get_repo(Yakitori197/yolab-workorder) 回 404，list_repositories(owner=Yakitori197, page_size=100) 可見 28 個不同名稱，未見同名。無法排除連接器無權查看的私有項目。後續決議見文末 U1。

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
3. 良率按檢測次數含重檢、排除重送。準時率按期間內交期已到或提前完成計算，排除取消單。修訂後兩個算例皆為 2/3。
4. 覆蓋率提案為前後端各自行 90%、分支 80%。M0 無測試與既有門檻變更。

## 初驗版本驗證與重跑（m0-plan）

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
git show m0-plan:docs/PLAN.md | Select-String '^## '
git show m0-plan:docs/AI_HANDOFF.md
```

驗收預期為兩筆提交，標籤樹只有 docs/PLAN.md 和 docs/AI_HANDOFF.md。人工比對需求、角色矩陣、資料關聯、狀態轉移、畫面和里程碑。M0 無可破壞的權限實作，測試有效性實驗自 M1 起進行。

## 未驗證、環境與下一步

- 未跑應用、安裝、lint、型別、測試、coverage、build、audit、遷移、E2E、備份演練或 CI。無實際畫面。舊專案 CI 結果不能作為本案證據。
- 依使用者提供的環境限制，本機 Docker 引擎不可用，本次未重新測試。Compose、PostgreSQL 容器、Docker 映像與離線 smoke 預計僅在 CI 驗證，目前皆未驗證。未來須記錄對應 SHA、run 與 job 結果。
- M1 先盤點 D 槽 PostgreSQL，預計以 loopback 連線獨立開發庫與可拋棄測試庫，分開遷移及應用身分。實際埠、資料庫名稱、環境變數與重跑命令待 M1 確認。不使用 SQLite 代替隔離測試。所有新增工具放 D 槽，使用 python -m pyright 與 python -m 套件。
- 建立 GitHub repo、push、雲端部署各須事前授權，CI 不含部署。

## M0 驗收回覆（2026-12-08）

Claude Code 報告 `D:/case/GITHUB DOCS/yolab-workorder-驗收-M0-2026-12-08.md` 驗收的是 m0-plan（0c86863），結論通過，必須修正 0 項。下列九項均採納，規格修訂提交為 `99c5b6aebc3e3d3d3959601ea479d10cacb832f7`。本輪最後提交以本機標籤 `m0-review-1` 定位。以下只記錄設計決議，實作和測試留在對應里程碑。

| 編號 | 決議與 PLAN.md 核對位置 | 提交 |
| --- | --- | --- |
| S1 | 採納。匯入與報表按 due_at 選期間，納入提前完成，四張單算例為 2/3。 | 99c5b6a |
| S2 | 採納。權限矩陣與工單契約限定管理者、主管從待開工或退回取消，必填原因、留歷程和稽核。排除範圍已由 N1 限定為準時率。 | 99c5b6a |
| S3 | 採納。匯入嚴格驗 UTF-8，CSV_INVALID_ENCODING 提示改存，M3 測 cp950，M4 寫雙語限制。 | 99c5b6a |
| S4 | 採納。權限矩陣允許品檢員查本人曾人工品檢的工單，歷史讀取不增加寫入權。 | 99c5b6a |
| S5 | 採納方案 b。api_keys 正常輪替保留上一把 10 分鐘，緊急撤銷立即停整組。M4 在 SECURITY.md 揭露共用設備限制。 | 99c5b6a |
| S6 | 採納。跨階段品質要求指定 M1 第一筆加入 .gitattributes，CI 檢查 shell 檔 CR。M0 保持純文件。 | 99c5b6a |
| S7 | 採納。工單契約以接收時間加可設定容差為上限，M2 測 119、120、121 秒。 | 99c5b6a |
| S8 | 採納。架構規定獨立管理埠及專用 token，M1 測公開埠 404、管理埠 401／200。 | 99c5b6a |
| S9 | 採納。登入與隔離補 CLI、密碼長度與常見值檢查、一次性密碼、強制改密碼、自助更改與撤銷。 | 99c5b6a |

### 未驗證事項追蹤

- U1 已結案。依 15:10 更新的報告，公開名稱查無結果，無須確認私有 repo。建立遠端及 push 仍須另獲授權。
- U2：本輪只盤點環境。PATH、PostgreSQL 服務、安裝登錄項及 TCP 5432 監聽均無結果。下列 rg 重跑排除拒絕讀取的系統目錄後 exit 0，只找到另一專案 drawing-change-tracker 的 backend/.venv 內 pgserver 隨附的四個執行檔。未執行或借用該環境，無本案已驗證連線。最新報告記錄已授權在 M1 開工時安裝 PostgreSQL 17，預定將官方 Windows binaries 放在 D:/tools/pgsql，以 initdb 初始化獨立資料目錄，pg_ctl 啟停，只綁 loopback，不註冊服務、不更動 Windows 功能。若 Application Control 阻擋 postgres、initdb 或 pg_ctl，立即停止回報，不繞過。M1 交接須記實際安裝路徑、版本、啟停指令、埠、兩庫、遷移及應用帳號、可重跑的連線環境變數（秘密另注入）。應用角色不得擁有表或具 BYPASSRLS。預計連線位置為  127.0.0.1:5432、開發庫 yolab_workorder、測試庫 yolab_workorder_test。實際連線與角色待驗證。
- U3：git remote -v 無輸出，未觀察到 CI。M1 加入 .github/workflows。建立遠端與推送獲准前，每項可執行檢查須以 workflow 相同指令在本機重跑並記錄輸出，包括 Ruff、Pyright、pytest 與 coverage、遷移升降版、ESLint、tsc、Vitest、build、pip-audit 及 npm audit。Docker 建置與 smoke test 標為「僅 CI，未驗證」。

本輪修訂前 git rev-parse HEAD m0-plan 兩者皆為 0c86863，git status --porcelain 無輸出，git ls-files --eol 兩檔均 i/lf w/lf。計畫修訂 git diff --check 成功，Git 仍提示未來可能轉 CRLF。重跑環境盤點需 PowerShell、ripgrep，以下查詢無結果時可能沒有輸出。

```powershell
Get-Command postgres,psql,pg_ctl,pg_isready -ErrorAction SilentlyContinue
Get-Service -Name '*postgres*' -ErrorAction SilentlyContinue
Get-ChildItem 'HKLM:/SOFTWARE/PostgreSQL/Installations' -ErrorAction SilentlyContinue
Get-NetTCPConnection -State Listen -LocalPort 5432 -ErrorAction SilentlyContinue
rg --files --hidden --no-ignore -g postgres.exe -g psql.exe -g pg_isready.exe -g pg_ctl.exe -g '!$RECYCLE.BIN/' -g '!System Volume Information/' -g '!found.000/' D:/
```

M1 預定在遷移完成的空白開發庫執行 `python -m yolab_workorder.cli create-tenant --slug demo-a --admin admin`。此命令目前尚未實作，勿在 M0 執行。

### 本輪複驗

```powershell
Set-Location 'D:/case/yolab-workorder'
git rev-parse m0-plan m0-review-1 HEAD
git log --oneline m0-plan..m0-review-1
git diff --check m0-plan m0-review-1
git diff --name-only m0-plan m0-review-1
git ls-files --eol
git status --porcelain
git remote -v
Select-String -Path docs/AI_HANDOFF.md -Pattern '^\| S[1-9] '
Get-Content -Encoding UTF8 docs/PLAN.md
```

預期原標籤不變，本輪兩筆提交只修改兩份文件，回覆表九列。使用者確認本輪修訂後可進 M1。

## M0-r1 複驗回覆（2026-12-08）

`yolab-workorder-驗收-M0-r1-2026-12-08.md` 對 d3ede64 判定有條件通過。以下為規格修正，M0 修訂終點見 m0-review-2。

| 編號 | 回覆 | 修正 commit |
| --- | --- | --- |
| N1 必修 | 已修正。只有準時率排除取消單。良率、站別及產品不良排行保留既有 NG，明細與 CSV 顯示狀態。M3 分兩案測。 | daef67f |
| N2 建議 | 採納。僅非正式環境、模式開啟且資料庫有標記的種子初建可用持久隨機密碼。M1 測重啟、延遲登入與正式環境拒啟。 | daef67f |

計畫提交前 git diff --check 無錯誤。複查可執行 `git diff m0-review-1 m0-review-2 -- docs/PLAN.md` 及 `git diff --check m0-review-1 m0-review-2`。規格算例為 1 OK 加 1 NG，取消 NG 單後良率仍 50%。尚無應用實測。依報告於 M1 一併核對 N1、N2、S6。

## M1 骨架交接｜2026-12-08

本機 main，M1 初驗提交以輕量標籤 `m1-skeleton` 固定（`git rev-parse 'refs/tags/m1-skeleton^{commit}'`）。以下更新取代前面 M0 的環境預估。M2 尚未開始。

| 提交 | 可核對的內容 |
| --- | --- |
| daef67f、58a1d6f | M0-r1 規格 N1、N2 及逐項回覆，m0-review-2。N1 的正式報表測試屬 M3。 |
| 494afd3 | S6，M1 首筆提交加入 .gitattributes。 |
| d30e7d3 | Alembic 001、SQLAlchemy 2 Core、租戶與帳號 CLI、FastAPI、四角色、Argon2id、受限 session、速率限制、稽核前的結構化請求日誌與獨立 metrics、真 PostgreSQL 測試。 |
| 6c285a2 | React 雙語登入、改密碼、管理帳號與角色、Vitest 與實機瀏覽器截圖。 |
| 6b8851c | S6 換行檢查、Windows 腳本及 .github/workflows/ci.yml。無部署。 |

### 關鍵邊界

- 租戶由登入代碼定位，後續由 cookie 摘要查出。交易內 set_config 和明確租戶條件並用，tenants、users、sessions 強制 RLS。只有 wo_owner 具佈建政策。應用只使用 wo_app，不能持有 MIGRATION_URL。任意 SQL 執行權不在 RLS 的防護範圍內，禁止把資料庫憑證交給前端。
- M1 以 CLI 建立公司及首位管理者。人員用 /api/v1/login、me、password、logout。只有管理者可列出、新增、改角色、停用及重設同公司帳號。其餘三角色在 M1 僅可自助，業務權限自 M2 起加。防止移除最後一名有效管理者。
- N2 由 cli.py 的 seed-demo 與 test_demo 驗證。僅非正式環境、DEMO_MODE=1、owner 已建立 demo_marker 資料列才允許。測試重跑種子、比對密碼檔，將臨時到期欄設為過去 20 分鐘，四個種子角色仍可直接登入。另測正式模式拒絕。未實際等待 20 分鐘或重啟 Compose。正式部署不得設定 DEMO_MODE。
- /live、/ready、/docs 與 /openapi.json 走 API 埠。以 python -m yolab_workorder.server 啟動時預設不開監控埠。設定獨立 METRICS_TOKEN 後在 127.0.0.1:9100 驗 Bearer。M1 指標為請求數與延遲。初驗測試直接呼叫兩個 ASGI app，修訂版另驗證 loopback 實際連線，未對外網開放。

### 本機環境與啟停

Windows，驗收使用內建 Windows PowerShell 5.1，Python 3.12.0，Node 26.14.0、npm 11.21.3。新增工具、套件與暫存放 D 槽。從 [EDB Windows x64 binaries](https://www.enterprisedb.com/download-postgresql-binaries) 取得 17.12-3，SHA-256 `6ae2465747d38647b156ad2465b16a3e463e88e4b22bd8e154333144c7b04ef4` 與官方 .sha256 相符，解出 bin、lib、share 至 D:/tools/pgsql。postgres、initdb、pg_ctl --version 均 17.12。已使用 initdb（UTF8、locale C、SCRAM、yolab_local）初始化一次，勿重做。無 Windows 服務、未變更系統功能。

本機的 Smart App Control 可能在 psycopg 載入 _psycopg DLL 時拒絕 psycopg_binary。若看到「DLL load failed while importing _psycopg」，在同一個 PowerShell 視窗執行以下兩行，再重跑原命令。psycopg 使用 Python 實作與 EDB 簽章的 libpq。M4 Demo 啟動器為自己的子程序設定這兩個值。

```powershell
$env:PSYCOPG_IMPL='python'
$env:PATH='D:\tools\pgsql\bin;'+$env:PATH
```

資料目錄 D:/tools/yolab-workorder/data。psql 查證只聽 127.0.0.1:5432。開發庫 yolab_workorder 與專用空白起始測試庫 yolab_workorder_test 均已升至 001。wo_owner 擁有兩庫與資料表，wo_app 非擁有者，兩者均非 superuser 且無 BYPASSRLS。憑證檔位於 repo 外，限制目前 Windows 帳號讀取。下列為本機同一使用者的操作方式，無需印出密碼。

```powershell
$t='D:/tools/yolab-workorder'
$pg='D:/tools/pgsql/bin'
& "$pg/pg_ctl.exe" -D "$t/data" status
if ($LASTEXITCODE -eq 3) {
  & "$pg/pg_ctl.exe" -D "$t/data" -o "-h 127.0.0.1 -p 5432" -l "$t/server.log" -w start
}
& "$pg/pg_isready.exe" -h 127.0.0.1 -p 5432
# 僅在所有使用者都完成驗證後才停機
# & "$pg/pg_ctl.exe" -D "$t/data" -m fast -w stop
```

### 驗收重跑（M1 修訂版）

在這台電腦的 D 槽乾淨副本根目錄，用 Windows PowerShell 5.1 執行。先依上一節確認 PostgreSQL 正在運作。需要 Python 3.12、Git、已安裝的 Node 與 Chrome，以及目前 Windows 使用者可讀的本機憑證。執行時請勿並行使用專用測試庫。第一條命令會清除、重建 yolab_workorder_test 的 schema 和測試資料，不會使用開發庫。

```powershell
powershell.exe -NoProfile -Command 'python scripts/verify.py --reset-test-db; exit $LASTEXITCODE'
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
powershell.exe -NoProfile -Command 'python scripts/verify.py --browser; exit $LASTEXITCODE'
if ($LASTEXITCODE -ne 0) { throw 'Browser smoke failed' }
git diff --check m1-skeleton m1-review-1
git status --porcelain
```

scripts/verify.py 使用 subprocess.run(check=True) 逐步核對退出碼，原生 stderr 保留原樣。腳本建立 .venv、驗證 lock、執行稽核、lint、型別檢查、遷移、pytest 和 coverage、建置 wheel 並在全新環境以 scripts/smoke_ready.py 驗證、執行 npm ci、audit、lint、tsc、Vitest 和 build。Windows 使用 D 槽的 libpq 與同版本、雜湊已驗證的 SQLAlchemy 純 Python wheel。無需執行 .ps1、安裝 pwsh 或修改執行原則。

--browser 使用剛安裝的依賴與測試庫，需 8000、9100、5173 可用。會建立隨機測試公司，獨立啟動 API、管理埠、Vite 及無頭 Chrome，結果存到 frontend/test-results/m1-login.png 與 m1-accounts.png。下次重設測試庫會清掉這筆測試資料。

### 人工操作（開發庫）

在 repo 根目錄分別開兩個 PowerShell。第一個終端會產生新公司代碼及一次性密碼，僅在本機查看。不要把輸出貼進驗收報告。第二個終端不需要任何資料庫環境變數。

```powershell
$t='D:/tools/yolab-workorder'
$env:PATH="$pwd\.venv\Scripts;D:\tools\pgsql\bin;"+$env:PATH
$env:APP_ENV='development'
$env:DATABASE_URL="postgresql+psycopg://wo_app:$(Get-Content $t/wo_app.pw)@127.0.0.1:5432/yolab_workorder"
$env:MIGRATION_URL="postgresql+psycopg://wo_owner:$(Get-Content $t/wo_owner.pw)@127.0.0.1:5432/yolab_workorder"
Set-Location backend
$env:PYTHONPATH="$pwd/src"
$slug="try-"+[guid]::NewGuid().ToString('N').Substring(0,8)
$slug
python -m yolab_workorder.cli create-tenant --slug $slug --admin chief
Remove-Item Env:MIGRATION_URL
python -m yolab_workorder.server
```

```powershell
$env:PATH='C:\Program Files\nodejs;'+$env:PATH
Set-Location frontend
npm.cmd run dev
```

開啟 http://127.0.0.1:5173，輸入上述公司代碼與 chief，改密碼後重新登入。請保持 127.0.0.1 與埠號以符合 Origin。兩個終端各按 Ctrl+C 停止。

### 初驗時的本機證據與限制（m1-skeleton）

- 上述後端檢查實跑。初次由空測試庫升版、降一版、再升版，current 為 001 (head)。Ruff、Pyright、pip check 通過。兩份鎖檔 pip-audit 均 No known vulnerabilities found。pytest 10 passed，行 97.42%、分支 90.32%，門檻分別為 90%／80%。Starlette TestClient 對 httpx 發出一則棄用警告，後續評估 httpx2。未調降測試門檻。
- 建出 yolab_workorder-0.1.0-py3-none-any.whl，另建 D 槽乾淨 venv，依 runtime lock 安裝後以 --no-deps 裝 wheel，pip check 及 ready() 通過。S6 檢查目前 0 個追蹤的 .sh，另於隔離 Git 目錄驗證同一檔含 CRLF 退出 1、改 LF 退出 0。
- npm ci、audit（0 vulnerabilities）、lint、tsc、Vitest 11 passed、Vite build 成功。Vitest 的 App.tsx 行與分支皆 100%，入口 main.tsx 只掛載 React，另以瀏覽器實測。Chrome 隔離 Playwright 實跑首次登入、改密碼、重新登入、新增帳號與登出，360、768、1280px 無水平溢出。見 [登入](screenshots/m1-login.png) 與 [手機帳號管理](screenshots/m1-accounts.png)。這次操作使用暫存腳本，完整業務 E2E 留到 M4。
- 無 remote、未 push、無 GitHub Actions run。Windows 本機執行可攜與後端檢查，Ubuntu、PostgreSQL service container、Docker build 與離線 smoke 均僅 CI，未驗證。Docker 與業務 E2E 工作尚未加入本階段 workflow。無雲端部署。

## M1 驗收回覆｜2026-12-08

Claude Code 的 yolab-workorder-驗收-M1-2026-12-08.md 對 m1-skeleton（9b825d7）判定有條件通過。修訂最後提交以本機標籤 `m1-review-1` 定位，可執行 `git rev-parse m1-review-1 HEAD`。M2 尚未開始。

| 編號 | 處理與證據 | 提交 |
| --- | --- | --- |
| F1 必修 | 已修正。管理者用臨時密碼登入，查詢、新增、修改、重設使用者皆須 403。另測 me、登出、改密碼後舊 session 失效、重新登入恢復 200 及 5 分鐘到期。 | 20b2f10 |
| F2 必修 | 已修正。採 5.1 相容方案，移除對 PowerShell 7 變數、stderr 及巢狀引號的依賴。設定 PIP_DISABLE_PIP_VERSION_CHECK，將 ready 檢查獨立為 Python 檔。上方為實跑指令。 | bfec477、8ba5cac、2c95ac0 |
| S1 | 採納。以公司和使用者分開計數，15 分鐘內驗證原密碼錯 5 次後下一次回 429，撤銷當前 session。測另一個 session 未被撤銷及窗口到期。 | 3eb6d60 |
| S2 | 採納。GET 只更新本人 session，不取得公司 advisory lock。測試持有公司鎖時 /me、/users 仍可讀。登入與帳號異動保留鎖，M2 依目標記錄鎖定，見 PLAN.md。 | 3eb6d60 |
| S3 | 採納。ready 讀取 EXPECTED_HEAD，測試比對 Alembic ScriptDirectory 唯一 head。新增遷移要同步修改常數。 | 3eb6d60 |
| S4 | 採納。依 SecLists 的 NCSC 檔產出 1,197 筆不重複的長密碼摘要，套件 NOTICE.txt 記錄來源、版本、雜湊及 MIT 授權。另拒絕含公司代碼或帳號的密碼。 | 3eb6d60 |
| S5 | 採納。TRUSTED_PROXIES 以逗號分隔 IP 或 CIDR，預設不信任轉送標頭。有測不可信對端、多層代理和格式錯誤。Compose 設定待 M4。 | 3eb6d60 |
| S6 | 採納。補 12 小時絕對到期、Demo 欄位及正式環境匯入 API 拒啟測試。保留原有 Demo 測試。正式 cookie 改用 __Host- 前綴，三個 CI actions 由 git ls-remote 核對原標籤並釘選 SHA。Starlette 的 httpx 棄用警告仍在，下一次更新依賴評估 httpx2，沒有隱藏警告。 | 20b2f10、3eb6d60 |

### 驗證紀錄

- F1：先跑 `python -m pytest -q -k 'restricted_admin or absolute_expiry' --tb=short`，4 passed。另將 backend/src、tests、pyproject.toml 複製到 D 槽隔離目錄，只刪 api.py 中的 `(user.restricted and not limited) or `，執行 `python -m pytest -q -k restricted_admin_permissions --tb=short`，1 failed，GET /users 回 200 而預期 403。已還原副本，正式程式保留防護。
- F2：在 D 槽本機 clone 以 Windows PowerShell 5.1.26100.9818 實跑。初跑發現 Pyright 選錯 Python，再跑發現缺 libpq 路徑。修正後快轉同一副本至 2c95ac0 重跑，保留已下載的開發依賴，wheel 另建全新 venv。
- Alembic downgrade base → upgrade head → downgrade -1 → upgrade head 成功，current 為 001 (head)。Ruff、格式、Pyright、pip check、兩份 pip-audit、wheel 建置與獨立安裝 ready 檢查均通過。pytest 21 passed、1 warning，行 97.38%、分支 89.47%。npm ci、audit（0 vulnerabilities）、lint、tsc、Vitest（11 passed，行及分支 100%）、build 成功。無放寬門檻。
- U3、U4 已補驗（8ba5cac、2c95ac0）。實際 loopback 8000/metrics 回 404，9100/metrics 無 token、錯誤 token、正確 token 依序回 401、401、200，內容含 http_requests_total。隔離 Chrome 完成登入、強制改密碼、重登、新增帳號及登出，360／768／1280px 無水平溢出。Get-FileHash 比對重產的兩張 PNG 與 docs/screenshots 對應檔案，兩組 SHA-256 分別一致。結束後三個測試埠均無監聽。
- U1、U2 仍未驗證。主 repo 未設定 remote，未 push、沒有 GitHub Actions 紀錄，Ubuntu、PostgreSQL service container 和 Docker 尚未實跑。驗證副本僅從本機目錄 clone。
- 追加複驗確認 M1 通過，使用者已指示進入 M2。

## M2 核心交接｜2026-12-08

M2 本機 main 的最後提交以 `m2-core` 固定。基底為 `m1-review-1`（f30a4d9）。本輪開始時最新報告為 D:/case/GITHUB DOCS/yolab-workorder-驗收-M1-2026-12-08.md。其後段已複查 F1、F2、S1–S6，未提出新問題。上輪逐項回覆見「M1 驗收回覆」。本輪依報告同步更新 EXPECTED_HEAD 並保留前後端行 90%、分支 80% 門檻。

| 提交 | 範圍與證據 |
| --- | --- |
| 0e1348b | Alembic 002、api.py、factory.py、tests/test_factory.py。涵蓋主檔、派工、狀態、品檢、金鑰、稽核與權限。M1 的 test_identity.py 僅把新外鍵關聯表列入專用測試庫的清理清單，避免 TRUNCATE 被外鍵拒絕。未改舊斷言或放寬門檻。 |
| e2cef42 | Factory.tsx、factory.css、Factory.test.tsx、App.tsx 與 frontend/e2e/factory.mjs。沿用 M1 登入頁，登入後點「工單工作台」。中英文切換、列表搜尋、狀態篩選、逾期標示、主檔引用數、手動品檢、金鑰及稽核。 |

### 操作與 API 邊界

下列路徑均在 /api/v1。API 啟動後從 /docs 或 /openapi.json 核對契約。人員沿用 M1 Cookie、Origin 和 X-CSRF-Token，禁止以 body 指定租戶。

1. 管理者從帳號頁建立作業員，再進入工作台。管理者或主管用 PUT /masters/{kind} 維護 products、stations、customers，代碼為租戶內唯一鍵，同代碼更新名稱與啟用狀態。停用保留既有關聯。GET /factory 回傳可讀的工單、主檔及可派工清單。作業員只看本人派工，品檢員可看待檢與本人曾人工檢驗的單。
2. POST /orders 建單，PUT /orders/{id} 只改待開工單。GET /orders/{id} 含歷程與品檢。POST /orders/{id}/actions 傳 version 與 action，assign 附 assignee_id，start 開工或重工，submit 送檢，complete 完成，return、cancel 必填 reason。工單列鎖配合版本檢查。取消只限待開工或退回，既有 NG 及歷程保留。M3 準時率才排除取消單。
3. 人工 POST /inspections 採資料庫接收時間。機器 POST /aoi/inspections 只認 Bearer 金鑰，body 見 PLAN.md 範例，請替換成實際單號、輪次、唯一 event_id 及當輪送檢後的含時區時間。AOI_MAX_FUTURE_SECONDS 預設 120。每筆是一個抽檢事件，NG 必填 defect_code，OK 禁填。良率按全部輪次 OK 次數除以抽檢次數，零筆顯示破折號。只有當輪有紀錄且全 OK 才能完工，有 NG 要填原因退回。
4. 管理者 GET /keys 只看金鑰前綴與期限。POST /keys/rotate 僅回傳一次原文，請在離開頁面前交給授權設備，資料庫只存前綴與 SHA-256 摘要。只保留上一把最多 10 分鐘，重複輪替會立即淘汰更早的金鑰。POST /keys/revoke 立即撤銷整組，無法單獨撤銷共用同把金鑰的某台設備。上傳先驗權才處理重送，依公司、來源、事件 ID 去重，相同內容回原 ID，改動內容回 409。機器上傳與換鑰分別取得同租戶共享與排他交易鎖。
5. GET /audit?offset=0 僅管理者可讀，每頁最多 100 筆。資料庫觸發器在原交易追加帳號、主檔、工單、事件、金鑰及品檢變更。可用 request_id 對照 HTTP 回應標頭。密碼雜湊、金鑰摘要、事件指紋等不進差異欄。退回或取消的自由文字保留於工單歷程。wo_app 不具稽核寫入、改刪或清空權限。CLI 初始化記為 provisioning。

### 重跑與環境

沿用上文「本機環境與啟停」。PostgreSQL 17.12 只聽 127.0.0.1:5432。D 槽專案的開發庫 yolab_workorder 本次僅執行 upgrade head，由 001 至 002，ready() 成功。驗收以 wo_owner 遷移、wo_app 執行應用。scripts/verify.py 自行讀取 repo 外的本機連線檔。請在 D 槽乾淨副本根目錄使用 Windows PowerShell 5.1，確定無其他驗收佔用同一庫。下列第一個 Python 指令會清空專用 yolab_workorder_test，請勿套用到其他資料庫。

```powershell
git rev-parse HEAD m2-core
powershell.exe -NoProfile -Command 'python scripts/verify.py --reset-test-db; exit $LASTEXITCODE'
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
powershell.exe -NoProfile -Command 'python scripts/verify.py --browser; exit $LASTEXITCODE'
if ($LASTEXITCODE -ne 0) { throw 'Browser smoke failed' }
git diff --check m1-review-1 m2-core
git status --porcelain
```

--browser 需 Chrome 與空閒埠 8000、9100、5173。以全新隨機測試公司執行，檢查金鑰及帳密不應出現在截圖。重產圖在 frontend/test-results，時間依執行時刻變動。人工操作可依「人工操作（開發庫）」啟動兩個終端。

### 實跑結果與限制

- 在 D:/tools/yolab-workorder/m1-check-r1 既有本機 clone 快轉至 e2cef42，工作目錄乾淨，Windows PowerShell 5.1 執行上方兩個 verify.py 命令，整體退出碼 0。後端使用雜湊鎖檔、沿用開發 venv，另建全新 venv 安裝 wheel。兩份 pip-audit 均 No known vulnerabilities found，pip check、Ruff、格式檢查（12 檔）、Pyright（0 errors）及 wheel ready 通過。Alembic downgrade base → upgrade head → downgrade -1 → upgrade head，current 為 002 (head)。
- pytest 28 passed，行 98.30%、分支 91.67%。仍有一則 Starlette TestClient 的 httpx 棄用警告。新增案例涵蓋每個狀態禁止的操作、越權、錯租戶 ID 和外鍵、退回重檢、取消保留 NG、本人歷史讀取、金鑰交接與撤銷、相同事件並發及結案競爭。10 分鐘期限以 DB 時間差和將舊鍵期限設至當下測試，未等待實際 10 分鐘。時間容差在固定時間點測 119／120／121 秒及零容差。
- npm ci、npm audit --audit-level=low（0 vulnerabilities）、ESLint、tsc、Vitest 16 passed、Vite build 通過。前端行 100%、分支 98%（coverage/clover.xml 的 212/212、196/200）。實機 Chrome 首跑發現主檔選單標籤定位失敗，已加明確 aria-label，保留原重跑斷言。
- Chrome 使用測試管理者建三種主檔、建立並派工、送檢。360px 人工 OK，機器上傳一次 NG 後重送相同事件得到相同 ID。退回並重工再 OK，工單完成，顯示 2/3（66.67%）。撤銷後同筆重送回 401，稽核頁可查。跨角色及跨租戶負面案例另由 pytest 驗證。實際圖見 [手機品檢](screenshots/m2-inspection.png)、[工單列表](screenshots/m2-orders.png)、[重工歷程](screenshots/m2-history.png)。
- M2 的工作台一次載入可見工單和主檔，搜尋在瀏覽器進行，外部 AOI 寫入後需按「更新紀錄」。尚未做大量資料壓測。交期輸入及畫面時間使用瀏覽器本機時區，M3 報表分日另按公司時區。M2 僅顯示單張工單的抽檢良率。
- 無 GitHub remote、未 push 或部署、未觀察到 GitHub Actions。Ubuntu、PostgreSQL service container、Docker 映像、離線 smoke 未驗證。本次以 HTTP 模擬設備，無真實硬體。待 Claude Code 驗收 M2 及使用者確認繼續，再進 M3 的匯入、報表、CSV、合成資料及 AOI 模擬腳本。

## M2 驗收回覆｜2026-12-08

依據 `D:/case/GITHUB DOCS/yolab-workorder-驗收-M2-2026-12-08.md`，受驗版本為 `m2-core`（6b227dd）。本輪最後一筆實作為 `ccfc71b`。含交接文件的最後提交由本機標籤 `m2-review-1` 固定，執行 `git rev-parse 'refs/tags/m2-review-1^{commit}'` 取得完整 SHA。

| 項目 | 回覆與證據 |
| --- | --- |
| F1 取消與角色權限 | `7264082`。原本的角色判斷保留。已派給 jim 的待開工單、NG 退回單均測 jim、qc 被拒 403，明細及歷程不變。lead 取消回 200，只新增一筆 cancel，核對原因、操作者與序號。另測建單、派工、人工品檢、完成、退回越權。X1 放寬作業員權限時抓到 200 與預期 403 不符。 |
| S1 並行 | `5aa0368`。先鎖工單列，以 pg_blocking_pids 確認等待關係再放行。拋棄式程式副本執行 `python scripts/check_m2_mutations.py`，X1 命中，L2 拿掉工單列鎖後 3/3 次抓到過期開工回 200（應為 409），L3 拿掉事件鎖後 3/3 次抓到相同 AOI 重送回 409（應為 200）。原始碼未套用破壞變更。 |
| S2 稽核 | `957f3e9`。以實際寫入檢查三種主檔、工單、歷程、帳號、金鑰、品檢共八表的 entity、actor、target、request_id 及異動內容，確認不含 digest、password_hash、fingerprint。管理者查詢依同租戶 UUID 取得目標帳號目前的 login，畫面並列顯示 UUID。 |
| S3 請求大小 | `ccfc71b`。ASGI 先驗 Content-Length，再逐段檢查實際位元組數，超限回 413 `{"detail":"payload_too_large"}`。啟動時讀取正整數 `API_MAX_BODY_BYTES`，預設 65536。涵蓋整個 /api/v1，避免偽造媒體類型繞過。Bearer AOI 與登入後人工品檢都測 65536 成功、65537 拒絕、無長度分段超限拒絕及僅一筆入庫。另測標頭低報、格式錯誤、斷線及設定。M3 匯入路由另設 5 MiB，已記入 PLAN.md。 |
| S4 工作台 | `ccfc71b` 已排入 M3。伺服器端分頁及狀態、工站、日期篩選尚未實作。 |
| S5 後續 | `ccfc71b` 已排入 M3。報表依公司時區分日，新增遷移同步更新 EXPECTED_HEAD，追蹤 Starlette TestClient 的 httpx 棄用警告。 |

### 重跑方式

在本機 D 槽乾淨副本根目錄，使用 Windows PowerShell 5.1、Python 3.12、Git、Node、Chrome。依上文「本機環境與啟停」啟動 PostgreSQL 17.12（127.0.0.1:5432，wo_owner 遷移、wo_app 執行，連線檔由腳本自 D:/tools/yolab-workorder 讀取）。保留 8000、9100、5173 埠，使用預設本文上限。下列驗證會清空專用 yolab_workorder_test，請勿並行使用該庫。

```powershell
python scripts/verify.py --reset-test-db
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
python scripts/verify.py --browser
if ($LASTEXITCODE -ne 0) { throw 'Browser failed' }
. ./scripts/local.ps1 test
python scripts/check_m2_mutations.py
if ($LASTEXITCODE -ne 0) { throw 'Mutation check failed' }
git diff --check m2-core m2-review-1
git status --porcelain
```

### 實跑結果及未驗證項目

- 全新本機 clone `D:/tools/yolab-workorder/m2-check-r1`，HEAD 為 ccfc71b。Windows PowerShell 5.1.26100.9818 分別執行上述兩條 verify.py 命令，均退出 0，前後 git status 均乾淨。破壞測試另於 5aa0368 提交前以主工作目錄的測試環境執行。
- 兩份 pip-audit 均無已知漏洞，pip check、Ruff（14 檔格式正確）、Pyright（0 errors）、wheel 建置及全新環境安裝後 ready 檢查通過。Alembic downgrade base → upgrade head → downgrade -1 → upgrade head → current 為 002 (head)。pytest 45 passed，行覆蓋 98.26%，分支 92.19%，保留一則上述 httpx 警告。
- npm ci、npm audit --audit-level=low（0 vulnerabilities）、ESLint、tsc、Vite build 通過。Vitest 17 passed，行覆蓋 100%，分支 98.01%。未調低門檻。
- Chrome 驗證登入、強制改密碼、帳號、360/768/1280 寬度、建單派工、手機人工 OK、AOI NG 重送、重工後 66.67%、撤銷、稽核與登出。U4 已用 Node fetch 對本機 Uvicorn 送出未登入的 1 MiB AOI 本文，斷言 413 及完整 JSON。無 Content-Length 分段案例在 ASGI 層驗證。
- U1–U3 尚未驗證 GitHub Actions、Ubuntu service container、Docker 及大量資料壓測。原 repo 無遠端，未 push、部署或變更 Windows 功能。M2 到此停止，待使用者確認繼續再進 M3。

## M3 資料交接｜2026-12-08

目標是讓主管從試製單檔案一路追溯到品檢、交期、CSV 與原工單。最新報告 `D:/case/GITHUB DOCS/yolab-workorder-驗收-M2-2026-12-08.md` 末段已複驗通過 M2。F1 與 S1–S3 回覆保留於上節，無新增必修。M3 尚待 Claude Code 獨立驗收。本機最後提交以 `m3-data` 固定，完整 SHA 用 `git rev-parse 'refs/tags/m3-data^{commit}'` 查閱。

| 提交 | 內容與 M2 後續回覆 |
| --- | --- |
| `91e0986` | 新增 Alembic 003、RLS 工作佇列、匯入檢查、快照報表、CSV 與整合測試。S4 後端每頁 25 筆，支援工單號、產品或工站代碼搜尋，狀態、工站與交期區間篩選。S5 以公司的 IANA 時區分日，EXPECTED_HEAD 同步 003。 |
| `befc36e` | 兩家虛構公司的種子資料與本機 AOI 重送模擬器。 |
| `5bf8994` | S4 雙語工作台「查詢全部頁面」、匯入與報表頁、明細回查、Vitest、隔離 Chrome 操作與實際截圖。 |
| `88173c2` | 可用新 request_id 重驗原檔。同一請求重送只取原工作，不同內容沿用同一鍵回 409。補測報表快照不受後續品檢影響。 |
| `392f189` | 相容 SheetJS 未使用的 .bin 預設宣告，保留巨集活頁簿、VBA 與實體二進位項目拒絕測試。 |

### 操作與資料契約

人員沿用 Cookie、Origin、X-CSRF-Token。下列路徑均在 `/api/v1`。只有管理者與主管可送件，查詢、確認、下載限同公司發起人且仍有權限。

1. 上傳使用 `POST /imports?kind=products&fmt=csv&request_id=<UUID>`。本文為原始檔案位元組，Content-Type 為 application/octet-stream。只有此 POST 可到 5 MiB，其他 API 預設仍為 64 KiB。未指定 request_id 時以格式及 SHA-256 去重。每次由畫面重新檢查會產生新 UUID。
2. products、stations、customers 的首列為 `code,name`。orders 使用 `order_no,product,station,customer,quantity,due_at`，三個參照填啟用中的代碼，數量須為正整數。範例為 `WO-009,P-001,S-001,C-001,20,2027-01-08T17:00:00+08:00`。CSV 限 UTF-8 可含 BOM。XLSX 限單工作表、文字代碼、含時區的 ISO 日期文字，Excel 數值日期和顯示格式補零不自動轉換。最多 10,000 筆、50 欄，ZIP 實際讀取上限 25 MiB，拒絕巨集、外部連結、公式及含 DTD 的 XML。
3. 送件回 202。用 `GET /jobs/{id}` 看狀態與結果，預覽前五筆或依列、欄與錯誤碼修正。只有無錯的 ready 批次可 `POST /jobs/{id}/confirm`。鎖批次、核對摘要並重新解析、查驗唯一性與主檔後才在單一交易新增，工單附建立歷程。資料已變回 409，重新檢查即可。原始檔不寫入日誌。
4. `POST /reports` 傳 JSON，例如 `{"start":"2026-12-01","end":"2026-12-31","request_id":"def2672e-e1be-40d4-8c02-426e92d1a112"}`。可加 product_id、station_id。日期含起迄日，起日當地零時至迄日次日零時前。單一 SQL 快照依檢測時間計良率、重檢和不良排行，依交期計準時率。只有準時率排除已取消工單。分母為零顯示無資料。點明細看目前工單。相同工作透過 `GET /jobs/{id}/csv/{section}` 下載 summary、trend、stations、products 或 details，UTF-8 BOM、csv.writer 引號處理，控制字元或空白後的公式起始字元前補單引號。
5. 實作將計畫中的批次、問題與工作合在 jobs 的 bytea 與 JSONB，依租戶和使用者隔離。受限 claim_job() 用 SKIP LOCKED 領件，兩分鐘租約、最多三次，處理錯誤後退避 2、4 秒。worker 重新查核發起人並檢查租約序號才寫結果。工作建立 24 小時後拒絕讀取，實體清理由下一次領件執行。確認成功立即清除檔案。沒有新增 Python 或 npm 依賴。
6. Demo 由既有 seed-demo 限定非正式環境、DEMO_MODE=1 及已初始化 demo_marker。乾淨 Demo 庫建立 demo 與 demo-b，每家四角色、六張同號工單、不同 UUID。WO-005 已待檢。憑證僅由本機受限檔案讀取。舊版已有 demo 的資料庫會保留原狀，不自動補種。M4 再接 Compose。

### 重跑與人工操作

在本機 D 槽乾淨副本根目錄，Windows PowerShell 5.1、Python 3.12、Git、Node、Chrome。依上文「本機環境與啟停」確認 PostgreSQL 17.12 正在 127.0.0.1:5432 運作，使用 wo_owner 遷移、wo_app 執行，連線檔在 D:/tools/yolab-workorder。保留 8000、9100、5173 埠。第一條命令會重建專用 yolab_workorder_test，請勿同時啟動其他測試或測試庫 worker。

```powershell
python scripts/verify.py --reset-test-db
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
python scripts/verify.py --browser
if ($LASTEXITCODE -ne 0) { throw 'Browser failed' }
git diff --check m2-review-1 m3-data
git status --porcelain
```

人工操作沿用上文開發庫的兩個終端。開發庫本次從 002 執行 `python -m alembic upgrade head` 至 003，ready() 回 true。若在其他已配置的開發庫執行，在啟動 API 前先於 backend 以遷移帳號升版。第三個終端從根目錄啟動 worker，不能使用遷移憑證。

```powershell
. ./scripts/local.ps1 development
Remove-Item Env:MIGRATION_URL
Set-Location backend
$env:PYTHONPATH="$pwd/src"
python -m yolab_workorder.worker
```

在另一個終端由根目錄執行 `python scripts/simulate_aoi.py WO-005 --round 1 --defect scratch --retry`，換成自己公司的待檢單號與輪次，依提示輸入金鑰。省略 --defect 即送 OK。固定連到本機 127.0.0.1:8000。--retry 重送同一事件並比對回執。不要把金鑰寫入命令列或驗收文件。

### 本機驗證與限制

- 在 D:/tools/yolab-workorder/m3-check 全新本機 clone（88173c2）以 Windows PowerShell 5.1.26100.9818 跑上方兩條 verify.py 指令，均退出 0，前後工作目錄乾淨。兩份 pip-audit 無已知漏洞，pip check、Ruff、格式、Pyright、Alembic downgrade base → upgrade head → downgrade -1 → upgrade head → current 003、wheel 建置及全新環境安裝後 ready 均成功。pytest 55 passed，行 98.14%、分支 92.11%。npm ci、npm audit --audit-level=low（0 漏洞）、ESLint、tsc、Vite build 成功，Vitest 20 passed，行 100%、分支 96.09%。
- Chrome 使用真實本機 API、worker 與 PostgreSQL。檢查原登入、強制改密碼、管理者操作及 360/768/1280 寬度。工單重工後報表為 2/3（66.67%），下載 details.csv。360px 匯入重複料號顯示 DUPLICATE，沒有確認按鈕。正確檔確認後於產品頁找到 0009。另一張待檢單由 simulate_aoi.py --retry 上傳 OK，兩次回執相同，完成工單後撤銷金鑰再送回 401。[品質報表](screenshots/m3-report.png) 與 [手機錯檔預覽](screenshots/m3-import.png) 為本機操作截圖。
- 首次新增跨公司測試以臨時密碼登入，先被受限 session 擋下。保留 403 斷言，完成改密碼與重新登入再驗跨公司 404。Chrome 初次匯入後停在客戶分類，改為明確選擇產品再驗 0009。既有 test_identity.clean 的 TRUNCATE 清單加 jobs 以符合 003 的複合外鍵，未刪減斷言、跳過測試或放寬門檻。
- 額外使用本機 yolab-excel-auditor 的 SheetJS，從記憶體產生兩份壓縮 XLSX（bookSST false / true）交給 imports.parse。初次誤拒未使用的 .bin 預設宣告，392f189 修正後兩份均保留中文與 0007。此手動相容性檢查依賴相鄰專案，repo 自帶的回歸測試自行組裝 XML/ZIP。
- 同一乾淨副本快轉至 392f189 後，從根目錄執行 `. ./scripts/local.ps1 test`，進入 backend，依序重跑 `python -m ruff check .`、`python -m ruff format --check .`、`python -m pyright`、`python -m pytest -q --cov --cov-report=json:coverage.json`、`python check_coverage.py`、`python -m build --wheel --no-isolation`。全部成功，21 檔格式正確，Pyright 0 errors，pytest 56 passed，行 98.15%、分支 92.61%，副本乾淨。最後變更只涉及 XLSX 解析與回歸測試，未再次執行前端、Chrome 或新環境 wheel 安裝。
- S5 仍有一則 Starlette TestClient 使用 httpx 的棄用警告。現有測試同時使用 httpx.ASGITransport，保留既有鎖檔與警告，尚未驗證 httpx2 相容性。工作台工單已分頁，主檔及報表明細仍一次載入，未做大量資料與長時間壓測。工作租約無續租，超過兩分鐘的任務可能重試至失敗。跨日以 PostgreSQL 時間邊界測試，未切換 Chrome 系統時區。
- 本機主 repo 無 remote，未建立 GitHub repo、push 或部署。GitHub Actions、Ubuntu service container、Docker、Compose、離線 smoke 與備份還原未驗證。下一步為 Claude Code 獨立驗收 M3，收到「繼續」才進入 M4。

## M3 修訂｜2026-12-09

依據 `D:/case/GITHUB DOCS/yolab-workorder-驗收-M3-2026-12-08.md`，基準為 `m3-data`（7f99f15）。最終交接提交由本機標籤 `m3-review-1` 固定，以 `git rev-parse 'refs/tags/m3-review-1^{commit}'` 查完整 SHA。

| 項目 | 修訂及驗證 |
| --- | --- |
| F1 設備時鐘 | `a61eeb0` 採方案 (b)，維持本輪品檢的嚴格下界。設備須與資料庫校時，規則見 PLAN。stamp 以工單回應中的 PostgreSQL submitted_at 加明確偏移。test_aoi 使用同一事件驗證早 1 微秒回 422，等於送檢時間回 200。其他使用 stamp 的測試也改用其工單的送檢時間。Windows 連續 20 個獨立 pytest 程序各回 0，20/20 通過。 |
| F2 取消單與準時率 | `a61eeb0` 在 test_report 將已退回再取消且留有 NG 的工單交期設為 2026-10-01 UTC，落在查詢期間並已到期。eligible 應為 3，on_time_pct 應為 66.67%。R1 移除取消條件後該斷言失敗。 |
| F3 XLSX 解壓預算 | `a61eeb0` 用合法工作表加可壓縮的 8 KiB 填充項目，依各項實際解壓長度設定測試上限。多 1 byte 時，worker 回 INVALID_FILE、確認回 409、工站仍只有原本一筆。正好相等可確認匯入一筆。M3 移除扣減與累計預算檢查後，超限斷言失敗。預設上限仍為 25 MiB。 |
| S1 公司日界 | `54dea30` 加入 09/30 16:30 UTC 的檢測，查台北 10/01 須納入 00:30 這筆。R5 改以 UTC 起算時失敗。 |
| S2 不良排序 | `54dea30` 以三個產品與三個工站驗 NG 2、1、1，平手依代碼升序。R8 只依名稱排序時失敗。 |
| S3 DTD | `54dea30` 以含簡短 DOCTYPE 的合法 XML 測試匯入，確認得到 INVALID_FILE。M2 拿掉 XML 宣告防護時失敗。 |
| S4 租約到期 | `54dea30` 先讓租約到期，再以舊租約嘗試完成，驗證寫入失敗且狀態仍為 running，隨後另一租約可重領完成。W3 移除回寫的時間條件時失敗。 |
| S5 worker 復原 | `54dea30` 工作執行遇 KeyError 等例外沿用退避與三次上限。輪詢或寫入重試狀態時的未預期例外由主迴圈接住，僅記錄例外類別，等待一秒再領件。另測輪詢故障後繼續，以及 KeyboardInterrupt 可退出。 |
| S6 公式字首 | `54dea30` 匯入與匯出共用字首判斷，略過前導空白和 Unicode 控制或格式字元。匯入標 INVALID_CELL，CSV 匯出加單引號。涵蓋控制字元、零寬字元及混合空白。 |
| S7 過期工作鍵 | `54dea30` enqueue 在同一交易依租戶、發起人、種類與重送鍵釋放過期鍵；舊 ID 仍不可讀，到期資料由 worker 清理。測試先停止領件再重送取得新 ID，相同內容重送回相同新 ID。 |
| S8 列數 | `54dea30` XLSX 超限列交由與 CSV 共用的列數檢查回 LIMIT。兩種格式都實測 10,000 筆資料可解析，第 10,001 筆資料（含表頭為第 10,002 列）回 LIMIT。 |

### 驗收重跑

本機 Git 副本需在 D 槽。環境為 Python 3.12、Windows PowerShell 5.1、PostgreSQL 17.12、Node 與 Chrome。先依「本機環境與啟停」執行 pg_ctl start、pg_isready，確認 127.0.0.1:5432 接受連線。verify.py 讀既有本機連線檔，wo_owner 執行遷移、wo_app 執行應用。以下命令會重建 yolab_workorder_test，請單獨使用該測試庫，保留埠 8000、9100、5173。以下從副本根目錄開始。

```powershell
python scripts/verify.py --reset-test-db
if ($LASTEXITCODE) { throw 'Verification failed' }
python scripts/verify.py --browser
if ($LASTEXITCODE) { throw 'Browser failed' }
foreach ($i in 1..20) {
  python -c "from scripts import verify as v; v.run(v.root/'.venv/Scripts/python.exe','-m','pytest','-q','tests/test_factory.py::test_aoi','--disable-warnings',settings=v.database())"
  if ($LASTEXITCODE) { throw "AOI run $i failed" }
  Write-Output "AOI $i/20 PASS"
}
python -c "from scripts import verify as v; v.run(v.root/'.venv/Scripts/python.exe',v.root/'scripts/check_m3_mutations.py',settings=v.database())"
if ($LASTEXITCODE) { throw 'Mutation check failed' }
git diff --check m3-data m3-review-1
git status --porcelain
& 'D:/tools/pgsql/bin/pg_ctl.exe' -D 'D:/tools/yolab-workorder/data' -m fast -w stop
```

`ae9151d` 新增的 check_m3_mutations.py 在 D 槽暫存目錄逐一複製 backend 的 src 和 tests。每個變異均要求指定案例回傳 pytest 退出碼 1，並確認失敗的測試與斷言。實際跑出 R1、M3、R5、R8、M2、W3 各一筆 caught，腳本退出 0。

### 實跑結果與環境狀態

- 專案根目錄開始時 `git rev-parse HEAD m3-data` 均為 7f99f155633084f52acd1ffd3f11cdd5766f94c0。依原指令啟動本機 PostgreSQL，pg_ctl 顯示 server started，pg_isready 顯示 127.0.0.1:5432 - accepting connections。
- 在 Windows 本機設定 scripts/local.ps1 test 的環境後，從 backend 執行 `foreach ($i in 1..20) { python -m pytest -q tests/test_factory.py::test_aoi --disable-warnings; if ($LASTEXITCODE) { throw "AOI run $i failed" } }`。每次 1 passed。資料功能另跑 `python -m pytest -q tests/test_data.py --tb=short`，21 passed。上方可照抄版本改用 verify.database() 載入同一組設定，以相容 Windows PowerShell 5.1 的 Restricted 執行原則。
- D:/tools/yolab-workorder/m3-check 是僅指向主 repo 的本機副本。確認乾淨後快轉至 ae9151d，Windows PowerShell 5.1.26100.9818 先執行 `python scripts/verify.py --reset-test-db`，顯示 Verification completed、退出 0。兩份 pip-audit 均 No known vulnerabilities found，pip check、Ruff、格式、Pyright、wheel 乾淨安裝與 ready 檢查通過。Alembic downgrade base → upgrade head → downgrade -1 → upgrade head → current 003 (head)。pytest 66 passed、1 則 Starlette httpx 棄用警告，行 98.38%、分支 93.42%。npm audit 為 0 vulnerabilities，ESLint、tsc、Vite build 通過，Vitest 20 passed，行 100%、分支 96.09%。
- 同一副本執行 `python scripts/verify.py --browser`，退出 0。隔離 Chrome 實跑 360/768/1280 寬度、登入與改密碼、建單派工、人工品檢、AOI NG 重送、重工、66.67% 報表、CSV 下載、錯檔與確認匯入、撤銷、稽核、登出。U3 由瀏覽器腳本實際呼叫 simulate_aoi.py，輸出 AOI simulator replay OK。兩套驗證後副本的 git status --porcelain 無輸出。原始驗證紀錄在本機 D:/tools/yolab-workorder/m3-r1-verify.log 與 m3-r1-browser.log。
- 完成後執行 `pg_ctl -D D:/tools/yolab-workorder/data -m fast -w stop`，輸出 server stopped；pg_isready 回 no response（退出 2），pg_ctl status 回 no server running（退出 3）。主 repo 交接檢查為 `git diff --check`、`git diff --check m3-data m3-review-1`、`git status --porcelain`，正常結果皆為無輸出。
- U1 GitHub Actions、Ubuntu/PostgreSQL service container 僅 CI，目前未驗證。U2 Docker 與 Compose 待 M4。U4 大量資料壓測、U5 切換 Chrome 系統時區未驗證。下一步由 Claude Code 抽驗 m3-review-1。

## M4 Demo 交接｜2026-12-10

M4 依使用者決定收斂為接案作品集展示。驗收基準為 `m3-review-1`（acf008d），M3 報告的「附錄：M3 修訂抽驗」已判定通過。M4 最後提交由本機標籤 `m4-demo` 固定，可用 `git rev-parse 'refs/tags/m4-demo^{commit}'` 取得完整 SHA。

| 交付 | 實作及驗收入口 |
| --- | --- |
| 先調整計畫 | `42389bc` 更新 PLAN 的 M4 列與延後項目。備份還原、完整版 SECURITY.md、CHANGELOG、無障礙細項稽核、反向代理 5 MiB 邊界、Docker/Compose 與離線 smoke、租約續約、大量資料效能、httpx2 相容性延後，原因為接案 Demo 不需要。 |
| 一鍵啟動 | `feeeb97`、`6a24e2d`。由 D 槽 clone 根目錄執行 `python scripts/demo.py`。先依 README 備妥 Windows、Python 3.12、指定位置的 Node/npm、PostgreSQL 17 binaries。啟動器建立 .venv-demo、安裝鎖定依賴，初始化獨立 SCRAM 叢集（127.0.0.1:55432）、非超級使用者角色與固定 Demo 庫名。於本機 Demo 庫套用 Alembic 003，僅在初始化階段設 demo_marker，沿用 seed-demo 的 DEMO_MODE 與正式環境保護。 |
| 客戶入口 | 中文 README 與英文說明、可客製項目、安全做法、啟動與操作方式、MIT LICENSE。`0cc39f5` 加入本輪 Playwright 產生的四張操作截圖，檔名為 docs/screenshots/m4-{orders,inspection,report,import}.png。 |
| M3 帶入事項 | Smart App Control 的 psycopg 相容方式已寫在「本機環境與啟停」。Demo 子程序直接採 PSYCOPG_IMPL=python 與 EDB libpq。主檔與報表明細一次載入、兩分鐘租約及 httpx 棄用警告仍為已知限制。 |

### 操作與重跑

Demo 網址為 http://127.0.0.1:5173，API 在 8000。當畫面顯示 Demo ready，可依終端列出的 Accounts 路徑開啟憑證檔。檔案位於限制當前使用者與 SYSTEM 存取的外部目錄，請在本機閱讀。每家虛構公司有四個角色及六張工單。在啟動終端按 Enter，啟動器結束所啟動的應用程序、以 pg_ctl -m fast 停止專屬資料庫，下次開啟會延續資料。按 README 示範需固定的三個本機埠空閒。

驗證套件另使用 5432 的 yolab_workorder_test，第一條 verify.py 會重建專用測試庫。試跑前依「本機環境與啟停」啟動並以 pg_isready 確認。請在 D 槽 checkout 根目錄依序執行：

```powershell
$env:PSYCOPG_IMPL='python'
$env:PATH='D:\tools\pgsql\bin;'+$env:PATH
python scripts/verify.py --reset-test-db
if ($LASTEXITCODE) { throw 'Verification failed' }
python scripts/verify.py --browser
if ($LASTEXITCODE) { throw 'Browser failed' }
& 'D:/tools/pgsql/bin/pg_ctl.exe' -D 'D:/tools/yolab-workorder/data' -m fast -w stop
```

### 本機結果

- Windows PowerShell 5.1、Python 3.12、PostgreSQL 17.12，兩條 verify.py 命令均退出 0。兩份 pip-audit 均 No known vulnerabilities found，pip check、Ruff、Pyright、遷移往返至 003 (head)、wheel 建置及全新環境安裝後 ready 均通過。pytest 66 passed、1 則 Starlette httpx 棄用警告，行 98.38%、分支 93.42%。npm audit 為 0 vulnerabilities，ESLint、tsc、Vite build 通過，Vitest 20 passed，行 100%、分支 96.09%。
- 隔離 Chrome 在真實本機 API、worker 與 PostgreSQL 上完成登入、建單、派工、送檢、360px 人工 OK、AOI NG 及重送、重工與完成，報表為 66.67%。CSV 下載、手機錯檔提示、確認匯入、模擬 AOI 重送、金鑰撤銷與登出通過。輸出包含 AOI simulator replay OK 及 M3 report / CSV / mobile / rejected duplicate / confirmed import OK。檢查截圖後複製至 docs/screenshots。原始驗證記錄在 D:/tools/yolab-workorder/m4-verify.log、m4-browser.log。
- 從主 repo 以 git clone --no-local 建立 D:/tools/yolab-workorder/m4-clean，快轉到啟動器版本 6a24e2d，執行前 git status --porcelain 無輸出。以 Windows PowerShell 5.1 從該根目錄執行 README 的 `python scripts/demo.py`，成功初始化獨立庫、建立兩家公司並印出 URL 與 Accounts 檔案位置。本機驗證程式透過 5173 的前端代理，分別以兩家公司管理者登入，確認共八個帳號、各有六張工單且兩組工單 UUID 無交集，分別提交的報表工作均為 ready。
- 按 Enter 後啟動器正常退出，三個 Demo 埠皆停止監聽。再次執行同一指令，兩次的憑證檔內容相同，兩家仍可登入且各六張工單，報表仍可產生，再按 Enter 正常停機。副本 git status --porcelain 無輸出。啟動紀錄在 D:/tools/yolab-workorder/m4-start-1.log 與 m4-start-2.log。5432 的驗收叢集亦依交接指令用 pg_ctl -m fast -w stop 停止，輸出 server stopped。
- 適用範圍為 README 所列的 Windows 本機工具與目錄配置。每次啟動會核對 Python 依賴並執行 npm ci，須可取得鎖定套件。GitHub Actions 與 Ubuntu service container 僅 CI，未觀察到遠端執行。Docker/Compose、Chrome 系統時區切換與大量資料壓測未在本機驗證。
- 本輪驗收版本只含本機 Git 提交。最後執行 git diff --check、git diff --check m3-review-1 HEAD 與 git status --porcelain，三者皆無輸出後建立 m4-demo，由 Claude Code 獨立驗收。

## M4 修訂 · 2026-12-10

驗收基準 `m4-demo`，實作與實拍圖在 `6d893ab`，本次交付由本機標籤 `m4-review-1` 指向。

| 驗收項目 | 修改與抽驗結果 |
| --- | --- |
| N1 正式商標 | 頁首以 34 × 34 px 顯示使用者原圖。favicon 和 README 引用同一張 PNG。以 Get-FileHash 比對品牌原檔與 frontend/public/yolab-logo.png，兩者 SHA-256 均為 `9444E0582822D546A8DDDCD11E444FDC6AB2A17D3464F1B62668B6460BDBB698`。 |
| S1 實拍 | 以 seed-demo 建立兩家展示公司的資料後，Chrome 登入 demo 公司。README 四張圖來自同一次本機 Demo 啟動，依序為六張工單、375px 人工品檢、品質報表、重複料號匯入預覽。已逐張檢視，無密碼或金鑰。 |
| S2 展示資料 | 種子使用精密定位環、耐磨導套、CNC-01、QC-02 與虛構客戶。報表沿用既有計算。本次查詢 11/26 至 12/10，五個品檢日共 13 筆，11 筆 OK，良率 84.62%。準時完成 2 張，分母 3 張，準時率 66.67%。取消單的 NG 可在明細中追查。 |
| S3 管理者首頁 | 正常管理者登入後直接看到工單列表，由「我的帳號」進入帳號管理。強制變更密碼與建立作業員的瀏覽器流程均通過。 |
| S4 英文模式 | 桌面與手機檢查頁首圖片載入、34px 尺寸及橫向溢位。375px 原地切換英文，逐一核對 Product、Station、Customer，並以工單原始交期比對 en-US 顯示值。報表快照時間使用目前語系與公司時區。 |
| S5 | 本次範圍為 N1、S1–S4。動圖與線上 Demo 留待使用者決定。 |

### 複驗與實跑結果

沿用前節 Windows PowerShell 5.1 與本機 PostgreSQL 連線設定。驗收叢集在 5432 啟動，pg_isready 回報 accepting connections。以下兩條指令均退出 0。

```powershell
$env:PSYCOPG_IMPL='python'
$env:PATH='D:\tools\pgsql\bin;'+$env:PATH
python scripts/verify.py --reset-test-db
if ($LASTEXITCODE) { throw 'Verification failed' }
python scripts/verify.py --browser
if ($LASTEXITCODE) { throw 'Browser failed' }
```

- 完整驗證輸出 `Verification completed`。pytest 66 passed、1 則既有 Starlette/httpx 棄用警告。行覆蓋率 98.39%，分支 93.48%。Vitest 20 passed，行 100%，分支 96.12%。遷移回到 003 (head)，wheel 安裝驗證、型別檢查、lint、建置均通過。兩份 pip-audit 無已知公告，npm audit 回報 0 vulnerabilities。
- Chrome 端對端流程輸出 `AOI simulator replay OK` 與 `Chrome login / forced password / admin creation / 360 768 1280 / logout OK`。驗證紀錄在 D:/tools/yolab-workorder/m4r1-verify.log、m4r1-browser.log。
- 從 repo 根目錄以 `python scripts/demo.py --showcase` 啟動受保護的獨立展示目錄，保留原本 Demo 的資料與憑證。在另一個 PowerShell 視窗從同一 repo 根目錄執行下列指令，提示時貼入啟動器列出的 Accounts 檔案路徑。此流程以本輪新種子資料抽驗，報表日期相對於初始化日。匯入停在預覽。

```powershell
$env:DEMO_CREDENTIALS_FILE = Read-Host 'Accounts file path'
node frontend/e2e/showcase.mjs
```

實拍腳本在 1280px 與 375px Chrome 通過，四張 PNG 寫入 docs/screenshots。Demo 收到 Enter 後正常關閉，5173、8000、55432 均已停止監聽。驗收叢集亦以 pg_ctl -m fast -w stop 正常停機。遠端 CI 與 Docker 此輪未驗證。

## M4 頁首字色修訂 · 2026-12-10

基準為 `m4-review-1`，本輪最終提交以本機標籤 `m4-review-2` 定位。

- `frontend/src/style.css` 新增 `header strong { color: #000; }`。全域 strong 仍為 #12604f，商標 PNG 的 Git blob 與前一版相同。
- 以 Windows PowerShell 5.1 執行 `python scripts/demo.py --showcase`，依前節設定 Accounts 檔案路徑後執行 `node frontend/e2e/showcase.mjs`。隔離 Chrome 核對 1280px 桌面、375px 手機及手機英文模式，頁首文字的實際字色均為 #000，圖像為 34 × 34 px，無橫向溢位。另核對工單號為 #14211f，良率與準時率數字為 #105845。沿用同一份種子資料重拍 README 的工單、品檢、報表及匯入預覽四張 PNG。Demo 正常停機，三個埠均釋放。
- 第一次執行完整測試期間，原已啟動的 5432 測試叢集停機，pytest 出現連線錯誤。用 pg_ctl 啟動並以 pg_isready 確認接受連線後，依前節指令從頭重跑 `python scripts/verify.py --reset-test-db`，退出 0。pytest 66 passed、1 則既有 httpx 棄用警告，Vitest 20 passed，輸出 Verification completed。
- 隨後執行 `python scripts/verify.py --browser`，退出 0，實際 Chrome 完成登入、工單與品檢流程及登出。測試叢集以 pg_ctl -m fast -w stop 正常關閉。兩份最終驗證紀錄位於 D:/tools/yolab-workorder/m4r2-reset-test-db.log 與 m4r2-browser.log。

## M5 英文版 · 2026-12-11

基準為 `m4-review-3`（8f78c6a），本機標籤為 `m5-english`。

- 沿用 `t(zh, en)`。首次預設中文，網址 `?lang=en` 或 `?lang=zh` 優先，切換後以 localStorage 記住語言。英文日期欄使用明確的年月日格式，避免瀏覽器依作業系統語系顯示中文提示。五種報表 CSV 以 `?lang=en` 取得英文欄名，未指定時保留原欄名。
- 在專案根目錄執行 `python scripts/demo.py --showcase --lang en`，開啟 http://127.0.0.1:5173/?lang=en 。帳密位置見啟動器 Accounts。英文展示資料保存在 `D:/tools/yolab-workorder/demo-showcase-en-<SID>`，與中文目錄分開。資料庫仍為 003，無遷移、無新增相依套件。
- Demo Lumen Works 與 Demo Quill Works 各六張工單。WO-002 退回後取消，WO-004 的模擬 AOI NG 事件送出後再重送一次，只留下單筆結果，WO-005 可試手機品檢。報表選首次啟動日往前 14 天至當日，初始良率 11/13（84.62%），準時率 2/3（66.67%）。從不良明細可回查 WO-004。產品匯入使用 `samples/products-en.csv`，預覽只標出第 4 列重複的 DM-S21。
- 英文 README 與四張實拍圖位於 `README.en.md` 和 `docs/screenshots/en-*.png`。重拍時啟動尚未修改的英文展示資料，將 `DEMO_CREDENTIALS_FILE` 設為上述 Accounts 檔案路徑，再執行 `node frontend/e2e/english.mjs`。實拍不提交品檢，桌面寬 1280px、手機寬 360px。按 Enter 正常結束 Demo。

### 本機驗證

依「本機環境與啟停」啟動 PostgreSQL 17，確認 `pg_isready -h 127.0.0.1 -p 5432` 接受連線後執行以下指令。

- `python scripts/verify.py --reset-test-db` 退出 0。pytest 68 passed，行 98.53%、分支 94.12%，有 1 則既有 Starlette/httpx 棄用警告。Vitest 26 passed，行 100%、分支 98.43%。覆蓋率門檻不變，套件稽核、靜態檢查、遷移往返、wheel 安裝啟動與前端建置均通過。
- `python scripts/verify.py --browser` 退出 0。保留既有中文流程。英文流程在專用測試庫另建公司，以 Chrome 檢查 20 個畫面與狀態的 `document.body.innerText`、控制項提示及橫向溢位，未發現中日韓文字。涵蓋登入、空清單、工單與歷程、360px 送出 NG、報表回查與五種 CSV、匯入、主檔、AOI 金鑰、稽核、帳號管理、重複帳號錯誤與改密碼頁。失敗時會列出含中日韓文字的行。
- 驗證叢集已用 pg_ctl 正常停止，5173、8000、9100、5432、55432 均無監聽。

### 已知限制

本機 Windows 展示使用合成資料和模擬 AOI，未連接真機或執行遠端 CI。切換語言不翻譯使用者輸入與既有資料。展示資料會保留，日期以首次建立日為準。首次啟動期間曾出現一次 Windows 連線重設訊息（WinError 10054），隨後正常就緒，實拍與操作均通過。

## m5-review-1 · 2026-12-11

- 在 HTML 頁首同步套用英文標題。網址指定的語言優先，其次讀取 localStorage，預設中文。Playwright 在 React 入口載入前，分別檢查 `?lang=en` 與移除查詢參數後靠儲存偏好進入的標題。
- 報表從 PostgreSQL JSONB 讀回時不保證鍵的順序。匯出 summary CSV 時將起日排在迄日前，兩個 API 測試分別核對預設與英文欄名及同列日期。
- 英文匯入預覽將十種問題代碼轉成易讀文字，未知代碼顯示 Import error。Vitest 在同一份預覽切換語言，確認中文仍顯示原始代碼。沿用 M5 英文 Demo 和 Chrome 實拍流程，僅更新 `docs/screenshots/en-import.png`，第 4 列顯示 Duplicate code。未變更中文展示資料或資料庫結構。
- 依「本機環境與啟停」啟動 PostgreSQL 17，pg_isready 確認 127.0.0.1:5432 可連線。`python scripts/verify.py --reset-test-db` 退出 0，pytest 70 項通過（行 98.54%、分支 94.17%，既有 Starlette/httpx 棄用警告 1 則），Vitest 27 項通過（行 100%、分支 98.44%）。遷移仍為 003，套件稽核、wheel 啟動、靜態檢查與建置通過。
- `python scripts/verify.py --browser` 退出 0，既有中文流程、兩次首次渲染前的標題檢查、英文 20 個畫面與狀態、五份 CSV 及新版匯入提示均通過。Demo 與驗證叢集已正常停機。
- GitHub Actions 首輪推送的 [main（ab278c6）](https://github.com/Yakitori197/yolab-workorder/actions/runs/48726783474)、[m5-review-1](https://github.com/Yakitori197/yolab-workorder/actions/runs/48726783346) 與 [m5-english](https://github.com/Yakitori197/yolab-workorder/actions/runs/48726783310) 均通過 Ubuntu 後端及 Windows、Ubuntu 兩項 portable 工作，共 9 項。上述 Chrome 流程另於本機驗證。
