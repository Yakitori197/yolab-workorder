import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  screen,
  render,
  waitFor,
} from "@testing-library/react";
import App from "./App";

const now = "2027-01-01T09:00:00Z";
const boss = { login: "boss", role: "admin", id: "a", csrf: "csrf" };
const item = { code: "PT1", name: "sample", id: "x", active: true };
const order = {
  order_no: "W-1",
  status: "pending",
  quantity: 42,
  due_at: now,
  id: "oid",
  product_id: "x",
  station_id: "x",
  customer_id: "x",
  version: 1,
  round: 1,
  samples: 0,
  passed: 0,
};
const db = {
  products: [item],
  stations: [item],
  customers: [item],
  orders: [order],
  operators: [{ id: "u", login: "op" }],
};
const detail = (status: string, assigned = true, result?: string) => ({
  order: { ...order, status, assignee_id: assigned ? "u" : null },
  events: [
    {
      actor: "boss",
      seq: 1,
      at: now,
      status,
      action: "create",
      assignee: assigned ? "op" : null,
    },
  ],
  inspections: result
    ? [
        {
          round: 1,
          result,
          actor: result === "OK" ? "qc" : null,
          inspected_at: now,
        },
      ]
    : [],
});
const fill = (name: string, value: string) =>
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
const idle = () =>
  waitFor(() =>
    expect(document.querySelector("main")?.getAttribute("aria-busy")).toBe(
      "false",
    ),
  );
async function click(name: string | RegExp) {
  fireEvent.click(await screen.findByRole("button", { name }));
  await idle();
}
async function start(responses: unknown[], role = "admin") {
  const queue = [{ ...boss, role }, ...responses];
  const fetch = vi.fn(async () => {
    const value = queue.shift();
    if (value === undefined) throw Error("unexpected request");
    return new Response(JSON.stringify(value), {
      status: typeof value === "number" ? value : 200,
    });
  });
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  if (role === "admin") {
    await screen.findByText("工單列表");
    await idle();
  } else await click("工單工作台");
  return fetch;
}
afterEach(() => {
  cleanup();
  localStorage.clear();
  history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
it("creates, edits, assigns and progresses an order", async () => {
  const sequence = (s: string, assigned = true, result?: string) => [
    order,
    db,
    detail(s, assigned, result),
  ];
  const fetch = await start([
    db,
    ...sequence("pending", false),
    ...sequence("pending", false),
    ...sequence("pending"),
    ...sequence("running"),
    ...sequence("waiting"),
    ...sequence("waiting", true, "OK"),
    ...sequence("completed"),
    db,
    detail("completed"),
    [boss],
  ]);
  fill("搜尋工單", "missing");
  expect(screen.getByText("目前沒有符合條件的工單。")).toBeTruthy();
  fill("搜尋工單", "PT1");
  fill("工單狀態", "pending");
  await click("新增工單");
  fill("工單號碼", "W-1");
  for (const name of ["產品", "工站", "客戶"]) fill(name, "x");
  fill("交期（本機時間）", "2027-01-01T17:00");
  await click("儲存工單");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/orders",
    expect.objectContaining({ method: "POST" }),
  );
  await click("編輯工單");
  await click("返回");
  await click("編輯工單");
  fill("數量", "42");
  await click("儲存工單");
  fill("選擇作業員", "u");
  await click("派工");
  await click("開工");
  await click("送檢");
  await click("記錄一筆");
  await click("確認完成");
  await click("更新紀錄");
  expect(screen.getByRole("heading", { name: "W-1" })).toBeTruthy();
  await click(/列表/);
  await click("我的帳號");
  expect(screen.getByText("帳號管理")).toBeTruthy();
});
it("rejects NG and exposes only permitted actions", async () => {
  const fetch = await start(
    [
      { ...db, orders: [{ ...order, assignee: "op", passed: 1, samples: 2 }] },
      detail("waiting"),
      {},
      db,
      detail("waiting", true, "NG"),
      {},
      db,
      detail("returned", true, "NG"),
    ],
    "inspector",
  );
  expect(screen.queryByText("主檔")).toBeNull();
  await click(/W-1/);
  fill("檢測結果", "NG");
  fill("瑕疵代碼", "scratch");
  await click("記錄一筆");
  expect(screen.queryByText("確認完成")).toBeNull();
  fill("原因", "polish");
  await click("退回重工");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/orders/oid/actions",
    expect.objectContaining({ method: "POST" }),
  );
  expect(screen.queryByText("開工")).toBeNull();
});
it("cancels with reason and updates master records", async () => {
  const fetch = await start([
    db,
    detail("returned"),
    {},
    db,
    detail("cancelled"),
    db,
    {},
    db,
    {},
    db,
    db,
  ]);
  await click(/W-1/);
  fill("原因", "stop");
  await click("取消工單");
  await click("主檔");
  await click("工站");
  fill("搜尋主檔", "missing");
  expect(screen.queryByText("編輯")).toBeNull();
  fill("搜尋主檔", "PT1");
  expect(screen.getByText("引用工單 · 1")).toBeTruthy();
  await click("編輯");
  await click("取消編輯");
  fill("代碼", "X3");
  fill("名稱", "drill");
  await click("儲存主檔");
  await click("編輯");
  fireEvent.click(screen.getByLabelText("啟用"));
  await click("儲存主檔");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/masters/stations",
    expect.objectContaining({
      method: "PUT",
      body: expect.stringContaining('"active":false'),
    }),
  );
  await click("工單");
});
it("rotates only after confirmation, clears the secret and pages through audit records", async () => {
  const records = Array.from({ length: 100 }, (_, id) => ({
    id,
    actor: "system",
    actor_login: id ? "chief" : null,
    at: now,
    action: "edit",
    entity: "products",
  }));
  await start([
    db,
    [],
    { token: "issued" },
    [{ prefix: "abc" }, { prefix: "xyz", valid_until: now }],
    {},
    [],
    records,
    [],
    records,
  ]);
  vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValue(true);
  await click("AOI 金鑰");
  await click("產生或輪替");
  expect(screen.queryByText("issued")).toBeNull();
  await click("產生或輪替");
  expect(screen.getByText("issued")).toBeTruthy();
  await click("全部撤銷");
  expect(screen.queryByText("issued")).toBeNull();
  await click("稽核");
  await click("下一頁");
  await click("上一頁");
  expect(screen.getAllByText(/products \/ edit/)).toHaveLength(100);
});
it("identifies the affected account separately from the actor", async () => {
  await start([
    db,
    [
      {
        id: 1,
        actor_login: "chief",
        entity: "users",
        at: now,
        action: "insert",
        target_login: "operator07",
        target: "user-id",
      },
    ],
  ]);
  await click("稽核");
  expect(screen.getByText("operator07 · user-id")).toBeTruthy();
});
it("retries a failed load and hides actions for operators", async () => {
  await start([409, db, detail("running")], "operator");
  expect(screen.getByRole("alert").textContent).toContain("更新紀錄");
  await click("重新載入");
  await click(/W-1/);
  expect(screen.queryByText("取消工單")).toBeNull();
  expect(screen.getByText("送檢")).toBeTruthy();
});

