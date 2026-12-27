import path from "node:path";
import { execFileSync } from "node:child_process";
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("buyer tracks a request, clarification and a private task @purchase", async ({
  page,
  context,
}, info) => {
  test.setTimeout(100_000);
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  const button = (name: string | RegExp) =>
    page.getByRole("button", { name, exact: typeof name === "string" });
  await button("Explore a sample dossier").click();
  await button("Start private evaluation").click();
  await page.getByRole("checkbox").check();
  await button("Continue").click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30000 });
  const journey = page.getByRole("link", {
    name: "Purchase Journey",
    exact: true,
  });
  await journey.click();
  const soil = button(/Request the soil certificate/);
  const issue = button(/Ask about electrical repairs/);
  await expect(soil).toContainText("Awaiting response");
  await expect(issue).toBeVisible();
  await expect(
    page.getByRole("group", { name: "Preparation stages" }).getByRole("button"),
  ).toHaveCount(6);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(() => window.scrollTo(0, 0));
  if (
    process.env.VIESETT_M10_SCREENSHOTS === "yes" &&
    ["desktop", "mobile"].includes(info.project.name)
  ) {
    await page.screenshot({
      path: path.resolve("../docs/frontend/m10/" + info.project.name + ".png"),
      fullPage: true,
      animations: "disabled",
    });
  }
  expect(
    (await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze())
      .violations,
  ).toEqual([]);
  await page.getByLabel("Journey language").selectOption("nl");
  await expect(
    page.getByRole("heading", { name: "Aankooptraject" }),
  ).toBeVisible();
  await page.getByLabel("Filter op status").selectOption("AWAITING");
  await expect(button(/bodemattest/)).toContainText("Wacht op antwoord");
  await button(/bodemattest/).click();
  const dialog = page.getByRole("dialog");
  await expect(
    dialog.getByRole("group", { name: "Regel / richtlijn" }),
  ).toContainText("OVAM");
  await expect(dialog).not.toContainText("Energy performance certificate");
  await expect(
    dialog.getByRole("button", { name: "Aanvraag kopiëren" }),
  ).toBeVisible();
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
  if (
    process.env.VIESETT_M10_SCREENSHOTS === "yes" &&
    info.project.name === "desktop"
  ) {
    await page.screenshot({
      path: path.resolve("../docs/frontend/m10/request-nl.png"),
      animations: "disabled",
    });
  }
  await page.keyboard.press("Escape");
  await page.getByLabel("Taal van aankooptraject").selectOption("en");
  await page.getByLabel("Filter by status").selectOption("");
  await soil.focus();
  await page.keyboard.press("Enter");
  await button("Copy request").click();
  await expect(button("Copied")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(
    "bodemattesten",
  );
  const save = async (status: string) => {
    await dialog.getByLabel("Action status").selectOption(status);
    await button("Save changes").click();
    await expect(dialog).toHaveCount(0);
  };
  await save("REQUESTED");
  await expect(soil).toContainText("Requested");
  await issue.click();
  await expect(dialog.locator(".printed-document-reference")).toBeHidden();
  await dialog.getByRole("link", { name: "View finding" }).click();
  await expect(page.locator("article[id^='finding-']:focus")).toContainText(
    /electrical/i,
  );
  await journey.click();
  await issue.click();
  await dialog.getByRole("link", { name: "View question" }).click();
  await expect(page.locator("#question-electrical-works")).toBeFocused();
  await journey.click();
  await issue.click();
  await dialog.getByLabel("Private note").fill("Private follow-up canary");
  await save("COMPLETED");
  await expect(issue).toContainText("Completed by you");
  await issue.click();
  await dialog
    .getByRole("link", { name: /Electrical inspection.*page 1/ })
    .first()
    .click();
  await expect(page.getByText("Target page 1", { exact: true })).toBeVisible();
  await page.goBack();
  await button("Add task").click();
  await dialog.getByLabel("Task name").fill("Plan a second visit");
  await dialog.getByLabel("Personal target date").fill("2027-01-11");
  await dialog.getByRole("button", { name: "Add task" }).click();
  const personal = button(/Plan a second visit/);
  await expect(personal).toContainText("11 Jan 2027");
  await personal.click();
  await save("COMPLETED");
  await page.reload();
  await button("Completed & closed").click();
  await expect(personal).toContainText("Completed by you");
  await issue.click();
  await expect(dialog.getByLabel("Private note")).toHaveValue(
    "Private follow-up canary",
  );
  await page.keyboard.press("Escape");
  await expect(issue).toBeFocused();
  await button("To do").click();
  await soil.click();
  await dialog.getByRole("link", { name: "Upload received document" }).click();
  const buffer = execFileSync(
    path.resolve("../.venv/bin/python"),
    [
      "-c",
      "import sys;from viesett.demo_documents import text_pdf,SOIL;sys.stdout.buffer.write(text_pdf(SOIL))",
    ],
    { cwd: path.resolve(".."), env: { ...process.env, PYTHONPATH: "src" } },
  );
  await page.getByLabel("Upload property PDFs").setInputFiles({
    name: "synthetic-soil.pdf",
    mimeType: "application/pdf",
    buffer,
  });
  await page.getByRole("checkbox").check();
  await button("Continue").click();
  await expect(
    page
      .getByRole("heading", {
        name: "Soil certificate (bodemattest)",
        exact: true,
      })
      .first(),
  ).toBeVisible({ timeout: 15000 });
  await journey.click();
  await button("History").click();
  await expect(page.getByText("Soil certificate · Requested")).toBeVisible();
  await button("To do").click();
  await expect(soil).toHaveCount(0);
  await page.getByRole("link", { name: /Prepare for your notary/ }).click();
  await button("Select buyer follow-ups").click();
  const selection = page.getByRole("checkbox", {
    name: /Seller · Completed by you.*electrical/,
  });
  await expect(selection).not.toBeChecked();
  const shared = page.getByRole("heading", {
    name: "Follow-ups selected by the buyer",
  });
  await expect(shared).toHaveCount(0);
  await selection.check();
  await page.emulateMedia({ media: "print" });
  await expect(selection).toBeHidden();
  await expect(shared).toBeVisible();
  await expect(page.locator("body")).not.toContainText(
    "Private follow-up canary",
  );
  await expect(page.locator("body")).not.toContainText("Plan a second visit");
});
