import path from "node:path";
import { execFileSync } from "node:child_process";
import { test, expect } from "@playwright/test";

test("document coverage closes and reopens a buyer request @reliability", async ({
  page,
}) => {
  test.setTimeout(100_000);
  const button = (name: string | RegExp) =>
    page.getByRole("button", { name, exact: typeof name === "string" });
  const link = (name: string) => page.getByRole("link", { name, exact: true });
  const request = button(/Request the soil certificate/);
  const dialog = page.getByRole("dialog");
  await page.goto("/");
  await button("Explore a sample dossier").click();
  await button("Start private evaluation").click();
  await page.getByRole("checkbox").check();
  await button("Continue").click();
  await link("Purchase Journey").click({ timeout: 30000 });
  await request.focus();
  await page.keyboard.press("Enter");
  await dialog.getByLabel("Action status").selectOption("REQUESTED");
  await button("Save changes").click();
  await expect(request).toContainText("Requested");
  await link("Documents").click();
  const upload = (sample: string) => ({
    name: sample + ".pdf",
    mimeType: "application/pdf",
    buffer: execFileSync(
      path.resolve("../.venv/bin/python"),
      [
        "-c",
        "import sys;from viesett.demo_documents import text_pdf,SOIL,EPC;from tests.test_m91_documents import REQUEST;" +
          "docs={'extract':REQUEST,'wrong':EPC.replace('42,','48,'),'valid':SOIL};sys.stdout.buffer.write(text_pdf(docs[sys.argv[1]]))",
        sample,
      ],
      { cwd: path.resolve(".."), env: { ...process.env, PYTHONPATH: "src:." } },
    ),
  });
  const row = (name: string) =>
    page.locator("article.document-row").filter({ hasText: name + ".pdf" });
  const picker = page.getByLabel("Upload property PDFs");
  await picker.setInputFiles([upload("extract"), upload("wrong")]);
  await page.getByRole("checkbox").check();
  await button("Continue").click();
  await expect(row("extract")).toContainText(
    "cannot replace a soil certificate",
    { timeout: 20000 },
  );
  await expect(row("wrong")).toContainText("The identifiers differ", {
    timeout: 20000,
  });
  await button("Documentuitleg in het Nederlands").click();
  await expect(row("extract")).toContainText(
    "Vraag het bodemattest afzonderlijk aan",
  );
  await button("Document guidance in English").click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await link("Purchase Journey").click();
  await expect(request).toContainText("Requested");
  await link("Documents").click();
  await picker.setInputFiles(upload("valid"));
  await dialog.getByRole("checkbox").check();
  await button("Continue").click();
  await expect(row("valid")).toContainText("Usable for a document check", {
    timeout: 20000,
  });
  await link("Purchase Journey").click();
  await button("History").click();
  await expect(page.getByText("Soil certificate · Requested")).toBeVisible();
  await button("To do").click();
  await expect(request).toHaveCount(0);
  await link("Documents").click();
  await row("valid")
    .getByRole("button", { name: "Delete", exact: true })
    .click();
  await button("Delete document").click();
  await expect(row("valid")).toHaveCount(0);
  await page.reload();
  await link("Purchase Journey").click();
  await expect(request).toHaveCount(1);
  await expect(request).not.toContainText("Requested");
});
