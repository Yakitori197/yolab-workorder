import { useEffect, useState, type FormEvent } from "react";

const roles = ["admin", "supervisor", "operator", "inspector"] as const;
type Role = (typeof roles)[number];
type User = { id: string; login: string; role: Role; active: boolean };
type Me = User & { restricted: boolean; csrf: string };
type Secret = { temporary: string };
type Fields = Record<string, string>;
const names = {
  admin: "管理者",
  supervisor: "主管",
  operator: "作業員",
  inspector: "品檢員",
};
const fields = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget)) as Fields;
};

import Factory from "./Factory";
export default function App() {
  const [floor, workspace] = useState(false);
  const [en, language] = useState(() => {
    const requested = new URLSearchParams(location.search).get("lang");
    if (requested === "en" || requested === "zh") return requested === "en";
    try {
      return localStorage.getItem("lang") === "en";
    } catch {
      return false;
    }
  });
  const [me, identify] = useState<Me | null>(null);
  const [people, list] = useState<User[]>([]);
  const [changing, change] = useState(false);
  const [message, notify] = useState("");
  const [secret, reveal] = useState("");
  const [busy, wait] = useState(true);
  const t = (zh: string, english: string) => (en ? english : zh);
  const label = (role: Role) =>
    t(names[role], role === "admin" ? "Administrator" : role[0].toUpperCase() + role.slice(1));
  const reset = () => {
    identify(null);
    workspace(false);
    list([]);
    reveal("");
    change(false);
  };

  async function call<T>(
    path: string,
    method = "GET",
    body?: object,
  ): Promise<T> {
    const response = await fetch("/api/v1/" + path, {
      method,
      headers: {
        "Content-Type":
          body instanceof File
            ? "application/octet-stream"
            : "application/json",
        "X-CSRF-Token": me?.csrf ?? "",
      },
      body: body instanceof File ? body : JSON.stringify(body),
    });
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  async function run(action: () => Promise<void>, initial = false) {
    wait(true);
    notify("");
    reveal("");
    try {
      await action();
    } catch (error) {
      const code = (error as Error).message;
      if (code === "401") reset();
      if (!initial || code !== "401")
        notify(
          floor && !changing
            ? ((
                {
                  "413": t(
                    "檔案過大，匯入上限為 5 MiB。",
                    "Upload limit is 5 MiB.",
                  ),
                  "404": t("找不到可存取的資料。", "Record unavailable."),
                  "409": t(
                    "資料已變更、狀態不符或單號重複，請更新紀錄。",
                    "Refresh the record and check the status or duplicate order number.",
                  ),
                  "422": t(
                    "請檢查代碼、日期與必填欄位。",
                    "Check codes, dates and required fields.",
                  ),
                  "401": t(
                    "登入已逾時，請重新登入。",
                    "Session expired. Sign in again.",
                  ),
                } as Fields
              )[code] ??
                t(
                  "操作失敗，請確認權限與連線。",
                  "Check permissions and connection.",
                ))
            : ((
                {
                  "401": t(
                    "請確認公司代碼、帳號和密碼後重新登入。",
                    "Check your credentials and sign in again.",
                  ),
                  "403": t(
                    "請確認權限或目前密碼。",
                    "Check permissions or current password.",
                  ),
                  "409": t(
                    "帳號已存在，或無法移除最後一位管理者。",
                    "Duplicate account or last administrator.",
                  ),
                  "422": t(
                    "請檢查帳號格式，密碼須至少 12 字且避免常見密碼。",
                    "Check the login and choose an uncommon password of at least 12 characters.",
                  ),
                  "429": t(
                    "登入次數過多，請稍後再試。",
                    "Too many attempts. Try later.",
                  ),
                } as Fields
              )[code] ??
                t(
                  "連線失敗，請稍後再試。",
                  "Connection failed. Please retry.",
                )),
        );
    } finally {
      wait(false);
    }
  }
  async function enter(session: Me) {
    identify(session);
    workspace(session.role === "admin" && !session.restricted);
  }
  useEffect(() => {
    void run(async () => enter(await call<Me>("me")), true);
  }, []);
  useEffect(() => {
    document.documentElement.lang = en ? "en" : "zh-Hant";
    document.title = en ? "YoLab Work orders & quality" : "YoLab 工單與品檢";
    try {
      localStorage.setItem("lang", en ? "en" : "zh");
    } catch {
      // The URL remains usable when browser storage is blocked.
    }
  }, [en]);

  function access(user: User, role: Role, active: boolean) {
    void run(async () => {
      await call("users/" + user.id, "PATCH", { role, active });
      if (user.id === me?.id) reset();
      else list(await call<User[]>("users"));
    });
  }
  const picker = (user?: User) => (
    <select
      name="role"
      aria-label={t("角色", "Role") + (user ? " " + user.login : "")}
      defaultValue={user?.role ?? "operator"}
      onChange={(e) => {
        if (user) access(user, e.target.value as Role, user.active);
      }}
    >
      {roles.map((r) => (
        <option value={r} key={r}>
          {label(r)}
        </option>
      ))}
    </select>
  );
  const loginField = (
    <label>
      {t("帳號", "Login")}
      <input
        required
        name="login"
        autoComplete="username"
        pattern="[a-z0-9][a-z0-9_\-]{0,47}"
      />
    </label>
  );
  return (
    <div className="shell">
      <header>
        <strong>
          <img src="/yolab-logo.png" alt="YoLab" width="34" height="34" />
          YoLab
        </strong>
        <span>{t("工單與品檢", "Work orders & quality")}</span>
        <button
          onClick={() => {
            const url = new URL(location.href);
            url.searchParams.set("lang", en ? "zh" : "en");
            history.replaceState(null, "", url);
            language(!en);
            notify("");
          }}
        >
          {t("English", "Chinese")}
        </button>
      </header>
      <main
        aria-busy={busy}
        onInvalidCapture={(event) => {
          const field = event.target;
          if (field instanceof HTMLInputElement || field instanceof HTMLSelectElement) {
            field.setCustomValidity("");
            if (en) {
              field.setCustomValidity(
                field.validity.valueMissing
                  ? "This field is required."
                  : "Check the format or allowed range for this field.",
              );
            }
          }
        }}
        onInputCapture={(event) => {
          const field = event.target;
          if (field instanceof HTMLInputElement || field instanceof HTMLSelectElement)
            field.setCustomValidity("");
        }}
      >
        {message && <p role="alert">{message}</p>}
        {!me ? (
          <section className="gate">
            <div className="drawing" aria-hidden="true">
              <svg
                viewBox="0 0 440 410"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
              >
                <path
                  d="M0 208h440M220 0v410M40 28l360 360M400 28L40 388"
                  strokeDasharray="8 7"
                  opacity=".38"
                />
                <g transform="translate(220 208)">
                  <circle r="150" />
                  <circle r="144" />
                  <circle r="102" />
                  <circle r="77" strokeWidth="5" />
                  <circle r="61" />
                  {Array.from({ length: 8 }, (_, i) => (
                    <g key={i} transform={"rotate(" + i * 45 + ")"}>
                      <circle cy="-124" r="12" />
                      <path d="M-17 -124H17M0 -141v34" />
                    </g>
                  ))}
                  <path
                    d="M-160 -108v-52h52M108 -160h52v52M160 108v52h-52M-108 160h-52v-52"
                    stroke="#a8e7ae"
                    strokeWidth="5"
                  />
                </g>
              </svg>
            </div>
            <form
              onSubmit={(e) => {
                const data = fields(e);
                void run(async () =>
                  enter(await call<Me>("login", "POST", data)),
                );
              }}
            >
              <h1>{t("登入工作站", "Sign in")}</h1>
              <label>
                {t("公司代碼", "Company code")}
                <input required name="company" autoComplete="organization" />
              </label>
              {loginField}
              <label>
                {t("密碼", "Password")}
                <input
                  type="password"
                  required
                  name="password"
                  autoComplete="current-password"
                />
              </label>
              <button disabled={busy} className="primary">
                {t("登入", "Sign in")}
              </button>
            </form>
          </section>
        ) : (
          <fieldset disabled={busy}>
            <nav>
              <b>
                {me.login} · {label(me.role)}
              </b>
              {!me.restricted && !changing && (
                <button
                  onClick={() =>
                    void run(async () => {
                      if (floor && me.role === "admin")
                        list(await call<User[]>("users"));
                      workspace(!floor);
                      reveal("");
                      notify("");
                    })
                  }
                >
                  {floor
                    ? t("我的帳號", "My account")
                    : t("工單工作台", "Shop floor")}
                </button>
              )}
              {!me.restricted && (
                <button
                  onClick={() => {
                    change(!changing);
                    reveal("");
                  }}
                >
                  {changing
                    ? t("返回", "Back")
                    : t("修改密碼", "Change password")}
                </button>
              )}
              <button
                onClick={() =>
                  void run(async () => {
                    await call("logout", "POST");
                    reset();
                  })
                }
              >
                {t("登出", "Sign out")}
              </button>
            </nav>
            {me.restricted || changing ? (
              <form
                className="password"
                onSubmit={(e) => {
                  const data = fields(e);
                  void run(async () => {
                    await call("password", "POST", data);
                    reset();
                    notify(
                      t(
                        "密碼已更新，請重新登入。",
                        "Password saved. Please sign in.",
                      ),
                    );
                  });
                }}
              >
                <h1>{t("設定新密碼", "Set a new password")}</h1>
                {!me.restricted && (
                  <label>
                    {t("目前密碼", "Current password")}
                    <input
                      required
                      name="current"
                      type="password"
                      autoComplete="current-password"
                    />
                  </label>
                )}
                <label>
                  {t("新密碼（12–128 字）", "New password (12–128 characters)")}
                  <input
                    required
                    name="password"
                    type="password"
                    minLength={12}
                    maxLength={128}
                    autoComplete="new-password"
                  />
                </label>
                <button className="primary">
                  {t("儲存密碼", "Save password")}
                </button>
              </form>
            ) : floor ? (
              <Factory role={me.role} t={t} call={call} run={run} />
            ) : me.role === "admin" ? (
              <section>
                <h1>{t("帳號管理", "Accounts")}</h1>
                <form
                  className="add"
                  onSubmit={(e) => {
                    const data = fields(e);
                    void run(async () => {
                      const result = await call<Secret>("users", "POST", data);
                      reveal(result.temporary);
                      list(await call<User[]>("users"));
                    });
                  }}
                >
                  {loginField}
                  {picker()}
                  <button className="primary">
                    {t("新增帳號", "Add account")}
                  </button>
                </form>
                {secret && (
                  <p role="status">
                    {t(
                      "一次性密碼，15 分鐘內有效",
                      "One-time password, valid for 15 minutes",
                    )}{" "}
                    <code>{secret}</code>
                  </p>
                )}
                {people.map((u) => (
                  <article key={u.id}>
                    <b>{u.login}</b>
                    {picker(u)}
                    <button onClick={() => access(u, u.role, !u.active)}>
                      {u.active ? t("停用", "Disable") : t("啟用", "Enable")}
                    </button>
                    <button
                      disabled={u.id === me.id}
                      onClick={() => {
                        if (
                          window.confirm(
                            t(
                              "重設將登出此帳號，確定繼續？",
                              "Reset and sign this user out?",
                            ),
                          )
                        )
                          void run(async () =>
                            reveal(
                              (
                                await call<Secret>(
                                  "users/" + u.id + "/reset",
                                  "POST",
                                )
                              ).temporary,
                            ),
                          );
                      }}
                    >
                      {t("重設密碼", "Reset password")}
                    </button>
                  </article>
                ))}
              </section>
            ) : (
              <h1>{t("已登入工作站", "Signed in")}</h1>
            )}
          </fieldset>
        )}
      </main>
    </div>
  );
}
