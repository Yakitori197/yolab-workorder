import { useEffect, useState, type FormEvent } from "react";
import type { Data, Props } from "./Factory";

type Center = Omit<Props, "role"> & {
  report: boolean;
  data: Data;
  labels: Record<string, string>;
  inspect: (id: string) => Promise<void>;
};
type Group = {
  label: string;
  samples: number;
  ng: number;
  yield_pct: number;
  defect_pct: number;
};
type Summary = {
  zone: string;
  as_of: string;
  start: string;
  end: string;
  passed: number;
  samples: number;
  yield_pct: number | null;
  on_time: number;
  eligible: number;
  on_time_pct: number | null;
};
type RecordRow = {
  order_id: string;
  order_no: string;
  status: string;
  day: string;
  station: string;
  product: string;
  result: string;
  defect_code: string | null;
  round: number;
};
type Report = {
  summary: Summary[];
  trend: Group[];
  stations: Group[];
  products: Group[];
  details: RecordRow[];
};
type Batch = {
  count: number;
  preview: Record<string, unknown>[];
  issues: { row: number; column: string; code: string }[];
};
type Job = { id: string; state: string; result?: Report | Batch };
const issueLabels: Record<string, string> = {
  CSV_INVALID_ENCODING: "Invalid CSV encoding",
  HEADERS: "Incorrect column headers",
  REFERENCE: "Unknown or inactive code",
  DUPLICATE: "Duplicate code",
  INVALID_FILE: "Invalid file",
  LIMIT: "File exceeds row or column limit",
  WIDTH: "Incorrect column count",
  INVALID_CELL: "Invalid cell",
  EMPTY: "No data rows",
  INVALID: "Invalid value",
};
const categories = ["products", "stations", "customers", "orders"];
const sections = ["trend", "stations", "products"] as const;

