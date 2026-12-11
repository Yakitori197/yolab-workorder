import { useState, useEffect, type FormEvent } from "react";
import DataCenter from "./DataCenter";
import "./factory.css";

type Item = { id: string; code: string; name: string; active: boolean };
type Kind = "products" | "stations" | "customers";
type Order = {
  id: string;
  order_no: string;
  quantity: number;
  due_at: string;
  status: string;
  round: number;
  version: number;
  assignee: string | null;
  assignee_id: string | null;
  product_id: string;
  station_id: string;
  customer_id: string;
  passed: number;
  samples: number;
};
export type Data = Record<Kind, Item[]> & {
  page: number;
  more: boolean;
  today: string;
  orders: Order[];
  operators: { id: string; login: string }[];
};
type Key = { slot: string; prefix: string; valid_until: string | null };
type Log = {
  id: string;
  at: string;
  actor: string;
  actor_login: string | null;
  action: string;
  entity: string;
  target: string;
  target_login: string | null;
  before_data: unknown;
  after_data: unknown;
};
type Detail = {
  order: Order;
  events: {
    actor: string;
    action: string;
    seq: number;
    at: string;
    status: string;
    reason: string | null;
    assignee: string | null;
  }[];
  inspections: {
    source: string;
    round: number;
    result: string;
    defect_code: string | null;
    actor: string | null;
    inspected_at: string;
  }[];
};
export type Props = {
  role: string;
  t: (zh: string, en: string) => string;
  call: <T>(path: string, method?: string, body?: object) => Promise<T>;
  run: (fn: () => Promise<void>) => Promise<void>;
};

const kinds = ["products", "stations", "customers"] as const;
const links = {
  products: "product_id",
  stations: "station_id",
  customers: "customer_id",
} as const;
const statuses = [
  "pending",
  "running",
  "waiting",
  "returned",
  "completed",
  "cancelled",
];
function local(s: string) {
  const date = new Date(s);
  return new Date(+date - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
function form(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget)) as Record<
    string,
    string
  >;
}

