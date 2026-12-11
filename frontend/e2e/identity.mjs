import { english } from "./english.mjs";
import { factory } from "./factory.mjs";
import { chromium } from "playwright";
import { spawn, execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { createServer } from "node:net";
import assert from "node:assert/strict";

if (
  process.env.APP_ENV !== "test" ||
  !["DATABASE_URL", "MIGRATION_URL"].every((k) =>
    process.env[k]?.endsWith("/yolab_workorder_test"),
  )
)
  throw Error("Dedicated test database required");
for (const port of [8000, 9100, 5173]) {
  await new Promise((ok, fail) => {
    const probe = createServer();
    probe.once("error", fail);
    probe.listen(port, "127.0.0.1", () => probe.close(ok));
  });
}
const token = randomBytes(32).toString("hex");
const screenshots = resolve("../frontend/test-results");
mkdirSync(screenshots, { recursive: true });
const runtime = { ...process.env };
delete runtime.MIGRATION_URL;
const webEnv = { ...runtime };
delete webEnv.DATABASE_URL;
delete webEnv.METRICS_TOKEN;
const id = "smoke-" + randomBytes(6).toString("hex");
const pw = execFileSync(
  "python",
  [
    "-m",
    "yolab_workorder.cli",
    "create-tenant",
    "--slug",
    id,
    "--admin",
    "chief",
  ],
  { encoding: "utf8", windowsHide: true },
).trim();
const api = spawn("python", ["-m", "yolab_workorder.server"], {
  env: { ...runtime, METRICS_TOKEN: token },
  stdio: "inherit",
  windowsHide: true,
});
const worker = spawn("python", ["-m", "yolab_workorder.worker"], {
  env: runtime,
  stdio: "inherit",
  windowsHide: true,
});
const web = spawn(process.execPath, ["node_modules/vite/bin/vite.js"], {
  cwd: "../frontend",
  env: webEnv,
  stdio: "inherit",
  windowsHide: true,
});
let browser;
try {
  browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({
    viewport: { width: 1280, height: 820 },
  });
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => console.error(e.message));
  for (const url of ["http://127.0.0.1:8000/ready", "http://127.0.0.1:5173"]) {
    for (let i = 0; i < 60; i++) {
      if (
        await fetch(url)
          .then((r) => r.ok)
          .catch(() => false)
      )
        break;
      if (i === 59) throw Error("Service did not start: " + url);
      await new Promise((r) => setTimeout(r, 250));
    }
  }
  const metrics = "http://127.0.0.1:9100/metrics";
  assert.equal((await fetch("http://127.0.0.1:8000/metrics")).status, 404);
  assert.equal((await fetch(metrics)).status, 401);
  assert.equal(
    (await fetch(metrics, { headers: { authorization: "Bearer wrong" } }))
      .status,
    401,
  );
  const authorized = await fetch(metrics, {
    headers: { authorization: "Bearer " + token },
  });
  assert.equal(authorized.status, 200);
  assert.match(await authorized.text(), /http_requests_total/);
  console.log("Real ports: 8000/metrics 404; 9100/metrics 401, 401, 200");
  await page.goto("http://127.0.0.1:5173");
  const submit = page.getByRole("button", { name: "登入", exact: true });
  await submit.waitFor();
  await page.screenshot({ path: resolve(screenshots, "m1-login.png") });
  async function login(pass) {
    await page.getByLabel("公司代碼").fill(id);
    await page.getByLabel("帳號", { exact: true }).fill("chief");
    await page.getByLabel("密碼", { exact: true }).fill(pass);
    await submit.click();
  }
  await login(pw);
  const newpw = randomBytes(18).toString("hex");
  await page.getByLabel(/新密碼/).fill(newpw);
  await page.getByText("儲存密碼").click();
  await login(newpw);
  await page.getByRole("heading",{name:"工單列表"}).waitFor();
  await page.getByRole("button",{name:"我的帳號",exact:true}).click();
  await page.locator("article").waitFor();
  await page.setViewportSize({ width: 360, height: 800 });
  await page.getByLabel("帳號", { exact: true }).fill("line01");
  await page.getByText("新增帳號").click();
  await page.locator("article").nth(1).waitFor();
  await page.getByText("修改密碼").click();
  await page.getByText("返回").click();
  for (let width of [360, 768, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    if (
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      )
    )
      throw Error("overflow " + width);
  }
  await page.setViewportSize({ width: 360, height: 800 });
  assert.equal(await page.locator("code").count(), 0);
  await page.screenshot({
    path: resolve(screenshots, "m1-accounts.png"),
    fullPage: true,
  });
  await factory(page, screenshots);
  await page.getByText("登出").click();
  await submit.waitFor();
  console.log(
    "Chrome login / forced password / admin creation / 360 768 1280 / logout OK",
  );
  const [company, password] = execFileSync("python", ["tests/browser_seed.py"], {
    encoding: "utf8",
    windowsHide: true,
  }).trim().split(" ");
  await english(browser, company, password, screenshots, true);
} finally {
  await browser?.close();
  worker.kill();
  web.kill();
  api.kill();
}