export default function DataCenter({
  t,
  call,
  run,
  report,
  data,
  labels,
  inspect,
}: Center) {
  const [job, set] = useState<Job>();
  const english = t("zh", "en") === "en";
  const [filename, setFilename] = useState("");
  const [kind, choose] = useState("products");
  const busy = job?.state === "queued" || job?.state === "running";
  const refresh = () =>
    run(async () => set(await call<Job>("jobs/" + job!.id)));
  useEffect(() => {
    if (!busy) return;
    const timer = setTimeout(() => void refresh(), 600);
    return () => clearTimeout(timer);
  }, [job]);
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    set(undefined);
    void run(async () => {
      if (report) {
        const body: Record<string, string> = {
          request_id: crypto.randomUUID(),
        };
        fields.forEach((value, key) => {
          if (value) body[key] = String(value);
        });
        set(await call<Job>("reports", "POST", body));
      } else {
        const file = fields.get("file") as File;
        const fmt = file.name.toLowerCase().endsWith(".xlsx") ? "xlsx" : "csv";
        set(
          await call<Job>(
            "imports?kind=" +
              kind +
              "&fmt=" +
              fmt +
              "&request_id=" +
              crypto.randomUUID(),
            "POST",
            file,
          ),
        );
      }
    });
  };
  const result = job?.state === "ready" ? job.result : undefined;
  const batch = result && "issues" in result ? result : null;
  const stats = result && "summary" in result ? result : null;
  const k = stats?.summary[0];
  const pct = (n: number | null) =>
    n === null ? t("無資料", "No data") : n.toFixed(2) + "%";
  const csv = (name: string) => (
    <a href={"/api/v1/jobs/" + job!.id + "/csv/" + name + t("", "?lang=en")} download>
      {t("下載", "Download")} CSV
    </a>
  );
  const tips: Record<string, string> = {
    CSV_INVALID_ENCODING: t(
      "請改存成 CSV UTF-8 或 XLSX",
      "Save as UTF-8 CSV or XLSX",
    ),
    HEADERS: t(
      "請依上方欄名建立表頭，不得重複",
      "Use the listed headers exactly once",
    ),
    REFERENCE: t("請使用已啟用的主檔代碼", "Use an active master code"),
    DUPLICATE: t(
      "請移除重號或改用新代碼",
      "Remove duplicates or use a new code",
    ),
    INVALID_FILE: t(
      "請使用無巨集、公式或外部連結的單工作表",
      "Use one sheet without macros, formulas or external links",
    ),
    LIMIT: t("最多 1 萬列、50 欄", "Maximum 10,000 rows and 50 columns"),
    WIDTH: t("請核對欄位數量", "Match the header width"),
    INVALID_CELL: t(
      "檢查必填、代碼、正整數與日期格式",
      "Enter a non-empty value without formula prefixes.",
    ),
    EMPTY: t("請加入資料列", "Add data rows"),
  };
  return (
    <div className="center">
      <h1>{report ? labels.reports : labels.imports}</h1>
      <form
        className="inline"
        onSubmit={submit}
        onChange={() => set(undefined)}
      >
        {report ? (
          <>
            <label>
              {t("起日", "From")}
              <input
                required
                type={t("date", "text")}
                placeholder={t("", "YYYY-MM-DD")}
                pattern={t("", "[0-9]{4}-[0-9]{2}-[0-9]{2}")}
                name="start"
                defaultValue={data.today.slice(0, 8) + "01"}
              />
            </label>
            <label>
              {t("迄日", "Through")}
              <input
                required
                type={t("date", "text")}
                placeholder={t("", "YYYY-MM-DD")}
                pattern={t("", "[0-9]{4}-[0-9]{2}-[0-9]{2}")}
                name="end"
                defaultValue={data.today}
              />
            </label>
            {(["products", "stations"] as const).map((key) => (
              <label key={key}>
                {labels[key]}
                <select name={key === "products" ? "product_id" : "station_id"}>
                  <option value="">{t("全部", "All")}</option>
                  {data[key].map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.code}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </>
        ) : (
          <>
            <label>
              {t("匯入類別", "Category")}
              <select value={kind} onChange={(e) => choose(e.target.value)}>
                {categories.map((x) => (
                  <option key={x} value={x}>
                    {labels[x]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("檔案", "File")} · CSV / XLSX · 5 MiB
              <input
                required
                name="file"
                type="file"
                accept=".csv,.xlsx"
                onChange={(event) => setFilename(event.target.files?.[0]?.name ?? "")}
              />
              {english && (
                <span className="file-name">
                  <b>Choose file</b> {filename || "No file selected"}
                </span>
              )}
            </label>
          </>
        )}
        <button disabled={busy} className="go">
          {report
            ? t("產生報表", "Generate report")
            : t("檢查檔案", "Validate file")}
        </button>
      </form>
      {!report && (
        <div className="guide">
          {t("首列欄名", "Header row")}
          <code>
            {kind === "orders"
              ? "order_no,product,station,customer,quantity,due_at"
              : "code,name"}
          </code>
          <small>
            {t(
              "CSV 使用 UTF-8。代碼請存為文字，交期需含時區。僅新增，確認後才寫入。",
              "Use UTF-8 for CSV files. Keep codes as text and include a time zone in due dates. Confirm to add new records.",
            )}
          </small>
          {kind === "orders" && <small>2027-01-08T17:00:00+08:00</small>}
        </div>
      )}
      <div role="status">
        {busy && (
          <button onClick={() => void refresh()}>
            {t("處理中，更新進度", "Processing · Refresh")}
          </button>
        )}
        {job?.state === "failed" &&
          t("處理失敗，請重新送出。", "Processing failed. Submit again.")}
        {job?.state === "confirmed" && t("已完成匯入", "Import complete")}
      </div>
      {batch &&
        (batch.issues.length ? (
          <>
            <h2>
              {t("尚未匯入", "Not imported")} · {batch.issues.length}
            </h2>
            {batch.issues.map((x, i) => (
              <p className="reason" key={i}>
                #{x.row} {x.column} · {t(x.code, issueLabels[x.code] ?? "Import error")} —{" "}
                {tips[x.code] ??
                  t(
                    "檢查必填、代碼、正整數與日期格式",
                    "Check required fields, codes, positive integers and dates",
                  )}
              </p>
            ))}
          </>
        ) : (
          <>
            <h2>
              {t("通過檢查", "Validated")} · {batch.count}
            </h2>
            {batch.preview.map((row, i) => (
              <p key={i}>{Object.values(row).join(" · ")}</p>
            ))}
            <button
              className="go"
              onClick={() =>
                void run(async () => {
                  await call("jobs/" + job!.id + "/confirm", "POST");
                  set({ ...job!, state: "confirmed" });
                })
              }
            >
              {t("確認匯入", "Confirm import")}
            </button>
          </>
        ))}
      {stats && k && (
        <>
          <div className="bar">
            <small>
              {k.start} – {k.end} · {k.zone} · {t("快照", "Snapshot")}{" "}
              {new Date(k.as_of).toLocaleString(t("zh-TW", "en-US"), {
                timeZone: k.zone,
              })}
            </small>
            {csv("summary")}
          </div>
          <div className="metrics">
            <div>
              {t("檢測良率", "Yield")}
              <strong>{pct(k.yield_pct)}</strong>OK {k.passed} / {k.samples}
            </div>
            <div>
              {t("工單準時率", "On-time delivery")}
              <strong>{pct(k.on_time_pct)}</strong>
              {k.on_time} / {k.eligible}
            </div>
          </div>
          <div className="breakdowns">
            {sections.map((section) => (
              <section key={section}>
                <h2>
                  {section === "trend"
                    ? t("良率趨勢", "Yield trend")
                    : labels[section] + t("不良排行", " · Defects")}
                </h2>
                {stats[section].map((x) => (
                  <div key={x.label} className="measure">
                    <b>{x.label}</b>
                    <span>
                      {pct(section === "trend" ? x.yield_pct : x.defect_pct)}
                    </span>
                    <small>
                      NG {x.ng} / {x.samples}
                    </small>
                    <meter
                      aria-label={x.label}
                      max="100"
                      value={section === "trend" ? x.yield_pct : x.defect_pct}
                    />
                  </div>
                ))}
                {stats[section].length ? csv(section) : t("無資料", "No data")}
              </section>
            ))}
          </div>
          <div className="bar">
            <h2>{t("品檢明細", "Inspections")}</h2>
            {stats.details.length > 0 && csv("details")}
          </div>
          {stats.details.map((r, i) => (
            <button
              className="ticket"
              key={i}
              onClick={() => void inspect(r.order_id)}
            >
              <span>
                {r.order_no}
                <small>{r.day}</small>
              </span>
              <span>
                {r.product} · {r.station}
              </span>
              <span>
                {labels[r.status]} · #{r.round}
              </span>
              <b className={r.result === "NG" ? "late" : "pass"}>
                {r.result} {r.defect_code}
              </b>
            </button>
          ))}
        </>
      )}
    </div>
  );
}