export default function Factory({ role, t, call, run }: Props) {
  const time = (s: string) =>
    new Date(s).toLocaleString(t("zh-TW", "en-US"), {
      dateStyle: "short",
      timeStyle: "short",
    });
  const admin = role === "admin",
    manager = admin || role === "supervisor",
    quality = admin || role === "inspector";
  const labels: Record<string, string> = {
    products: t("產品", "Products"),
    stations: t("工站", "Stations"),
    customers: t("客戶", "Customers"),
    pending: t("待開工", "Pending"),
    running: t("生產中", "In production"),
    waiting: t("待檢", "Inspection"),
    returned: t("退回", "Returned"),
    completed: t("完成", "Completed"),
    cancelled: t("取消", "Cancelled"),
    create: t("建立", "Created"),
    edit: t("編輯", "Edited"),
    assign: t("派工", "Assign"),
    start: t("開工", "Start"),
    submit: t("送檢", "Submit"),
    complete: t("確認完成", "Complete"),
    return: t("退回重工", "Return"),
    cancel: t("取消工單", "Cancel order"),
    orders: t("工單", "Orders"),
    imports: t("匯入中心", "Import"),
    reports: t("品質報表", "Reports"),
    masters: t("主檔", "Master data"),
    keys: t("AOI 金鑰", "AOI keys"),
    audit: t("稽核", "Audit"),
  };
  const historyLabels: Record<string, string> = {
    assign: t("派工", "Assigned"),
    start: t("開工", "Started"),
    submit: t("送檢", "Sent for inspection"),
    return: t("退回重工", "Returned for rework"),
    cancel: t("取消工單", "Cancelled"),
    complete: t("確認完成", "Completed"),
  };
  const [data, set] = useState<Data>();
  const [tab, select] = useState("orders");
  const [detail, show] = useState<Detail>();
  const [editor, edit] = useState<Order | null>();
  const [kind, choose] = useState<Kind>("products");
  const [item, pick] = useState<Item>();
  const [filter, filterBy] = useState("");
  const [search, find] = useState("");
  const [station, setStation] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const loadPage = (p: number) =>
    run(async () => {
      const params = new URLSearchParams({
        page: String(p),
        q: search,
        status: filter,
      });
      if (station) params.set("station", station);
      if (start) params.set("start", start);
      if (end) params.set("end", end);
      set(await call<Data>("factory?" + params));
    });
  const [query, lookup] = useState("");
  const [ng, defect] = useState(false);
  const [keys, setKeys] = useState<Key[]>([]);
  const [token, secret] = useState("");
  const [audit, logs] = useState<Log[]>([]);
  const [page, offset] = useState(0);
  const [eventId, next] = useState(() => crypto.randomUUID());
  const o = detail?.order;
  const refresh = async (id?: string) => {
    const d = await call<Data>("factory");
    find("");
    filterBy("");
    setStation("");
    setStart("");
    setEnd("");
    set(d);
    show(
      id && d.orders.some((x) => x.id === id)
        ? await call<Detail>("orders/" + id)
        : undefined,
    );
    edit(undefined);
    pick(undefined);
    defect(false);
  };
  const open = (dest: string, p = 0) =>
    run(async () => {
      secret("");
      if (dest === "keys") setKeys(await call<Key[]>("keys"));
      else if (dest === "audit") {
        logs(await call<Log[]>("audit?offset=" + p * 100));
        offset(p);
      } else await refresh();
      select(dest);
    });
  useEffect(() => {
    void open("orders");
  }, []);
  const move = (action: string, extra = {}) =>
    run(async () => {
      await call("orders/" + o!.id + "/actions", "POST", {
        action,
        version: o!.version,
        ...extra,
      });
      await refresh(o!.id);
    });
  const mutateKey = (name: string) => {
    if (
      window.confirm(
        name === "rotate"
          ? t(
              "建立新金鑰？舊金鑰最多保留 10 分鐘。",
              "Issue a key? The prior key remains valid for up to ten minutes.",
            )
          : t("立即撤銷所有金鑰？", "Revoke all keys now?"),
      )
    )
      void run(async () => {
        secret("");
        const r = await call<{ token?: string }>("keys/" + name, "POST");
        secret(r.token ?? "");
        setKeys(await call<Key[]>("keys"));
      });
  };
  if (!data)
    return (
      <button onClick={() => void open("orders")}>
        {t("重新載入", "Reload")}
      </button>
    );
  const master = (order: Order, k: Kind) =>
    data[k].find((m) => m.id === order[links[k]])?.code;
  const matches = data.orders.filter(
    (x) =>
      (!filter || x.status === filter) &&
      [x.order_no, master(x, "products"), master(x, "stations")]
        .join(" ")
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  const results = detail?.inspections.filter((i) => i.round === o?.round) ?? [];
  const bad = results.some((i) => i.result === "NG");
  const dispatchable = o?.status === "pending" || o?.status === "returned";
  const control = (a: string) => (
    <button className="go" onClick={() => void move(a)}>
      {labels[a]}
    </button>
  );
  const reason = (a: string) => (
    <form
      className="inline"
      onSubmit={(e) => {
        const fields = form(e);
        void move(a, fields);
      }}
    >
      <input
        name="reason"
        required
        maxLength={160}
        aria-label={t("原因", "Reason")}
        placeholder={t("填寫原因", "Reason required")}
      />
      <button className="danger">{labels[a]}</button>
    </form>
  );
  return (
    <section className="factory">
      <div className="tabs">
        {[
          "orders",
          ...(manager ? ["masters", "imports", "reports"] : []),
          ...(admin ? ["keys", "audit"] : []),
        ].map((key) => (
          <button
            key={key}
            aria-pressed={tab === key}
            onClick={() => void open(key)}
          >
            {labels[key]}
          </button>
        ))}
      </div>
      {manager && (tab === "imports" || tab === "reports") && (
        <DataCenter
          key={tab}
          report={tab === "reports"}
          {...{ t, call, run, data, labels }}
          inspect={(id) =>
            run(async () => {
              show(await call<Detail>("orders/" + id));
              next(crypto.randomUUID());
              select("orders");
            })
          }
        />
      )}
      {tab === "orders" && editor === undefined && !o && (
        <>
          <div className="bar">
            <h1>{t("工單列表", "Work orders")}</h1>
            {manager && (
              <button className="go" onClick={() => edit(null)}>
                {t("新增工單", "New order")}
              </button>
            )}
          </div>
          <div className="inline order-filters">
            <input
              aria-label={t("搜尋工單", "Search orders")}
              placeholder={t(
                "搜尋單號、料號或工站",
                "Order / part / station",
              )}
              value={search}
              onChange={(e) => find(e.target.value)}
            />
            <select
              aria-label={t("工單狀態", "Status")}
              value={filter}
              onChange={(e) => filterBy(e.target.value)}
            >
              <option value="">{t("全部狀態", "All statuses")}</option>
              {statuses.map((s) => (
                <option value={s} key={s}>
                  {labels[s]}
                </option>
              ))}
            </select>
            <select
              aria-label={t("篩選工站", "Filter station")}
              value={station}
              onChange={(e) => setStation(e.target.value)}
            >
              <option value="">{t("全部工站", "All stations")}</option>
              {data.stations.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code}
                </option>
              ))}
            </select>
            <label>
              {t("交期起日", "Due from")}
              <input
                type={t("date", "text")}
                placeholder={t("", "YYYY-MM-DD")}
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label>
              {t("交期迄日", "Due through")}
              <input
                type={t("date", "text")}
                placeholder={t("", "YYYY-MM-DD")}
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
            <button onClick={() => void loadPage(1)}>
              {t("查詢全部頁面", "Search")}
            </button>
          </div>
          {!matches.length && (
            <p>{t("目前沒有符合條件的工單。", "No matching orders.")}</p>
          )}
          {matches.map((x) => (
            <button
              className="ticket"
              key={x.id}
              onClick={() =>
                void run(async () => {
                  show(await call<Detail>("orders/" + x.id));
                  next(crypto.randomUUID());
                })
              }
            >
              <span>
                <b>{x.order_no}</b>
                <small>
                  {master(x, "products")} · {master(x, "stations")}
                </small>
              </span>
              <span>
                {x.assignee ?? t("未派工", "Unassigned")}
                <small>{time(x.due_at)}</small>
                {!["completed", "cancelled"].includes(x.status) &&
                  Date.parse(x.due_at) < Date.now() && (
                    <b className="late">{t("已逾期", "Overdue")}</b>
                  )}
              </span>
              <span>
                {t("良率", "Yield")}{" "}
                {x.samples
                  ? ((100 * x.passed) / x.samples).toFixed(2) + "%"
                  : "—"}
                <small>
                  OK {x.passed} / {x.samples}
                </small>
              </span>
              <i data-state={x.status}>{labels[x.status]}</i>
            </button>
          ))}
          {(data.more || data.page > 1) && (
            <div className="bar">
              <button
                disabled={data.page === 1}
                onClick={() => void loadPage(data.page - 1)}
              >
                {t("上一頁", "Previous")}
              </button>
              <span>
                {t("頁次", "Page")} {data.page}
              </span>
              <button
                disabled={!data.more}
                onClick={() => void loadPage(data.page + 1)}
              >
                {t("下一頁", "Next")}
              </button>
            </div>
          )}
        </>
      )}
      {tab === "orders" && editor !== undefined && (
        <form
          onSubmit={(e) => {
            const fields = form(e);
            void run(async () => {
              const input = fields.due_at.replace(" ", "T");
              const due = new Date(input);
              if (
                t("zh", "en") === "en" &&
                (Number.isNaN(due.getTime()) || local(due.toISOString()) !== input)
              ) throw new Error("422");
              const saved = await call<Order>(
                editor ? "orders/" + editor.id : "orders",
                editor ? "PUT" : "POST",
                {
                  ...fields,
                  quantity: Number(fields.quantity),
                  due_at: due.toISOString(),
                  ...(editor ? { version: editor.version } : {}),
                },
              );
              await refresh(saved.id);
            });
          }}
        >
          <h1>{editor ? editor.order_no : t("新增工單", "New order")}</h1>
          <div className="grid">
            {!editor && (
              <label>
                {t("工單號碼", "Order no.")}
                <input name="order_no" required maxLength={80} />
              </label>
            )}
            {kinds.map((k) => (
              <label key={k}>
                {labels[k]}
                <select
                  required
                  aria-label={labels[k]}
                  name={links[k]}
                  defaultValue={editor?.[links[k]] ?? ""}
                >
                  <option value="">{t("請選擇", "Select")}</option>
                  {data[k]
                    .filter((m) => m.active)
                    .map((m) => (
                      <option value={m.id} key={m.id}>
                        {m.code} · {m.name}
                      </option>
                    ))}
                </select>
              </label>
            ))}
            <label>
              {t("數量", "Quantity")}
              <input
                required
                type="number"
                name="quantity"
                min="1"
                defaultValue={editor?.quantity ?? 1}
              />
            </label>
            <label>
              {t("交期（本機時間）", "Due (local time)")}
              <input
                required
                type={t("datetime-local", "text")}
                placeholder={t("", "YYYY-MM-DD HH:mm")}
                pattern={t("", "[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}")}
                name="due_at"
                defaultValue={editor ? local(editor.due_at) : ""}
              />
            </label>
          </div>
          <div className="bar">
            <button type="button" onClick={() => edit(undefined)}>
              {t("返回", "Back")}
            </button>
            <button className="go">{t("儲存工單", "Save order")}</button>
          </div>
        </form>
      )}
      {tab === "orders" && editor === undefined && o && detail && (
        <>
          <div className="bar">
            <button
              onClick={() => {
                show(undefined);
                defect(false);
              }}
            >
              ‹ {t("列表", "List")}
            </button>
            <button onClick={() => void run(() => refresh(o.id))}>
              {t("更新紀錄", "Refresh")}
            </button>
          </div>
          <div className="bar">
            <h1>{o.order_no}</h1>
            <i data-state={o.status}>{labels[o.status]}</i>
          </div>
          <dl>
            {kinds.map((k) => (
              <div key={k}>
                <dt>
                  {
                    {
                      products: t("產品", "Product"),
                      stations: t("工站", "Station"),
                      customers: t("客戶", "Customer"),
                    }[k]
                  }
                </dt>
                <dd>{master(o, k)}</dd>
              </div>
            ))}
            <div>
              <dt>{t("數量", "Quantity")}</dt>
              <dd>{o.quantity}</dd>
            </div>
            <div>
              <dt>{t("交期", "Due")}</dt>
              <dd>{time(o.due_at)}</dd>
            </div>
            <div>
              <dt>{t("作業員", "Operator")}</dt>
              <dd>{detail.events.at(-1)?.assignee ?? "—"}</dd>
            </div>
          </dl>
          {manager && o.status === "pending" && (
            <button onClick={() => edit(o)}>
              {t("編輯工單", "Edit order")}
            </button>
          )}
          {manager && dispatchable && (
            <form
              className="inline"
              onSubmit={(e) => void move("assign", form(e))}
            >
              <select
                name="assignee_id"
                aria-label={t("選擇作業員", "Select operator")}
                required
                defaultValue={o.assignee_id ?? ""}
              >
                <option value="">{t("選擇作業員", "Select operator")}</option>
                {data.operators.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.login}
                  </option>
                ))}
              </select>
              <button>{labels.assign}</button>
            </form>
          )}
          {dispatchable &&
            o.assignee_id &&
            role !== "inspector" &&
            control("start")}
          {o.status === "running" && role !== "inspector" && control("submit")}
          {manager && dispatchable && reason("cancel")}
          <h2>
            {t("品檢紀錄", "Inspections")} · {t("輪次", "Round")} {o.round}
          </h2>
          {quality && o.status === "waiting" && (
            <>
              <form
                className="inline"
                onSubmit={(e) => {
                  const fields = form(e);
                  void run(async () => {
                    await call("inspections", "POST", {
                      order_no: o.order_no,
                      round: o.round,
                      event_id: eventId,
                      result: ng ? "NG" : "OK",
                      ...fields,
                    });
                    next(crypto.randomUUID());
                    await refresh(o.id);
                  });
                }}
              >
                <select
                  aria-label={t("檢測結果", "Result")}
                  value={ng ? "NG" : "OK"}
                  onChange={(e) => defect(e.target.value === "NG")}
                >
                  <option>OK</option>
                  <option>NG</option>
                </select>
                {ng && (
                  <input
                    name="defect_code"
                    aria-label={t("瑕疵代碼", "Defect code")}
                    placeholder={t("瑕疵代碼", "Defect code")}
                    required
                  />
                )}
                <button className="go">{t("記錄一筆", "Record")}</button>
              </form>
              {bad
                ? reason("return")
                : results.length > 0 && control("complete")}
            </>
          )}
          {detail.inspections.map((i, n) => (
            <div className="entry" key={n}>
              <b>
                {t("輪次", "Round")} {i.round} ·{" "}
                <span className={i.result === "NG" ? "late" : "pass"}>
                  {i.result} {i.defect_code}
                </span>
              </b>{" "}
              {i.actor ?? "AOI"} <small>{time(i.inspected_at)}</small>
            </div>
          ))}
          <h2>{t("工單歷程", "History")}</h2>
          {detail.events.map((e) => (
            <div className="entry" key={e.seq}>
              <b>
                {e.seq} · {historyLabels[e.action] ?? labels[e.action]}
              </b>{" "}
              {e.actor} · {labels[e.status]} {e.assignee && " · " + e.assignee}{" "}
              {e.reason && <div className="reason">{e.reason}</div>}
              <small>{time(e.at)}</small>
            </div>
          ))}
        </>
      )}
      {tab === "masters" && (
        <>
          <h1>{labels.masters}</h1>
          <div className="bar">
            {kinds.map((k) => (
              <button
                key={k}
                aria-pressed={kind === k}
                onClick={() => {
                  choose(k);
                  lookup("");
                  pick(undefined);
                }}
              >
                {labels[k]}
              </button>
            ))}
          </div>
          <form
            key={item?.id ?? kind}
            className="inline"
            onSubmit={(e) => {
              const fields = form(e);
              const target = e.currentTarget;
              void run(async () => {
                await call("masters/" + kind, "PUT", {
                  ...fields,
                  active: fields.active === "on",
                });
                target.reset();
                await refresh();
              });
            }}
          >
            <label>
              {t("代碼", "Code")}
              <input
                required
                name="code"
                maxLength={80}
                readOnly={!!item}
                defaultValue={item?.code}
              />
            </label>
            <label>
              {t("名稱", "Name")}
              <input
                required
                name="name"
                maxLength={160}
                defaultValue={item?.name}
              />
            </label>
            <label>
              <input
                type="checkbox"
                name="active"
                defaultChecked={item?.active ?? true}
              />
              {t("啟用", "Active")}
            </label>
            <button className="go">{t("儲存主檔", "Save record")}</button>
            {item && (
              <button type="button" onClick={() => pick(undefined)}>
                {t("取消編輯", "Discard")}
              </button>
            )}
          </form>
          <small>
            {t(
              "同代碼將更新既有資料。停用後不可用於新工單。",
              "Matching codes update existing records. Inactive records cannot be used in new orders.",
            )}
          </small>
          <input
            type="search"
            aria-label={t("搜尋主檔", "Search records")}
            placeholder={t("搜尋代碼或名稱", "Code or name")}
            value={query}
            onChange={(e) => lookup(e.target.value)}
          />
          {data[kind]
            .filter((x) =>
              (x.code + " " + x.name)
                .toLowerCase()
                .includes(query.toLowerCase()),
            )
            .map((x) => (
              <div className="entry" key={x.id}>
                <b>{x.code}</b> {x.name}{" "}
                <small>
                  {t("引用工單", "Linked orders")} ·{" "}
                  {data.orders.filter((o) => o[links[kind]] === x.id).length}
                </small>{" "}
                {!x.active && t("已停用", "Inactive")}{" "}
                <button onClick={() => pick(x)}>{t("編輯", "Edit")}</button>
              </div>
            ))}
        </>
      )}
      {tab === "keys" && (
        <>
          <h1>{labels.keys}</h1>
          <div className="bar">
            <button className="go" onClick={() => mutateKey("rotate")}>
              {t("產生或輪替", "Issue or rotate")}
            </button>
            <button className="danger" onClick={() => mutateKey("revoke")}>
              {t("全部撤銷", "Revoke all")}
            </button>
          </div>
          {token && (
            <p role="status">
              {t("只顯示一次，請安全保存。", "Shown once. Store securely.")}{" "}
              <code>{token}</code>
            </p>
          )}
          {keys.map((x) => (
            <div className="entry" key={x.prefix}>
              <b>{x.prefix}…</b>{" "}
              {x.valid_until
                ? t("有效至", "Until") + " " + time(x.valid_until)
                : t("使用中", "Current")}
            </div>
          ))}
        </>
      )}
      {tab === "audit" && (
        <>
          <h1>{t("稽核日誌", "Audit log")}</h1>
          {audit.map((x) => (
            <details key={x.id}>
              <summary>
                {time(x.at)} · {x.actor_login ?? x.actor} · {x.entity} /{" "}
                {x.action}
              </summary>
              <small>
                {x.target_login ? `${x.target_login} · ${x.target}` : x.target}
              </small>
              <pre>
                {JSON.stringify(
                  { before: x.before_data, after: x.after_data },
                  null,
                  2,
                )}
              </pre>
            </details>
          ))}
          <div className="bar">
            <button
              disabled={!page}
              onClick={() => void open("audit", page - 1)}
            >
              {t("上一頁", "Previous")}
            </button>
            <button
              disabled={audit.length < 100}
              onClick={() => void open("audit", page + 1)}
            >
              {t("下一頁", "Next")}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
