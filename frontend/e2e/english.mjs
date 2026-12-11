import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const root = "http://127.0.0.1:5173/";
const sample = fileURLToPath(new URL("../../samples/products-en.csv", import.meta.url));
const cjk = /[\p{Script=Han}\p{Script=Hangul}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Bopomofo}\u3000-\u303f\uff01-\uff60]/u;

function assertEnglish(name, text) {
  const offending = text.split("\n").filter((line) => cjk.test(line));
  assert.equal(offending.length, 0, name + " contains CJK text:\n" + offending.join("\n"));
}

export async function english(browser, company, password, screenshots, submitInspection = false) {
  const desktop = { width: 1280, height: 960 };
  const page = await browser.newPage({ viewport: desktop, locale: "en-US" });
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const hit = (name) => page.getByRole("button", { name, exact: true }).click();
  const heading = (name) => page.getByRole("heading", { name, exact: true }).waitFor();
  const order = (number) => page.locator(".ticket").filter({ hasText: number }).click();
  const check = async (name, capture = false) => {
    await page.locator('main[aria-busy="false"]').waitFor();
    const visible = await page.evaluate(() => document.body.innerText);
    assertEnglish(name, visible);
    const hints = await page.locator("input,select,button").evaluateAll((elements) =>
      elements.map((el) => [el.placeholder, el.getAttribute("aria-label"), el.title].join(" ")).join("\n"),
    );
    assertEnglish(name + " control labels", hints);
    assert.equal(await page.evaluate(() => document.documentElement.lang), "en");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, name);
    const logo = page.locator('header img[alt="YoLab"]');
    assert.ok(await logo.evaluate((img) => img.naturalWidth && img.clientWidth === 34));
    if (capture) {
      await page.mouse.move(1, 1);
      const path = resolve(screenshots, "en-" + name + ".png");
      if (name === "report") {
        const height = await page.locator(".breakdowns").evaluate((el) =>
          Math.ceil(el.getBoundingClientRect().bottom + window.scrollY + 12));
        await page.screenshot({ path, clip: { x: 0, y: 0, width: desktop.width, height },
          fullPage: true });
      } else {
        await page.screenshot({ path, fullPage: true });
      }
    }
    console.log("English / no CJK:", name);
  };

  // Check the title while React is still waiting for its entry module.
  const initialTitles = [];
  const beforeRender = async (route) => {
    await page.locator("#root").waitFor({ state: "attached" });
    initialTitles.push(await page.title());
    await route.continue();
  };
  await page.route("**/src/main.tsx", beforeRender);
  await page.goto(root + "?lang=en");
  await heading("Sign in");
  await check("login");
  await hit("Sign in");
  assert.equal(await page.getByLabel("Company code").evaluate((el) => el.validationMessage),
    "This field is required.");
  await page.goto(root);
  await heading("Sign in");
  await page.unroute("**/src/main.tsx", beforeRender);
  assert.deepEqual(initialTitles, Array(2).fill("YoLab Work orders & quality"));
  await page.getByLabel("Company code").fill(company);
  await page.getByLabel("Login", { exact: true }).fill("admin");
  await page.getByLabel("Password", { exact: true }).fill(password);
  await hit("Sign in");
  await heading("Work orders");
  assert.equal(await page.locator(".ticket").count(), 6);
  await check("orders", true);

  await hit("New order");
  await page.getByLabel("Order no.").waitFor();
  await check("order form");
  await hit("Back");
  const search = page.getByLabel("Search orders");
  await search.fill("NO-MATCH");
  await page.getByText("No matching orders.").waitFor();
  await check("empty search");
  await search.clear();
  await order("WO-002");
  await heading("History");
  await page.getByText("Demo pilot run ended").waitFor();
  await check("cancelled history");
  await hit("Orders");
  await order("WO-004");
  await page.getByText("Polish surface scratch").waitFor();
  assert.equal(await page.locator(".entry").filter({ hasText: /NG surface-scratch.*AOI/ }).count(), 1);
  await check("rework history and AOI replay");

  await hit("Orders");
  await page.setViewportSize({ width: 360, height: 800 });
  await order("WO-005");
  await page.getByLabel("Result").waitFor();
  await check("inspection", true);
  await page.getByLabel("Result").selectOption("NG");
  await page.getByLabel("Defect code").waitFor();
  await check("mobile defect form");

  await page.setViewportSize(desktop);
  await hit("Reports");
  const end = await page.getByLabel("Through").inputValue();
  const start = new Date(end + "T12:00:00Z");
  start.setUTCDate(start.getUTCDate() - 14);
  await page.getByLabel("From", { exact: true }).fill(start.toISOString().slice(0, 10));
  await hit("Generate report");
  await page.locator(".metrics").getByText("84.62%").waitFor();
  await page.locator(".metrics").getByText("66.67%").waitFor();
  assert.equal(await page.locator(".ticket").count(), 13);
  await check("report", true);
  const links = await page.getByRole("link", { name: "Download CSV" }).all();
  assert.equal(links.length, 5);
  for (const link of links) {
    const url = new URL(await link.getAttribute("href"), root);
    const response = await page.request.get(url.href);
    assert.ok(response.ok());
    const csv = await response.text();
    assertEnglish(url.pathname, csv);
    const header = csv.split("\n")[0];
    assert.doesNotMatch(header, /_/);
    if (url.pathname.endsWith("/details")) {
      assert.match(header, /Order number/);
      assert.match(csv, /surface-scratch/);
    }
  }
  await page.locator(".ticket").filter({ hasText: "surface-scratch" }).click();
  await page.getByText("Polish surface scratch").waitFor();
  await check("report drill-down");
  await hit("Import");
  await page.locator('input[type="file"]').setInputFiles(sample);
  await hit("Validate file");
  await page.getByText(/#4 code · Duplicate code/).waitFor();
  assert.equal(await page.locator(".reason").count(), 1);
  await check("import", true);

  await hit("Master data");
  for (const kind of ["Products", "Stations", "Customers"]) {
    await hit(kind);
    await page.locator(".entry").first().waitFor();
    await check(kind);
  }
  await hit("AOI keys");
  await check("AOI keys");
  await hit("Audit");
  await heading("Audit log");
  await check("audit");
  if (submitInspection) {
    // Only the ephemeral test tenant is allowed to receive a new inspection.
    await hit("Orders");
    await page.setViewportSize({ width: 360, height: 800 });
    await order("WO-005");
    await page.getByLabel("Result").selectOption("NG");
    await page.getByLabel("Defect code").fill("demo-dent");
    await hit("Record");
    await page.getByText("NG demo-dent").waitFor();
    await check("mobile inspection saved");
    await page.setViewportSize(desktop);
  }
  await hit("My account");
  await heading("Accounts");
  assert.equal(await page.locator("article").count(), 4);
  await check("accounts");
  if (submitInspection) {
    await page.getByLabel("Login", { exact: true }).fill("operator");
    await hit("Add account");
    await page.getByRole("alert").filter({ hasText: "Duplicate account" }).waitFor();
    await check("account error");
  }
  await hit("Change password");
  await heading("Set a new password");
  await check("password");
  await hit("Sign out");
  await heading("Sign in");
  assert.deepEqual(errors, []);
  await page.close();
  console.log("English showcase OK: six orders, 360px, AOI NG, reports, CSV, import, accounts");
}

// Standalone captures use the real showcase and never expose its password in arguments.
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const line = readFileSync(process.env.DEMO_CREDENTIALS_FILE, "utf8")
    .split(/\r?\n/).find((row) => row.startsWith("demo admin "));
  assert.ok(line, "Expected a Demo administrator");
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    await english(browser, "demo", line.split(" ")[2],
      fileURLToPath(new URL("../../docs/screenshots/", import.meta.url)));
  } finally {
    await browser.close();
  }
}
