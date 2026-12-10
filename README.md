<img src="frontend/public/yolab-logo.png" width="64" height="64" alt="YoLab">

# YoLab 工單與品檢管理系統

工單交給誰、哪一站判了 NG、退回重工後能否準時交貨？這套給中小工廠的工作台把 Excel／CSV 匯入、工單派工、手機人工品檢與 AOI 上傳串在同一張工單上。主管可從良率與準時率報表點回工單，查看每輪檢測與處理歷程。

| 工單列表 · 查看站別、進度與良率 | 現場品檢 · 手機填寫結果與瑕疵 |
| --- | --- |
| [![工單列表](docs/screenshots/m4-orders.png)](docs/screenshots/m4-orders.png) | [<img src="docs/screenshots/m4-inspection.png" alt="手機品檢與工單歷程" width="185">](docs/screenshots/m4-inspection.png) |
| **品質報表 · 依日期、工站與產品追查不良** | **匯入預覽 · 重複料號在寫入前標出** |
| [![品質報表](docs/screenshots/m4-report.png)](docs/screenshots/m4-report.png) | [<img src="docs/screenshots/m4-import.png" alt="匯入前顯示重複料號與問題列" width="185">](docs/screenshots/m4-import.png) |

**可依需求客製**

- 工單欄位、料號規則、派工角色與簽核流程。
- 良率、不良排行、交期報表與匯出格式。
- 既有 Excel 表頭、必填欄位與資料檢查規則。
- AOI 或其他設備的事件格式、瑕疵代碼與串接方式。

系統以多公司資料隔離、角色權限及匯入前檢查保護作業資料，核心流程有自動化測試與獨立驗收紀錄。

## 啟動本機 Demo

驗證環境為 Windows、Python 3.12、Node.js 26（含 npm，安裝在 `C:\Program Files\nodejs`）及 PostgreSQL 17 的 EDB Windows binaries（`D:\tools\pgsql\bin`）。使用一般 Windows 帳號，須能寫入 D 槽專案及 `D:\tools\yolab-workorder`。啟動時會依鎖檔安裝 Python 與 npm 依賴，請備妥網路連線。請保留本機埠 5173、8000 與 55432。

將 repo clone 到 D 槽，在 clone 根目錄使用 PowerShell 執行下列指令。

```powershell
python scripts/demo.py
```

已有舊版 Demo 資料時，執行 `python scripts/demo.py --showcase` 可在獨立目錄啟動新版展示資料。兩個目錄各自保留帳號與工單。

看到 `Demo ready` 後開啟 **http://127.0.0.1:5173**。用記事本開啟終端顯示的 `Accounts` 檔案。每列依序是公司代碼、帳號、密碼。用 `demo` 公司的 `admin` 登入即可體驗完整流程。另一家公司為 `demo-b`，兩家公司各有管理者、主管、作業員與品檢員帳號。

1. 登入後即進入工單列表，可查看六張虛構工單，點進已完成或退回的單查看歷程。
2. 開啟「品質報表」，使用預設日期產生快照，點品檢明細回到原工單。若隔月再展示，可將日期調回首次啟動的月份。
3. 開啟「匯入中心」，選產品並上傳含 `code,name` 表頭的 UTF-8 CSV 或單工作表 XLSX。先看預覽，再確認新增。

在啟動視窗按 **Enter** 結束。專用 PostgreSQL、API、worker 與前端隨之停止；再次執行同一指令會保留資料及密碼。Demo 綁定本機，使用合成資料與模擬 AOI。外部狀態目錄位於 `D:\tools\yolab-workorder\demo-<Windows SID>`，內含資料庫和受 Windows 存取權限保護的憑證，請勿分享該目錄。

## English

**YoLab Work Orders & Quality Inspection** connects spreadsheet imports, dispatch, mobile inspections and simulated AOI readings. Follow an order through rework, review yield and on-time delivery, and open the underlying inspection history. Fields, approval steps, report definitions, spreadsheet layouts and device integrations can be tailored to each factory.

On a Windows machine with the prerequisites above, clone to drive D and run `python scripts/demo.py` from the checkout root. Open the printed local URL and read the **Accounts** file outside the checkout. Select company `demo`, use its `admin` account and switch the interface to English. Press **Enter** in the launcher to stop. The next launch retains both companies and their data.

## 技術與授權

FastAPI、SQLAlchemy 2、Alembic、PostgreSQL、React、Vite 與 TypeScript。測試使用 pytest、Vitest 及 Playwright。原始碼採用 [MIT 授權](LICENSE)。各里程碑的重跑方式及已知限制見[交接文件](docs/AI_HANDOFF.md)。
