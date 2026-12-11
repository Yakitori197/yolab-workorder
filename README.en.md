<img src="frontend/public/yolab-logo.png" width="64" height="64" alt="YoLab">

# YoLab Work Orders & Quality Inspection

When a small factory tracks jobs in Excel, an operator may record an inspection in one sheet while a supervisor updates the delivery date in another. If a part fails inspection, who has the job now, what needs rework, and is delivery at risk?

YoLab keeps assignments, inspection rounds, defects and due dates on the same work order. A supervisor can open a failed inspection from a quality report and see why the job went back to the shop floor.

## See the workflow

**Find the job that needs attention.** WO-004 is overdue and has been returned for rework. The list shows its station, operator and inspection yield.

[![Six demo work orders with due dates, inspection results and status](docs/screenshots/en-orders.png)](docs/screenshots/en-orders.png)

**Inspect a part on the shop floor.** Select OK or NG on a phone. An NG result requires a defect code. The same screen shows the inspection round and work order history.

[<img src="docs/screenshots/en-inspection.png" width="300" alt="Mobile inspection form and history for WO-005 at 360 pixels">](docs/screenshots/en-inspection.png)

**Trace a defect.** The report groups results by day, station and product. Select an inspection below the charts to open its work order.

[![Yield, on-time delivery and defect rates for the synthetic sample](docs/screenshots/en-report.png)](docs/screenshots/en-report.png)

**Catch duplicate part numbers before import.** The sample CSV repeats `DM-S21` on row 4. The preview identifies the row and blocks the import.

[![Import validation flags the duplicate product code in row four](docs/screenshots/en-import.png)](docs/screenshots/en-import.png)

## Main features

- Assign orders, track due dates, send work for inspection and record reasons for returns or cancellations.
- Review manual checks and automated optical inspection (AOI) results together. Retrying the same AOI event counts it once.
- Filter quality reports by date, station or product. Download CSV summaries, trends, breakdowns and inspection details.
- Preview CSV and XLSX imports for products, stations, customers and work orders before confirming.
- Keep company records separate and assign administrator, supervisor, operator or inspector access.

## Customization options

Work order fields, routing and approvals can be adapted to your process. Other options include mapping existing spreadsheet columns, defining defect codes, adjusting report calculations and connecting an inspection device using its event format.

## Demo limits

This demo runs on a local Windows machine. The companies, parts, customers and inspection histories are fictional. The AOI events are simulated. The percentages in the screenshots describe this sample dataset. A live machine connection and production deployment require separate validation.

## Run the English demo

Use Windows with Python 3.12, Node.js 26 and npm in `C:\Program Files\nodejs`, and PostgreSQL 17 binaries in `D:\tools\pgsql\bin`. Clone the repository to drive D. Your Windows account needs write access to the checkout and `D:\tools\yolab-workorder`. Keep ports 5173, 8000 and 55432 free. The launcher needs internet access to install locked dependencies.

Run this command from the repository root.

```powershell
python scripts/demo.py --showcase --lang en
```

1. Wait for **Demo ready** and open [http://127.0.0.1:5173/?lang=en](http://127.0.0.1:5173/?lang=en).
2. Open the local file shown next to **Accounts**. Each line contains a company code, login and password. Use the password on the `demo admin` line with company `demo` and login `admin`. The second company is `demo-b`.
3. Open **WO-004** to see the AOI defect and rework reason. Open **WO-005** to try manual inspection.
4. Under **Reports**, select the two weeks ending on the first launch date and choose **Generate report**. Under **Import**, select **Products**, upload [products-en.csv](samples/products-en.csv) and choose **Validate file**.

Press Enter in the launcher to stop. The English showcase keeps its database and credentials in a separate local directory between runs. The language switch changes the interface. It preserves the original record values.

## Technology, tests and license

FastAPI, SQLAlchemy, Alembic and PostgreSQL power the API and background jobs. The interface uses React, TypeScript and Vite. Tests use pytest, Vitest and Playwright with Chrome. The English browser test checks visible text for Chinese, Japanese and Korean characters and follows a defect from the report to its order.

[View the GitHub Actions run for the English demo](https://github.com/Yakitori197/yolab-workorder/actions/runs/48726783474). Backend tests passed on Ubuntu. Frontend tests and builds passed on Windows and Ubuntu.

Source code is available under the [MIT license](LICENSE).