const dated = { ...db, today: "2026-12-08", page: 1, more: true };
const readyJob = { id: "batch", state: "ready" };
it("validates files, exposes issues and requires explicit confirmation", async () => {
  const fetch = await start([
    db,
    dated,
    { id: "bad", state: "queued" },
    {
      ...readyJob,
      result: {
        issues: [{ code: "CSV_INVALID_ENCODING", row: 1, column: "" }],
      },
    },
    {
      ...readyJob,
      result: { count: 1, issues: [], preview: [{ code: "001", name: "軸" }] },
    },
    {},
  ]);
  await click("匯入中心");
  fill("匯入類別", "orders");
  expect(screen.getByText(/order_no,product/)).toBeTruthy();
  fill("匯入類別", "products");
  const input = screen.getByLabelText(/檔案/) as HTMLInputElement;
  fireEvent.change(input, {
    target: { files: [new File(["code,name"], "sample.csv")] },
  });
  fireEvent.submit(input.form!);
  await idle();
  await click(/更新進度/);
  expect(screen.getByText(/CSV_INVALID_ENCODING/)).toBeTruthy();
  expect(screen.queryByText("確認匯入")).toBeNull();
  fireEvent.submit(input.form!);
  await idle();
  expect(screen.getByText("001 · 軸")).toBeTruthy();
  await click("確認匯入");
  expect(screen.getByText("已完成匯入")).toBeTruthy();
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/jobs/batch/confirm",
    expect.objectContaining({ method: "POST" }),
  );
});
it("reads a snapshot, downloads the same result and opens its order", async () => {
  const group = [
    { label: "AB", ng: 1, samples: 2, yield_pct: 50, defect_pct: 50 },
  ];
  const snapshot = {
    summary: [
      {
        start: "2026-12-01",
        end: "2026-12-08",
        zone: "Asia/Taipei",
        as_of: now,
        yield_pct: 50,
        on_time_pct: null,
        passed: 1,
        samples: 2,
        on_time: 0,
        eligible: 0,
      },
    ],
    trend: group,
    stations: group,
    products: [],
    details: [
      {
        order_no: "W-1",
        order_id: "oid",
        status: "cancelled",
        result: "NG",
        round: 1,
      },
    ],
  };
  const fetch = await start([
    db,
    dated,
    { ...readyJob, result: snapshot },
    detail("cancelled"),
  ]);
  await click("品質報表");
  await click("產生報表");
  expect(screen.getAllByText("50.00%")).toHaveLength(3);
  expect(screen.getAllByText("無資料")).toHaveLength(2);
  expect(screen.getAllByRole("link").at(-1)?.getAttribute("href")).toBe(
    "/api/v1/jobs/batch/csv/details",
  );
  await click(/W-1/);
  expect(fetch).toHaveBeenCalledWith("/api/v1/orders/oid", expect.anything());
});
it("requests server pages with date, station and status filters", async () => {
  const fetch = await start([
    dated,
    dated,
    { ...dated, page: 2, more: false },
    dated,
  ]);
  fill("篩選工站", "x");
  fill("交期起日", "2026-12-01");
  fill("交期迄日", "2026-12-31");
  fill("工單狀態", "pending");
  await click("查詢全部頁面");
  await click("下一頁");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/factory?page=2&q=&status=pending&station=x&start=2026-12-01&end=2026-12-31",
    expect.anything(),
  );
  await click("上一頁");
});

