import assert from "node:assert/strict";
import { resolve } from "node:path";
export async function factory(page, screenshots) {
  const oversized = await fetch("http://127.0.0.1:8000/api/v1/aoi/inspections", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: " ".repeat(1024 * 1024),
  });
  assert.equal(oversized.status, 413);
  assert.deepEqual(await oversized.json(), { detail: "payload_too_large" });
  console.log("Unauthenticated AOI body: 1 MiB rejected with 413");
  const button = (name) => page.getByRole("button", { name, exact: true });
  const hit = async (name) => {
    await button(name).click();
    await page.locator("main[aria-busy=false]").waitFor();
    if (await page.getByRole("alert").count())
      throw Error("Operation failed: " + name);
  };
  const field = (name) => page.getByLabel(name, { exact: true });
  const fit = async () =>
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      true,
    );
  await hit("工單工作台");
  await hit("主檔");
  for (const [kind, code, label] of [
    ["產品", "FL-28", "精密法蘭"],
    ["工站", "QC-02", "外觀檢查站"],
    ["客戶", "C-17", "晨杉製造"],
  ]) {
    await hit(kind);
    await field("代碼").fill(code);
    await field("名稱").fill(label);
    await hit("儲存主檔");
    await page.getByText(code, { exact: true }).waitFor();
  }
  await fit();
  await hit("AOI 金鑰");
  page.once("dialog", (d) => d.accept());
  await hit("產生或輪替");
  const key = await page.locator("code").innerText();
  await hit("工單");
  await hit("新增工單");
  await field("工單號碼").fill("WO-1208");
  for (const kind of ["產品", "工站", "客戶"])
    await field(kind).selectOption({ index: 1 });
  await field("數量").fill("120");
  await field("交期（本機時間）").fill("2027-01-08T17:00");
  await fit();
  await hit("儲存工單");
  await field("選擇作業員").selectOption({ label: "line01" });
  await hit("派工");
  await hit("開工");
  await hit("送檢");
  await hit("記錄一筆");
  const body = {
    order_no: "WO-1208",
    round: 1,
    event_id: "demo-1",
    result: "NG",
    defect_code: "scratch",
    inspected_at: new Date().toISOString(),
  };
  async function upload() {
    return fetch("http://127.0.0.1:8000/api/v1/aoi/inspections", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + key,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
  }
  const first = await upload();
  assert.equal(first.status, 200);
  const receipt = await first.json();
  assert.ok(receipt.id);
  assert.deepEqual(await (await upload()).json(), receipt);
  await hit("更新紀錄");
  await page.getByText(/NG scratch/).waitFor();
  await fit();
  await page.screenshot({
    path: resolve(screenshots, "m2-inspection.png"),
    fullPage: true,
  });
  await field("原因").fill("表面刮痕，請重新拋光");
  await hit("退回重工");
  await hit("開工");
  await hit("送檢");
  await hit("記錄一筆");
  await hit("確認完成");
  await hit("‹ 列表");
  await page.getByText(/66.67%/).waitFor();
  await fit();
  await page.setViewportSize({ width: 1280, height: 860 });
  await page.screenshot({
    path: resolve(screenshots, "m2-orders.png"),
    fullPage: true,
  });
  await page.locator(".ticket").click();
  await page.getByText(/表面刮痕/).waitFor();
  await page.screenshot({
    path: resolve(screenshots, "m2-history.png"),
    fullPage: true,
  });
  await hit("AOI 金鑰");
  page.once("dialog", (d) => d.accept());
  await hit("全部撤銷");
  assert.equal((await upload()).status, 401);
  await hit("稽核");
  assert.ok((await page.locator("details").count()) > 0);
  console.log(
    "M2 browser: master data / assignment / mobile OK / AOI NG retry / rework / 66.67% / revoke / audit OK",
  );
}
