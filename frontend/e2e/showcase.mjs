// Capture the protected local Demo after scripts/demo.py prints its Accounts path.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const credentials = readFileSync(process.env.DEMO_CREDENTIALS_FILE, "utf8");
const account = credentials
  .split(/\r?\n/)
  .find((line) => line.startsWith("demo admin "));
assert.ok(account, "Expected a seeded Demo admin");
const browser = await chromium.launch({ channel: "chrome" });
try {
  const desktop = { width: 1280, height: 850 },
    mobile = { width: 375, height: 812 };
  const page = await browser.newPage({ viewport: desktop, locale: "zh-TW" });
  const hit = (name) => page.getByRole("button", { name, exact: true }).click();
  const shot = (name) =>
    page.screenshot({
      path: fileURLToPath(
        new URL("../../docs/screenshots/m4-" + name + ".png", import.meta.url),
      ),
      fullPage: true,
    });
  const color = (element) =>
    element.evaluate((node) => getComputedStyle(node).color);
  async function brand() {
    assert.equal(await color(page.locator("header strong")), "rgb(0, 0, 0)");
    const logo = page.locator("header img[alt=YoLab]");
    await logo.waitFor();
    const [width, height, natural, overflow] = await logo.evaluate((img) => [
      img.clientWidth,
      img.clientHeight,
      img.naturalWidth,
      document.documentElement.scrollWidth - innerWidth,
    ]);
    assert.deepEqual([width, height, natural, overflow], [34, 34, 1177, 0]);
  }
  await page.goto("http://127.0.0.1:5173");
  await page.getByLabel("公司代碼").fill("demo");
  await page.getByLabel("帳號", { exact: true }).fill("admin");
  await page.getByLabel("密碼", { exact: true }).fill(account.split(" ")[2]);
  await hit("登入");
  await page.getByRole("heading", { name: "工單列表" }).waitFor();
  assert.equal(await page.locator(".ticket").count(), 6);
  await brand();
  assert.equal(
    await page.locator("link[rel=icon]").getAttribute("href"),
    "/yolab-logo.png",
  );
  assert.equal(await color(page.locator(".ticket b").first()), "rgb(20, 33, 31)");
  await shot("orders");
  const data = await (
    await page.request.get("http://127.0.0.1:5173/api/v1/factory")
  ).json();
  const due = data.orders.find((x) => x.order_no === "WO-005").due_at;
  await page.setViewportSize(mobile);
  await page.locator(".ticket").filter({ hasText: "WO-005" }).click();
  await page.getByLabel("檢測結果").waitFor();
  await brand();
  await shot("inspection");
  await hit("English");
  await brand();
  for (const label of ["Product", "Station", "Customer"])
    await page
      .locator("dt")
      .filter({ hasText: new RegExp("^" + label + "$") })
      .waitFor();
  const formatted = await page.evaluate(
    (s) =>
      new Date(s).toLocaleString("en-US", {
        dateStyle: "short",
        timeStyle: "short",
      }),
    due,
  );
  await page.locator("dd").filter({ hasText: formatted }).waitFor();
  await hit("Chinese");
  await page.setViewportSize(desktop);
  await hit("品質報表");
  const begin = new Date(data.today + "T12:00:00Z");
  begin.setUTCDate(begin.getUTCDate() - 14);
  await page.getByLabel("起日").fill(begin.toISOString().slice(0, 10));
  await hit("產生報表");
  const metrics = page.locator(".metrics");
  await metrics.getByText("66.67%", { exact: true }).waitFor();
  await metrics.getByText("84.62%", { exact: true }).waitFor();
  assert.match(await metrics.innerText(), /11 \/ 13/);
  assert.match(await metrics.innerText(), /2 \/ 3/);
  assert.equal(
    await page
      .locator(".breakdowns section")
      .first()
      .locator(".measure")
      .count(),
    5,
  );
  for (const figure of await metrics.locator("strong").all())
    assert.equal(await color(figure), "rgb(16, 88, 69)");
  await shot("report");
  await page.setViewportSize(mobile);
  await hit("匯入中心");
  await page.locator("input[type=file]").setInputFiles({
    name: "精密零件.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("code,name\nRING-042,精密定位環\n"),
  });
  await hit("檢查檔案");
  await page.getByText(/DUPLICATE/).waitFor();
  await brand();
  await shot("import");
  console.log(
    "Demo Chrome OK: desktop, 375px, English dates and detail labels, four captures, yield 84.62%, on time 66.67%",
  );
} finally {
  await browser.close();
}