it("keeps import codes in Chinese and translates the same preview in English", async () => {
  const issues = [
    { row: 4, column: "code", code: "DUPLICATE" },
    { row: 5, column: "name", code: "UNKNOWN_ISSUE" },
  ];
  await start([db, dated, { ...readyJob, result: { issues } }]);
  await click("匯入中心");
  const input = document.querySelector<HTMLInputElement>('input[type="file"]')!;
  fireEvent.submit(input.form!);
  await idle();
  expect(screen.getByText(/#4 code · DUPLICATE — 請移除重號或改用新代碼/)).toBeTruthy();
  await click("English");
  expect(screen.getByText(/#4 code · Duplicate code/)).toBeTruthy();
  expect(screen.getByText(/#5 name · Import error/)).toBeTruthy();
  expect(screen.queryByText(/DUPLICATE|UNKNOWN_ISSUE/)).toBeNull();
});

it("shows English import validation, file selection and job errors", async () => {
  const fetch = await start([
    db, dated,
    {
      ...readyJob,
      result: {
        issues: [
          { row: 3, column: "code", code: "INVALID" },
          { row: 4, column: "code", code: "DUPLICATE" },
          { row: 5, column: "name", code: "INVALID_CELL" },
        ],
      },
    },
    { id: "failed", state: "failed" },
  ]);
  await click("English");
  await click("Import");
  const input = screen.getByLabelText(/File · CSV/) as HTMLInputElement;
  expect(screen.getByText(/No file selected/)).toBeTruthy();
  const file = new File(["x"], "demo.xlsx");
  fireEvent.change(input, { target: { files: [file] } });
  // jsdom builds FormData from its native file list, ignoring fireEvent's override.
  vi.spyOn(FormData.prototype, "get").mockReturnValue(file);
  expect(screen.getByText(/demo.xlsx/)).toBeTruthy();
  fireEvent.submit(input.form!);
  await idle();
  expect(fetch).toHaveBeenCalledWith(expect.stringContaining("fmt=xlsx"), expect.anything());
  expect(screen.getByText(/Invalid value.*Check required fields/)).toBeTruthy();
  expect(screen.getByText(/#4 code · Duplicate code/)).toBeTruthy();
  expect(screen.getByText(/Invalid cell.*Enter a non-empty value/)).toBeTruthy();
  expect(screen.queryByText(/INVALID|DUPLICATE/)).toBeNull();
  fireEvent.submit(input.form!);
  await idle();
  expect(screen.getByText(/Processing failed/)).toBeTruthy();
  fireEvent.change(input, { target: { files: [] } });
  expect(screen.getByText(/No file selected/)).toBeTruthy();
});

it("keeps an invalid English local due date out of the API", async () => {
  const fetch = await start([db, order, db, detail("pending")]);
  await click("English");
  await click("New order");
  const product = screen.getByLabelText("Products") as HTMLSelectElement;
  fireEvent.invalid(product);
  expect(product.validationMessage).toContain("required");
  fireEvent.input(product, { target: { value: "x" } });
  expect(product.validationMessage).toBe("");
  fill("Order no.", "DEMO-1");
  fill("Stations", "x");
  fill("Customers", "x");
  for (const invalid of ["bad date", "2027-02-30 17:00"]) {
    fill("Due (local time)", invalid);
    fireEvent.submit(product.form!);
    await idle();
    expect(screen.getByRole("alert").textContent).toContain("dates");
  }
  fill("Due (local time)", "2027-02-28 17:00");
  await click("Save order");
  expect(fetch).toHaveBeenCalledWith("/api/v1/orders", expect.anything());
});

it("translates the order filters, overdue status and an unavailable service", async () => {
  await start([{ ...dated, orders: [{ ...order, due_at: "2001-01-01T00:00:00Z" }] }, 503]);
  await click("English");
  expect(screen.getByText("Overdue")).toBeTruthy();
  await click("Search");
  expect(screen.getByRole("alert").textContent).toContain("connection");
});
