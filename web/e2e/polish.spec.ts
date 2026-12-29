import path from "node:path";
import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("buyer returns, switches language and checks sources on five screens @desktop @polish", async ({
  page,
  baseURL,
}) => {
  test.setTimeout(155_000);
  const output =
    process.env.VIESETT_QA_STAGE && baseURL === "http://127.0.0.1:15173"
      ? path.resolve("../output/m12")
      : undefined;
  const sizes = [1440, 1280, 768, 390, 360];
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const link = (name: string) => page.getByRole("link", { name, exact: true });
  const section = (name: string) =>
    page.getByRole("navigation").getByRole("link", { name, exact: true });
  async function check(name: string, photos: number[] = [], axe = true) {
    for (const width of sizes) {
      await page.setViewportSize({
        width,
        height: width < 500 ? 830 : width === 768 ? 1024 : 900,
      });
      await page.evaluate(async () => {
        window.scrollTo(0, 0);
        await document.fonts.ready;
        await new Promise<void>((r) =>
          requestAnimationFrame(() => requestAnimationFrame(() => r())),
        );
      });
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        name + " " + width,
      ).toBeLessThanOrEqual(width);
      if (output && photos.includes(width)) {
        await expect(page.locator(".demo-banner")).toBeVisible();
        await page.screenshot({
          path: path.join(output, name + "-" + width + ".png"),
          animations: "disabled",
          scale: "css",
        });
      }
    }
    if (axe) {
      const result = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
        .analyze();
      expect
        .soft(
          result.violations.map((v) => [
            v.id,
            v.nodes.map((n) => [n.target, n.failureSummary]),
          ]),
          name,
        )
        .toEqual([]);
    }
  }
  await page.goto("/");
  await expect(page.locator(".demo-banner")).toContainText(
    "Fictional property",
  );
  await expect(button("Open my dossiers")).toBeVisible();
  await check("start", [1440, 390]);
  await button("Open my dossiers").press("Enter");
  await expect(page.getByRole("dialog")).toContainText("existing account");
  await expect(button("Start private evaluation")).toHaveCount(0);
  await check("return", [360]);
  await page.keyboard.press("Escape");
  await expect(button("Open my dossiers")).toBeFocused();
  await page
    .getByLabel("Enter the property address")
    .fill("Teststraat 42, 9000 Gent");
  await button("Check property").press("Enter");
  await expect(button("Create buyer dossier")).toBeVisible();
  await check("address", [], false);
  await button("Explore a sample dossier").click();
  await button("Start private evaluation").click();
  await page.getByRole("checkbox").check();
  await button("Continue").click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30000 });
  await expect(page.locator(".summary-lines")).toBeVisible();
  await check("overview", sizes);
  await page.locator(".finding-link").first().press("Enter");
  await expect(page.locator("article.finding-card:focus")).toHaveCount(1);
  await check("findings", [], false);
  await section("Overview").click();
  await page.locator(".summary-lines a").first().click();
  await expect(link("Download PDF")).toBeVisible();
  await check("source", [], false);
  await page.goBack();
  await expect(section("Overview")).toBeVisible();
  let calls = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/dossier") && r.method() === "GET") calls++;
  });
  await link("My dossiers").click();
  const status = page.getByRole("button", { name: /^Check status/ }).first();
  await expect(status).toBeVisible();
  expect(calls).toBe(0);
  await status.press("Enter");
  await expect(link("Resume preparation")).toBeVisible();
  expect(calls).toBe(1);
  await check("saved", [768]);
  await link("Resume preparation").click();
  await expect(button("Resume task")).toBeVisible();
  await check("journey", [1280]);
  await button("Resume task").press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  await check("task", [], false);
  await page.keyboard.press("Escape");
  await expect(button("Resume task")).toBeFocused();
  await section("Assistant").click();
  await page
    .getByLabel("Your question")
    .fill("Is the electrical installation compliant?");
  await button("Ask").press("Enter");
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "non-compliance",
  );
  await check("assistant", [390]);
  await page
    .getByRole("link", { name: /Electrical inspection report.*page 1/ })
    .first()
    .press("Enter");
  await expect(link("Download PDF")).toBeVisible();
  await link("Back to documents").click();
  await expect(
    page.locator(".document-row .source-pages a").first(),
  ).toBeVisible();
  await check("documents", [768]);
  for (const name of ["Questions", "Co-ownership", "Evidence"]) {
    await section(name).click();
    await check(name, [], false);
  }
  for (const [view, name] of [
    ["Print full dossier", "full"],
    ["Prepare for notary", "notary"],
  ]) {
    await link(view).click();
    await expect(page.locator(".print-help")).toContainText(
      "Headers and footers",
    );
    await check(name, [], false);
    await page.setViewportSize({ width: 1280, height: 940 });
    await page.emulateMedia({ media: "print" });
    await expect(page.locator(".print-tools")).toBeHidden();
    await expect(
      page.locator('.print-dossier a[href^="/"]:visible'),
    ).toHaveCount(0);
    if (output)
      await page.pdf({
        path: path.resolve("../output/pdf/m12", name + ".pdf"),
        format: "A4",
        preferCSSPageSize: true,
        printBackground: true,
        displayHeaderFooter: false,
      });
    await page.emulateMedia({ media: "screen" });
    await link("Back to dossier").click();
  }
  await page.getByLabel("Interface language").selectOption("nl");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "nl");
  await expect(section("Overzicht")).toBeVisible();
  await check("overzicht", [1440]);
  await section("Documenten").click();
  await expect(
    page.getByRole("heading", { name: "Controlelijst documenten" }),
  ).toBeVisible();
  await check("documenten", [390]);
  await button("Aanvraag opstellen").click();
  await expect(page.getByRole("dialog").getByRole("textbox")).toHaveValue(
    /Kunt u het volgende bezorgen/,
  );
  await page.keyboard.press("Escape");
  await section("Assistent").click();
  await expect(
    page.getByRole("heading", { name: "Koopassistent" }),
  ).toBeVisible();
  await expect(page.locator(".assistant-turn").last()).toContainText(
    "non-compliance",
  );
  await expect(page.locator(".assistant")).toContainText(
    "Dit gesprek is in het Engels",
  );
  await page.getByLabel("Taal voor een nieuw gesprek").selectOption("nl");
  await expect(page.getByLabel("Uw vraag")).toBeVisible();
  await expect(page.locator(".assistant-prompts button").first()).toBeVisible();
  await check("assistent", [], true);
  await section("Aankooptraject").click();
  await expect(button("Taak hervatten")).toBeVisible();
  await check("traject", [], false);
  await link("Voor de notaris").click();
  await expect(page.locator(".print-help")).toContainText(
    "Kop- en voetteksten",
  );
  await check("notaris", [768], false);
  await link("Volledig dossier afdrukken").click();
  await expect(
    page.getByRole("heading", { name: "Overzicht voor de koper" }),
  ).toBeVisible();
  await check("afdruk", [], false);
  await expect(page.locator("main")).not.toContainText(
    "Oorspronkelijke toelichting (EN)",
  );
  await expect(page.locator("main")).toContainText(
    "Elektrische keuring is niet conform",
  );
  await expect(page.locator("main")).toContainText(
    "De uiterste datum is onbekend",
  );
  await link("Terug naar dossier").click();
  await page.getByLabel("Taal van de website").selectOption("en");
  await section("Documents").click();
  const name = "synthetic-with-a-long-descriptive-name-".repeat(4) + ".pdf";
  await page.getByLabel("Upload property PDFs").setInputFiles({
    name,
    mimeType: "application/pdf",
    buffer: readFileSync("e2e/fixtures/epc.pdf"),
  });
  await page.getByRole("dialog").getByRole("checkbox").check();
  await button("Continue").click();
  await expect(
    page.locator("article.document-row").filter({ hasText: name }),
  ).toBeVisible({ timeout: 15000 });
  await check("uploaded", [], false);
  await page.route("**/api/v1/workspaces/*/dossier", async (route) => {
    const response = await route.fetch();
    const snapshot = await response.json();
    expect(snapshot.is_demo).toBe(true);
    snapshot.property.address =
      "De-Lange-Teststraat".repeat(12) + " 42, 9000 Gent";
    snapshot.property.parcels = ["1234B".repeat(21)];
    await route.fulfill({ response, json: snapshot });
  });
  await page.reload();
  await expect(
    page.getByRole("heading", { name: /De-Lange-Teststraat/ }),
  ).toBeVisible();
  await section("Overview").click();
  await check("long-identifiers", [], false);
  await link("Add another property").last().click();
  await expect(page.getByLabel("Enter the property address")).toBeFocused();
});
