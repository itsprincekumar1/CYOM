// Disposable local account. Requires CYOM_LOCAL_MAIL=1 on the development API.
const { chromium, expect } = require("@playwright/test");
const { randomUUID } = require("node:crypto");
const fs = require("node:fs"),
  path = require("node:path");
(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || undefined,
  });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  page.setDefaultTimeout(6000);
  const email = randomUUID() + "@example.org",
    password = randomUUID();
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  try {
    await page.goto("http://localhost:3000");
    await click("Dark mode");
    await click("Try a demo");
    await click("Create account");
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.locator("[name=password]").fill(password);
    await click("Create account");
    await page.locator("summary").click();
    await click("Send code");
    await expect(page.getByRole("status")).toContainText("Check your email");
    const dir = path.join(require("node:os").homedir(), ".cyom", "mail");
    const msg = fs
      .readdirSync(dir)
      .filter((f) => f.endsWith(".eml"))
      .map((f) => fs.readFileSync(path.join(dir, f), "utf8"))
      .find((m) => m.includes(email));
    await page.getByLabel("Email code").fill(msg.trim().split(/\s+/).pop());
    await click("Verify email");
    await page.getByLabel("Name", { exact: true }).fill("Demo");
    await page.getByLabel("Date of birth").fill("2002-01-01");
    await click("Continue");
    await click("Continue");
    await click("Continue");
    await page.getByLabel("Mathematics").check();
    await click("Continue");
    await click("Finish");
    await click("Create Mock");
    await page.getByLabel("Collection name").fill("Algebra");
    await click("Continue to upload");
    await expect(page.getByText("Algebra")).toBeVisible();
    expect(
      await page.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(390);
    await click("Settings");
    await page.locator("summary").click();
    await page.getByLabel("Current password").fill(password);
    page.on("dialog", (d) => d.accept());
    await click("Delete my account");
    await expect(page.getByText("Try a demo")).toBeVisible();
    console.log("Student mobile journey passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
