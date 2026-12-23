import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { execFileSync } from "node:child_process";
import path from "node:path";

async function open(page: Page) {
  await page.getByRole("link", { name: "Assistant", exact: true }).click();
  await expect(page.getByText(/Local simulation/)).toBeVisible();
}

async function ask(page: Page, question: string, expected: string) {
  const input = page.getByLabel("Your question");
  await input.fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).press("Enter");
  await expect(
    page.getByRole("heading", { name: question, exact: true }),
  ).toBeVisible();
  await expect(page.locator(".assistant-turn").last()).toContainText(expected);
}

test("@assistant grounded buyer conversation", async ({ page }, info) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore a sample dossier" }).click();
  await page.getByRole("button", { name: "Start private evaluation" }).click();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30000 });
  await open(page);
  await page
    .getByRole("button", { name: /checking in the electrical/ })
    .press("Enter");
  await expect(page.getByLabel("Your question")).toBeFocused();
  await ask(
    page,
    "Is the electrical installation compliant?",
    "non-compliance",
  );
  await expect(
    page.getByRole("status").filter({ hasText: "Working" }),
  ).toHaveCount(0);
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "exact violations",
  );
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "Property matched",
  );
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  expect(result.violations).toEqual([]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    scale: "css",
    path: info.outputPath("assistant-" + info.project.name + ".png"),
    fullPage: true,
  });
  await ask(page, "Why?", "exact violations");
  await ask(
    page,
    "What does the asbestos certificate say?",
    "niet-asbestveilig",
  );
  await ask(page, "Does the Waterinfo report match?", "Match unconfirmed");
  await ask(page, "Which documents are missing?", "Soil certificate");
  await page.reload();
  await expect(page.locator(".assistant-turn")).toHaveCount(5);
  await page
    .getByRole("link", { name: /Electrical inspection report.*page 1/ })
    .first()
    .click();
  await expect(page.getByText("Target page 1", { exact: true })).toBeVisible();
  await page.goBack();
  await expect(page.locator(".assistant-turn")).toHaveCount(5);
  await ask(
    page,
    "Compare the electrical and asbestos findings.",
    "non-compliance",
  );
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "niet-asbestveilig",
  );
  await ask(page, "Explain that in simpler terms.", "In short");
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "niet-asbestveilig",
  );
  await ask(
    page,
    "Only tell me about the electrical installation.",
    "non-compliance",
  );
  await expect(page.locator(".assistant-turn").last()).not.toContainText(
    "niet-asbestveilig",
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("button", { name: "Delete conversation" }).click();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  await expect(page.locator(".assistant-turn")).toHaveCount(0);
  await page.reload();
  await expect(
    page.getByRole("button", { name: /checking in the electrical/ }),
  ).toBeVisible();
  await expect(page.locator(".assistant-turn")).toHaveCount(0);
});

test("@assistant incomplete EPC and disabled assistant @desktop", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByLabel("Enter the property address")
    .fill("Teststraat 42, 9000 Gent");
  await page.getByRole("button", { name: "Check property" }).click();
  await page.getByRole("button", { name: "Create buyer dossier" }).click();
  await page.getByRole("button", { name: "Start private evaluation" }).click();
  await page.getByRole("link", { name: "Documents", exact: true }).click();
  const buffer = execFileSync(
    path.resolve("../.venv/bin/python"),
    [
      "-c",
      "import sys; from viesett.demo_documents import EPC,text_pdf; sys.stdout.buffer.write(text_pdf(EPC.replace('EPC-label: E','')))",
    ],
    { cwd: path.resolve(".."), env: { ...process.env, PYTHONPATH: "src" } },
  );
  await page.getByLabel("Upload property PDFs").setInputFiles({
    name: "Partial.pdf",
    mimeType: "application/pdf",
    buffer,
  });
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(page.getByText(/Energy score: 450/).first()).toBeVisible({
    timeout: 20000,
  });
  await open(page);
  await ask(
    page,
    "Does the EPC confirm a letter grade?",
    "letter grade could not be confirmed",
  );
  await page.route("**/assistant?language=*", async (route) => {
    const original = await route.fetch();
    await route.fulfill({
      response: original,
      json: { ...(await original.json()), mode: "disabled" },
    });
  });
  await page.reload();
  await expect(page.getByText(/assistant is off/)).toBeVisible();
  await page.getByRole("link", { name: "Open overview" }).click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
});

test("@context-review is optional and cancelling never sends the question", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore a sample dossier" }).click();
  await page.getByRole("button", { name: "Start private evaluation" }).click();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30000 });
  // Present the reviewed UI on the isolated demo backend. All generation stays simulated.
  await page.route("**/assistant?language=*", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: {
        ...(await response.json()),
        mode: "contextual",
        notice: "synthetic",
        processor: "Fixture processor",
        region: "EU",
      },
    });
  });
  await page.route("**/assistant/conversations/*/preview", async (route) => {
    await route.fulfill({
      json: {
        question: "what does the electrical report say?",
        excerpts: [],
        focus: [],
        observations: ["File 1 · Electrical inspection · Non-compliance"],
        limitations: ["Check the original."],
        processor: "Fixture processor",
        region: "EU",
        notice: "synthetic",
        confirmation: "synthetic",
      },
    });
  });
  const messages: unknown[] = [];
  page.on("request", (request) => {
    if (request.url().endsWith("/messages"))
      messages.push(request.postDataJSON());
  });
  await page.getByRole("link", { name: "Assistant", exact: true }).click();
  await page
    .getByLabel("Your question")
    .fill("What does the electrical report say?");
  await page.getByRole("button", { name: "Review for AI explanation" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Fixture processor");
  await expect(dialog).toContainText("File 1 · Electrical inspection");
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
  await dialog.getByRole("button", { name: "Keep local" }).click();
  await expect(dialog).toHaveCount(0);
  expect(messages).toEqual([]);
  await page.getByRole("button", { name: "Ask locally" }).click();
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "non-compliance",
  );
  expect(messages).toEqual([
    { question: "What does the electrical report say?", notice: null },
  ]);
  // The reply renders before the conversation list finishes refreshing.
  await expect(
    page.getByRole("button", { name: "New conversation" }),
  ).toBeEnabled();
  await page.unrouteAll({ behavior: "wait" });
});
