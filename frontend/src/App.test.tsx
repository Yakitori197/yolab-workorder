import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import App from "./App";

const boss = {
  login: "chief",
  id: "1",
  role: "admin",
  csrf: "anti-forgery",
  restricted: false,
  active: true,
};
const worker = { ...boss, login: "lee", id: "2", role: "operator" };
const emptyFloor = {
  orders: [],
  products: [],
  stations: [],
  customers: [],
  operators: [],
};
const people = [boss, worker];
function mock(...queue: unknown[]) {
  const fetch = vi.fn(async () => {
    const payload = queue.shift();
    if (payload === undefined) throw new Error("Unexpected request");
    return new Response(JSON.stringify(payload), {
      status: typeof payload === "number" ? payload : 200,
    });
  });
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  return fetch;
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
  history.replaceState(null, "", "/");
});
const click = async (name: string) => {
  fireEvent.click(await screen.findByRole("button", { name }));
};
const fill = (name: string, value: string) =>
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
const idle = async () =>
  waitFor(() =>
    expect(document.querySelector("main")?.getAttribute("aria-busy")).toBe(
      "false",
    ),
  );
it.each([false, true])(
  "signs in, changes language, logs out %s",
  async (en) => {
    const fetch = mock(401, worker, { ok: true });
    await idle();
    if (en) await click("English");
    fill(en ? "Company code" : "公司代碼", "demo");
    fill(en ? "Login" : "帳號", "lee");
    fill(en ? "Password" : "密碼", "test");
    await click(en ? "Sign in" : "登入");
    expect(
      await screen.findByText(en ? "Signed in" : "已登入工作站"),
    ).toBeTruthy();
    await click(en ? "Sign out" : "登出");
    await screen.findByLabelText(en ? "Company code" : "公司代碼");
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/v1/logout",
      expect.objectContaining({
        headers: expect.objectContaining({ "X-CSRF-Token": "anti-forgery" }),
      }),
    );
  },
);
it.each([true, false])(
  "requires new password before access %s",
  async (restricted) => {
    mock(
      { ...boss, restricted },
      ...(restricted ? [] : [emptyFloor, emptyFloor]),
      {
        ok: true,
      },
    );
    await idle();
    if (!restricted) {
      await click("修改密碼");
      await click("返回");
      await click("修改密碼");
      fill("目前密碼", "current");
    }
    expect(screen.queryByText("帳號管理")).toBeNull();
    fill("新密碼（12–128 字）", "safe-long-test-value");
    await click("儲存密碼");
    await screen.findByRole("alert");
    expect(screen.getByText("密碼已更新，請重新登入。")).toBeTruthy();
  },
);
it("manages accounts with CSRF and explicit reset confirmation", async () => {
  const fetch = mock(
    boss,
    emptyFloor,
    people,
    { temporary: "one-time" },
    people,
    { temporary: "new-key" },
    {},
    [boss, { ...worker, active: false }],
    {},
    people,
    {},
    people,
    {},
  );
  await idle();
  await screen.findByText("工單列表");
  await click("我的帳號");
  await screen.findByText("帳號管理");
  fill("帳號", "jun");
  fill("角色", "inspector");
  await click("新增帳號");
  await screen.findByText("one-time");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/users",
    expect.objectContaining({
      body: JSON.stringify({ login: "jun", role: "inspector" }),
    }),
  );
  const confirm = vi
    .spyOn(window, "confirm")
    .mockReturnValueOnce(false)
    .mockReturnValue(true);
  const reset = screen.getAllByText("重設密碼")[1];
  fireEvent.click(reset);
  expect(confirm).toHaveBeenCalledOnce();
  fireEvent.click(reset);
  await screen.findByText("new-key");
  fireEvent.click(screen.getAllByText("停用")[1]);
  await click("啟用");
  await idle();
  fill("角色 lee", "supervisor");
  await idle();
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/users/2",
    expect.objectContaining({
      method: "PATCH",
      body: JSON.stringify({ role: "supervisor", active: true }),
    }),
  );
  fill("角色 chief", "operator");
  await screen.findByText("登入工作站");
});
it.each([401, 403, 409, 422, 429, 503])(
  "shows a safe error %i",
  async (code) => {
    mock(401, code);
    await idle();
    fireEvent.submit(screen.getByLabelText("公司代碼").closest("form")!);
    expect((await screen.findByRole("alert")).textContent).toBeTruthy();
  },
);


it("uses the requested language, remembers changes and validates English fields", async () => {
  history.replaceState(null, "", "/?lang=en");
  mock(401);
  await idle();
  const login = screen.getByLabelText("Login") as HTMLInputElement;
  fireEvent.invalid(login);
  expect(login.validationMessage).toBe("This field is required.");
  fireEvent.input(login, { target: { value: "!" } });
  fireEvent.invalid(login);
  expect(login.validationMessage).toContain("format");
  expect(localStorage.getItem("lang")).toBe("en");
  await click("Chinese");
  expect(location.search).toBe("?lang=zh");
  expect(localStorage.getItem("lang")).toBe("zh");
  expect(document.title).toBe("YoLab 工單與品檢");
});

it("keeps the language switch usable when storage is blocked", async () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error(); });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error(); });
  mock(401);
  await idle();
  await click("English");
  expect(document.documentElement.lang).toBe("en");
});

it("uses stored English for errors and honors an explicit Chinese URL", async () => {
  localStorage.setItem("lang", "en");
  mock(401, 401);
  await idle();
  fireEvent.submit(screen.getByLabelText("Company code").closest("form")!);
  expect((await screen.findByRole("alert")).textContent).toContain("credentials");
  cleanup();
  history.replaceState(null, "", "/?lang=zh");
  mock(401);
  await idle();
  const company = screen.getByLabelText("公司代碼") as HTMLInputElement;
  fireEvent.invalid(company);
  expect(company.validity.customError).toBe(false);
});
