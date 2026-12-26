// Run against a local development instance only. Uses a disposable student.
const { chromium, expect } = require("@playwright/test");
const { AxeBuilder } = require("@axe-core/playwright");
const { randomUUID } = require("node:crypto");
const root = "http://localhost:3000";
(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || undefined,
  });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
  });
  const page = await context.newPage();
  const password = randomUUID();
  const email = randomUUID() + "@example.org";
  const button = (name) => page.getByRole("button", { name, exact: true });
  const widths = [];
  const audit = async (label) => {
    const report = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const issues = report.violations.map((v) => v.id);
    console.log(label, issues);
    widths.push(...issues);
  };
  page.setDefaultTimeout(15000);
  try {
    await page.goto(root);
    await button("Create an account").click();
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await button("Register").click();
    await page.getByLabel("New project").fill("Geography");
    await page.locator("select[name=board]").selectOption("CBSE");
    await page.locator("select[name=grade]").selectOption("8");
    await page.getByLabel("Subject", { exact: true }).fill("Geography");
    await button("Create project").click();
    await page.getByText("Private documents", { exact: true }).click();
    const files = await page.evaluate(() =>
      ["France", "Italy", "Germany"].map((country, i) => {
        const canvas = document.createElement("canvas");
        canvas.width = 1300;
        canvas.height = 660;
        const c = canvas.getContext("2d");
        c.fillStyle = "white";
        c.fillRect(0, 0, 1300, 660);
        c.fillStyle = "black";
        c.font = "44px Arial";
        [
          "Time: 30 minutes",
          "1. Name the capital of " + country,
          "(A) " + ["Paris", "Rome", "Berlin"][i],
          "(B) Tokyo",
          "Answer: A",
        ].forEach((t, j) => c.fillText(t, 50, 80 + j * 100));
        return canvas.toDataURL().split(",")[1];
      }),
    );
    await page.locator("input[name=files]").setInputFiles(
      files.map((s, i) => ({
        name: "paper" + i + ".png",
        mimeType: "image/png",
        buffer: Buffer.from(s, "base64"),
      })),
    );
    await button("Upload files").click();
    await expect(page.getByText("Text ready", { exact: true })).toHaveCount(3, {
      timeout: 95000,
    });
    await button("Practice exams").click();
    await page.getByLabel("Questions", { exact: true }).fill("3");
    await audit("builder");
    await button("Preview exam").click();
    await expect(button("Freeze exam and enter lobby")).toBeVisible();
    expect((await page.pdf()).length).toBeGreaterThan(4000);
    await button("Freeze exam and enter lobby").click();
    await button("Start timed exam").click();
    await page.getByRole("radio").first().check();
    await expect(page.getByText("Saved", { exact: true })).toBeVisible();
    await page.reload();
    await button("Practice exams").click();
    await page.getByRole("button", { name: /Resume/ }).click();
    await expect(page.getByRole("radio").first()).toBeChecked();
    await page.setViewportSize({ width: 390, height: 844 });
    await audit("mobile exam");
    await button("Next").focus();
    await page.keyboard.press("Enter");
    await context.setOffline(true);
    await page.getByRole("radio").first().check();
    await expect(page.getByText(/Connection interrupted/)).toBeVisible();
    await context.setOffline(false);
    await expect(page.getByText("Saved", { exact: true })).toBeVisible();
    await button("Next").click();
    await page.getByRole("radio").first().check();
    page.once("dialog", (d) => d.accept());
    await button("Submit exam").click();
    await expect(page.getByRole("heading", { name: /100%/ })).toBeVisible();
    await audit("results");
    expect((await page.pdf()).length).toBeGreaterThan(4000);
    console.log(browser.version());
    console.log(
      "Three papers, autosave, resume, mobile submission, full score passed",
    );
    expect(widths).toEqual([]);
  } catch (err) {
    console.error(
      (await page.locator("body").innerText())
        .replaceAll(email, "student")
        .slice(-900),
    );
    throw err;
  } finally {
    await context.request.post(root + "/api/account/delete", {
      headers: { Origin: root, "X-CYOM": "1" },
      data: { password },
    });
    await browser.close();
  }
})().catch((err) => {
  console.error(err.message);
  process.exitCode = 1;
});
