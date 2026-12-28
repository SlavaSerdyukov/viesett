import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

test("lost creation and upload replies, interrupted batch and manual retry @desktop @hotfix", async ({
  page,
}) => {
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const keys: string[] = [];
  const ids: string[] = [];
  await page.route("**/api/v1/dossiers", async (route) => {
    const response = await route.fetch();
    expect(response.status()).toBe(201);
    ids.push((await response.json()).workspace.id);
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length === 1) await route.abort("connectionreset");
    else await route.fulfill({ response });
  });
  await page.goto("/");
  await page
    .getByLabel("Enter the property address")
    .fill("Teststraat 42, 9000 Gent");
  await button("Check property").click();
  await button("Create buyer dossier").click();
  await button("Start private evaluation").click();
  await expect(page.getByText(/Connection interrupted/)).toBeVisible();
  await button("Dismiss message").click();
  await button("Create buyer dossier").click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  expect(keys[0]).toBeTruthy();
  expect(keys).toEqual([keys[0], keys[0]]);
  expect(ids).toEqual([ids[0], ids[0]]);
  await page.getByRole("link", { name: "Documents", exact: true }).click();
  const sent: string[] = [];
  await page.route("**/document-intake", async (route) => {
    const name = route.request().headers()["x-filename"];
    sent.push(name);
    if (sent.length === 2) return route.fulfill({ status: 415 });
    if (sent.length === 3) {
      const response = await route.fetch();
      expect(response.status()).toBe(200);
      return route.abort("connectionreset");
    }
    await route.continue();
  });
  const confirm = async () => {
    await page.getByRole("checkbox").check();
    await button("Continue").click();
  };
  const names = ["first.pdf", "second.pdf", "third.pdf"];
  const pdf = readFileSync("e2e/fixtures/epc.pdf");
  await page.getByLabel("Upload property PDFs").setInputFiles(
    names.map((name, i) => ({
      name,
      mimeType: "application/pdf",
      buffer: Buffer.concat([pdf, Buffer.from("\n".repeat(i + 1))]),
    })),
  );
  await confirm();
  await expect(
    page.getByText(/2 of 3 files received. 1 file could not be uploaded/),
  ).toBeVisible();
  expect(sent).toEqual(names);
  await button("Retry outstanding uploads").click();
  await confirm();
  await expect(page.getByText(/3 of 3 files received/)).toBeVisible();
  expect(sent).toEqual([...names, names[1]]);
  await page.reload();
  await expect(page.locator("article.document-row")).toHaveCount(3);
  await expect(button("Retry outstanding uploads")).toHaveCount(0);
});
