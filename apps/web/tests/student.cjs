// Disposable local account. Requires CYOM_LOCAL_MAIL=1 on the development API.
const { chromium, expect } = require("@playwright/test");
const { randomUUID } = require("node:crypto");
const fs = require("node:fs"),
  path = require("node:path");
(async () => {
  const real = process.env.CYOM_REAL_PDF;
  const cbse = real || process.env.CYOM_CBSE_DIR;
  const paired = process.env.CYOM_PAIRED_DIR;
  const social = process.env.CYOM_SUBJECT === "Social Science";
  const science = process.env.CYOM_SUBJECT === "Science";
  const count = real
    ? Number(process.env.CYOM_EXPECT_COUNT)
    : cbse
      ? science
        ? 39
        : 38
      : 3;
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
    if (cbse || paired) await page.locator("[name=grade]").selectOption("10");
    await click("Continue");
    await click("Continue");
    await page
      .getByLabel(process.env.CYOM_SUBJECT || "Mathematics", { exact: true })
      .check();
    await click("Continue");
    await click("Finish");
    await click("Create Mock");
    await page.getByLabel("Collection name").fill("Algebra");
    await click("Continue to upload");
    await expect(page.getByText("Algebra")).toBeVisible();
    expect(
      await page.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(390);
    if (paired) {
      const files = fs
        .readdirSync(paired)
        .filter((name) => /^30-[1-4]-[123] Maths Standard\.pdf$/i.test(name))
        .sort();
      expect(files.length).toBeGreaterThan(0);
      await page
        .locator("input[type=file]")
        .setInputFiles(files.map((name) => path.join(paired, name)));
      await expect(
        page.getByText(Array(files.length).fill("ready").join(" · "), {
          exact: true,
        }),
      ).toBeVisible({ timeout: 1800000 });
      await click("Generate mock");
      await expect(page.getByText(/saved questions/)).toBeVisible({
        timeout: 60000,
      });
      await click("Open →");
      await page.getByRole("checkbox").check();
      const started = page.waitForResponse((r) => r.url().endsWith("/start"));
      await click("Start examination");
      const qs = (await (await started).json()).questions;
      expect(qs).toHaveLength(14);
      expect(qs.reduce((total, q) => total + q.marks, 0)).toBe(40);
      expect(new Set(qs.map((q) => q.source_slot)).size).toBe(14);
      expect(
        qs.every(
          (q) => q.paired && q.figure.startsWith("data:image/jpeg;base64,"),
        ),
      ).toBe(true);
      const images = page.locator("[data-question] img");
      await expect(images).toHaveCount(14);
      for (const image of await images.all()) {
        await image.scrollIntoViewIfNeeded();
        await image.evaluate((el) => el.decode());
      }
      console.log(
        files.length,
        "bilingual papers, 14 readable question images, 40 marks",
      );
      return;
    }
    if (process.env.CYOM_TEST_SCAN || process.env.CYOM_TEST_GRADE) {
      const { PDFDocument } = require("pdf-lib");
      const papers = [];
      for (let i = 1; i <= 2; i++) {
        const doc = await PDFDocument.create();
        const sheet = doc.addPage();
        const lines = [
          "Mathematics",
          "General instructions",
          "1. All questions are compulsory",
          "Section A",
          "2. Find x if x + " + i + " = 7. [2 marks]",
          "3. " +
            (i === 1
              ? "Solve for y if y - 1 = 3."
              : "What is the area of a square of side 4?"),
          "Answer key",
          "2. This must never appear.",
        ];
        lines.forEach((line, n) =>
          sheet.drawText(line, { x: 30, y: 740 - n * 40, size: 14 }),
        );
        papers.push({
          name: "paper" + i + ".pdf",
          mimeType: "application/pdf",
          buffer: Buffer.from(await doc.save()),
        });
      }
      await page
        .locator("input[type=file]")
        .setInputFiles(
          real
            ? [real]
            : cbse
              ? [
                  path.join(
                    cbse,
                    science ? "Science-SQP.pdf" : "MathsStandard-SQP.pdf",
                  ),
                ]
              : papers,
        );
      await expect(
        page.getByText(cbse ? /ready/ : "ready · ready"),
      ).toBeVisible({
        timeout: cbse ? 600000 : 65000,
      });
      await click("Generate mock");
      await expect(
        page.getByText(cbse ? /saved questions/ : /3 saved questions/),
      ).toBeVisible({ timeout: 60000 });
      await click("Open →");
      await page.getByRole("checkbox").check();
      const starting = page.waitForResponse((r) => r.url().endsWith("/start"));
      await click("Start examination");
      const live = (await (await starting).json()).questions;
      if (cbse) {
        console.log(
          "Questions",
          live.length,
          "marks",
          live.reduce((s, q) => s + q.marks, 0),
        );
        if (real) {
          expect(
            live.every(
              (q) => q.visual && q.figure.startsWith("data:image/jpeg;base64,"),
            ),
          ).toBeTruthy();
          if (social) {
            for (const letter of ["A", "B", "C", "D"]) {
              const items = live.filter(
                (q) => q.section === "Section " + letter,
              );
              expect(items.reduce((s, q) => s + q.marks, 0)).toBe(20);
            }
          }
          console.log(
            "Slots",
            live
              .map((q) => [q.source_slot, q.marks])
              .sort((a, b) => a[0] - b[0]),
          );
        }
        expect(live.reduce((s, q) => s + q.marks, 0)).toBe(
          real ? Number(process.env.CYOM_EXPECT_MARKS) : 80,
        );
        expect(new Set(live.map((q) => q.source_slot)).size).toBe(count);
      }
      await expect(page.locator("[data-question]")).toHaveCount(count);
      const questions = await page.locator("[data-question]").allInnerTexts();
      await page.getByText(/^Rough work/).click();
      await page.locator("textarea").fill("scratch");
      if (!science && !social) {
        await page.getByLabel("First number").fill("12");
        await page.getByLabel("Second number").fill("7");
        await click("Calculate");
        await expect(page.locator("output")).toHaveText("19");
      }
      await expect(page.getByText(/must never appear/)).toHaveCount(0);
      await page
        .getByRole("button", { name: "Attempted", exact: true })
        .first()
        .click();
      await page
        .getByRole("button", { name: "Review", exact: true })
        .last()
        .click();
      page.once("dialog", (d) => d.accept());
      await page.context().setOffline(true);
      await page.evaluate(() => document.exitFullscreen());
      await expect(page.getByText(/pending events will sync/)).toBeVisible();
      await page.context().setOffline(false);
      await page.getByText(/Warning 1\/3/).click();
      await expect(
        page.getByRole("button", {
          name: "Attempted",
          exact: true,
          pressed: true,
        }),
      ).toHaveCount(1);
      await click("Finish");
      await expect(page.getByText("Submit your answer sheet")).toBeVisible();
      await page.reload();
      await page.getByRole("checkbox").check();
      await click("Resume");
      await expect(page.getByText("Submit your answer sheet")).toBeVisible();
      if (process.env.CYOM_TEST_GRADE) {
        const answers = await PDFDocument.create();
        const sheet = answers.addPage();
        questions.forEach((text, i) => {
          if (cbse) {
            if (live[i].source_slot === 1) {
              console.log("Answering shuffled number", i + 1);
              sheet.drawText(
                "Question " +
                  (i + 1) +
                  ". Answer: " +
                  (social
                    ? process.env.CYOM_ANSWER
                    : real
                      ? science
                        ? "D"
                        : "(a) Arithmetic progression\na = -30, d = -24 - (-30) = 6, n = 30\nS_n = n/2 [2a + (n-1)d]\nS_30 = (30/2) [2(-30) + 29(6)]\n= 15(-60 + 174) = 15 x 114 = 1710"
                      : science
                        ? "A"
                        : "B"),
                { x: 30, y: 710, size: real ? 20 : 28, lineHeight: 32 },
              );
            }
            return;
          }
          const answer = text.includes("square")
            ? "Area = 4 x 4 = 16 square units"
            : text.includes("Solve for y")
              ? "y = 3 + 1 = 4"
              : text.includes("x + 1")
                ? "x = 7 - 1 = 6"
                : "x = 7 - 2 = 5";
          sheet.drawText(i + 1 + ". " + answer, {
            x: 40,
            y: 730 - 120 * i,
            size: 24,
          });
        });
        const submitted = page.waitForResponse((r) =>
          r.url().includes("/api/student/submit/"),
        );
        await page.getByLabel("Answer PDF").setInputFiles({
          name: "answers.pdf",
          mimeType: "application/pdf",
          buffer: Buffer.from(await answers.save()),
        });
        expect((await submitted).ok()).toBeTruthy();
        const estimate = page.getByText(/AI estimate ·/).first();
        await expect(estimate).toBeVisible({ timeout: 900000 });
        console.log(await estimate.innerText());
        const history = await page.request.get(
          "http://localhost:3000/api/student/history",
        );
        const [attempt] = await history.json();
        expect(attempt.state).toBe("graded");
        expect(attempt.result.items).toHaveLength(count);
        if (cbse)
          console.log(
            "Graded",
            attempt.result.items
              .filter((q) => q.status !== "unanswered")
              .map((q) => [q.number, q.status, q.awarded]),
          );
        expect(attempt.result.maximum).toBeGreaterThan(0);
        if (real) {
          expect(attempt.result.total).toBe(science || social ? 1 : 2);
          expect(attempt.result.maximum).toBe(
            Number(process.env.CYOM_EXPECT_MARKS),
          );
          return;
        }
        const deleted = await page.request.post(
          "http://localhost:3000/api/account/delete",
          {
            headers: { "X-CYOM": "1", Origin: "http://localhost:3000" },
            data: { password },
          },
        );
        expect(deleted.ok()).toBeTruthy();
        if (cbse && !real) {
          const answered = live.findIndex((q) => q.source_slot === 1);
          expect(attempt.result.items[answered].awarded).toBe(1);
          expect(attempt.result.total).toBe(1);
          expect(attempt.result.maximum).toBe(80);
        }
        return;
      }
      await page.getByText("Scan pages with your camera").click();
      let size = 0;
      await page.route("**/api/student/submit/*", async (route) => {
        const data = route.request().postDataBuffer();
        const answers = await PDFDocument.load(data);
        size = answers.getPageCount();
        const first = answers.getPage(0);
        expect(first.getWidth()).toBeGreaterThan(first.getHeight());
        await route.fulfill({
          status: 503,
          json: { detail: "Scanner test complete" },
        });
      });
      const photo = await page.screenshot();
      for (let n = 0; n < 2; n++)
        await page.locator("[capture]").setInputFiles({
          name: "p" + n + ".png",
          mimeType: "image/png",
          buffer: photo,
        });
      await click("Rotate page 2");
      await click("Move page 2 up");
      await expect(page.getByText("Page 1 · p1.png")).toBeVisible();
      await click("Submit 2 pages as one PDF");
      await expect(page.getByText(/Scanner test complete/)).toBeVisible();
      expect(size).toBe(2);
      page.once("dialog", (d) => d.accept());
      await click("End without submission");
      await expect(page.getByText(/incomplete/)).toBeVisible();
      await click("Performance");
      await page.getByText(/Demo streak leaderboard/).click();
      await expect(page.getByText(/Sky ·/)).toBeVisible();
      await page.request.post("http://localhost:3000/api/account/delete", {
        headers: { "X-CYOM": "1", Origin: "http://localhost:3000" },
        data: { password },
      });
      await page.goto("http://localhost:3000");
      await expect(page.getByText("Try a demo")).toBeVisible();
      console.log("Two-PDF mobile exam and resume passed");
      return;
    }
    await click("Settings");
    await page.locator("summary").click();
    await page.getByLabel("Current password").fill(password);
    page.on("dialog", (d) => d.accept());
    await click("Delete my account");
    await expect(page.getByText("Try a demo")).toBeVisible();
    console.log("Student mobile journey passed");
  } finally {
    if (paired || real) {
      const removed = await page.request.post(
        "http://localhost:3000/api/account/delete",
        {
          headers: { "X-CYOM": "1", Origin: "http://localhost:3000" },
          data: { password },
        },
      );
      console.log("Temporary account deleted", removed.ok());
    }
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
