// Local browser test with synthetic history. No accounts, documents or external APIs.
const { chromium, expect } = require("@playwright/test");
const { AxeBuilder } = require("@axe-core/playwright");
(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || undefined,
  });
  try {
    const context = await browser.newContext({
      viewport: { width: 390, height: 844 },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const now = Date.now();
    const items = ["correct", "incorrect", "partial", "unanswered"].map(
      (status, i) => ({
        status,
        number: i + 1,
        chapter: "Algebra",
        difficulty: "medium",
        awarded: [2, 0, 1, 0][i],
        maximum: 2,
        explanation: "Checked steps",
      }),
    );
    const rows = Array.from({ length: 10 }, (_, i) => ({
      id: String(i),
      state: "graded",
      name: "Algebra " + i,
      subject: "Mathematics",
      started: new Date(now - 86400000 * i - 3600000),
      finished: new Date(now - 86400000 * i),
      viewed: [27, 63, 44, 15],
      result: { maximum: 8, total: 3, items },
    }));
    let language = "English";
    const retries = [];
    await page.route("**/api/**", (route) => {
      const path = new URL(route.request().url()).pathname.slice(4);
      if (path.startsWith("/student/retry/")) retries.push(path);
      const json =
        {
          "/auth/me": { verified: true },
          "/auth/provider/available": [],
          "/student/profile": {
            profile: {
              grade: 9,
              board: "UP",
              subjects: ["Mathematics"],
              name: "Sam",
              minutes: 20,
              target: new Date(now + 86400000 + 19800000)
                .toISOString()
                .slice(0, 10),
              goal: "Term",
              language,
              reminder: 2,
            },
          },
          "/student/history": rows,
          "/student/collections": [],
          "/student/library": [
            {
              id: "demo",
              grade: 9,
              board: "UP",
              title: "Synthetic geometry",
              subject: "Mathematics",
              type: "Unit",
              difficulty: "easy",
              minutes: 10,
              count: 1,
              marks: 2,
              syllabus: "Triangles",
              download: true,
              saved: true,
            },
          ],
          "/student/library/demo/print": [
            {
              text: "Calculate the perimeter.",
              section: "Section A",
              marks: 2,
              subparts: [],
              options: [],
            },
          ],
          "/student/active": { state: "closed" },
        }[path] || {};
      return route.fulfill({ json });
    });
    const button = (name) =>
      page.getByRole("button", { name, exact: true }).first();
    await page.goto("http://localhost:3000");
    await expect(page.getByText(/Reminder · Term/)).toBeVisible();
    await expect(
      page.getByText(/10 attempts · Average score 38%/),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Today's practice" }),
    ).toBeVisible();
    await expect(page.getByText(/1 day left/)).toBeVisible();
    await button("Result available · Algebra 0").click();
    await expect(page.getByText(/AI estimate · 3\/8/).first()).toBeVisible();
    await page.locator("summary").first().click();
    await expect(
      page.getByText("Estimated viewing time · 27 seconds").first(),
    ).toBeVisible();
    await button("Retry incorrect").click();
    await button("Retry unanswered").click();
    await expect
      .poll(() => retries)
      .toEqual(["/student/retry/0/incorrect", "/student/retry/0/unanswered"]);
    await button("Performance").click();
    await expect(page.getByText(/10 day streak/)).toBeVisible();
    await expect(page.getByText(/500 XP · Exam regular/)).toBeVisible();
    await expect(page.locator("progress")).toHaveCount(10);
    const violations = await new AxeBuilder({ page }).analyze();
    expect(violations.violations.map((v) => v.id)).toEqual([]);
    for (const name of [
      "Home",
      "Mock Tests",
      "Create Mock",
      "My Exams",
      "Results",
      "Profile",
      "Settings",
    ]) {
      await button(name).click();
      await expect(page.locator("h1")).toHaveCount(1);
      const scan = await new AxeBuilder({ page }).analyze();
      expect(
        scan.violations.map((v) => [name, v.id, v.nodes[0]?.target]),
      ).toEqual([]);
      if (name === "Mock Tests") {
        await page.getByLabel("Search papers").fill("Biology");
        await expect(page.getByText("Synthetic geometry")).toHaveCount(0);
        await page.getByLabel("Search papers").fill("Triangles");
        await page.getByLabel("Bookmarks only").check();
        await expect(page.getByText("Synthetic geometry")).toBeVisible();
        await button("Print / Save PDF").click();
        const printed = page.frameLocator(
          'iframe[title="Printable examination"]',
        );
        await expect(printed.locator("body")).toContainText(
          "Calculate the perimeter.",
        );
        await expect(printed.locator("h2")).toHaveText("Section A");
      }
    }
    for (const [l, name] of Object.entries({
      Hindi: "होम",
      Urdu: "ہوم",
      Sanskrit: "मुखपृष्ठम्",
      Punjabi: "ਮੁੱਖ ਪੰਨਾ",
    })) {
      language = l;
      await page.reload();
      await expect(button(name)).toBeVisible();
      expect(
        await page.evaluate(() => document.body.scrollWidth),
      ).toBeLessThanOrEqual(390);
    }
    console.log(
      "Historical results, practice grades, retries, XP, streaks, reminders, accessibility and multilingual navigation passed",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
