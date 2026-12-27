import { test, expect, type Locator, type Page } from "@playwright/test";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import fixture from "../src/test-fixture.json" with { type: "json" };
// Test-only credentials remain in worker memory, never in artifacts or storage.
let evaluationToken: string | undefined;

test("scan upload survives reload and finishes in the worker @desktop @background-ocr", async ({
  page,
}, testInfo) => {
  test.setTimeout(testInfo.timeout + 30_000);
  const project = path.resolve("..");
  const scanned = execFileSync(
    path.join(project, ".venv/bin/python"),
    [
      "-c",
      "import sys; from tests.document_fixtures import image_pdf; sys.stdout.buffer.write(image_pdf(bytes([255])*4096, 64, 64))",
    ],
    { cwd: project, env: { ...process.env, PYTHONPATH: "src" } },
  );
  await page.goto("/");
  await page
    .getByLabel("Enter the property address")
    .fill("Teststraat 42, 9000 Gent");
  await page.getByRole("button", { name: "Check property" }).click();
  await page.getByRole("button", { name: "Create buyer dossier" }).click();
  await page.getByRole("button", { name: "Start private evaluation" }).click();
  await expect(
    page.getByText("Document requirements not yet established"),
  ).toBeVisible({ timeout: 15_000 });
  await expect(page.getByLabel("Purchase context")).toBeVisible();
  await page.getByRole("link", { name: "Documents", exact: true }).click();
  await page.getByLabel("Upload property PDFs").setInputFiles({
    name: "Synthetic scan.pdf",
    mimeType: "application/pdf",
    buffer: scanned,
  });
  await page.getByRole("checkbox").check();
  const intake = page.waitForResponse(
    (response) => response.url().endsWith("/document-intake") && response.ok(),
  );
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  expect(["QUEUED", "RUNNING"]).toContain(
    (await (await intake).json()).documents[0].job_status,
  );
  await expect(
    page.getByText("Reading scanned pages with OCR", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByText("Reading scanned pages with OCR", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Analyzed", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await page.reload();
  await expect(page.getByText("Analyzed", { exact: true })).toBeVisible();

  const upload = page.getByLabel("Upload property PDFs");
  const inputs = [
    ["ASBESTOS", "synthetic-asbestos.pdf"],
    ["ELECTRICAL", "synthetic-electrical.pdf"],
  ].map(([family, name]) => {
    const pdf = execFileSync(
      path.join(project, ".venv/bin/python"),
      [
        "-c",
        "import sys; from tests import document_fixtures as f; sys.stdout.buffer.write(f.text_pdf(getattr(f, sys.argv[1])))",
        family,
      ],
      { cwd: project, env: { ...process.env, PYTHONPATH: "src" } },
    );
    return { name, mimeType: "application/pdf", buffer: pdf };
  });
  await upload.setInputFiles(inputs);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Asbestos certificate", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await expect(
    page.getByText("Asbestos certificate reports not asbestos-safe"),
  ).toBeVisible({ timeout: 15_000 });
  await expect(
    page.getByText("Electrical inspection is non-conforming"),
  ).toBeVisible();
  const detail = page.getByLabel("Purchase context");
  const save = page.getByRole("button", {
    name: "Use as unverified transaction context",
  });
  await detail.selectOption("NOT_SURE");
  await save.click();
  await expect(page.getByText(/purchase context: Not sure/)).toBeVisible();
  await page.getByRole("button", { name: "Remove my answer" }).click();
  await detail.selectOption("PURCHASE");
  await save.click();
  await page.reload();
  await expect(
    page.getByText(/purchase context: Considering a purchase/),
  ).toBeVisible();
  await page.getByRole("link", { name: "Documents", exact: true }).click();
  await expect(
    page.getByText(/Based on your planned purchase/).first(),
  ).toBeVisible();
  await page.getByRole("link", { name: "Questions", exact: true }).click();
  await expect(
    page.getByText(/Which asbestos-containing materials require attention/),
  ).toBeVisible();
  await page.getByLabel("Request language").selectOption("nl");
  await expect(
    page.getByText(/Welke asbesthoudende materialen vragen/),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Asbestos certificate · page 1", exact: true })
    .first()
    .click();
  await expect(page.getByRole("link", { name: "Download PDF" })).toBeVisible();
  await page.goBack();
  await page.getByRole("link", { name: "Prepare for notary" }).click();
  await expect(
    page.getByRole("heading", { name: "Documents to accompany this report" }),
  ).toBeVisible();
  await expect(
    page.getByText("Asbestos certificate reports not asbestos-safe"),
  ).toBeVisible();
  await expect(
    page.getByText("Electrical inspection is non-conforming"),
  ).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await assertPortablePdf(page, testInfo.outputPath("m8-notary.pdf"));
  await page.emulateMedia({ media: "screen" });
  await page.getByRole("link", { name: "Print full dossier" }).click();
  await expect(
    page.getByRole("heading", { name: "Document checklist" }),
  ).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await assertPortablePdf(page, testInfo.outputPath("m8-full-dossier.pdf"));
});

async function assertPortablePdf(page: Page, destination: string) {
  await page.pdf({
    path: destination,
    format: "A4",
    displayHeaderFooter: false,
  });
  execFileSync(path.resolve("../.venv/bin/python"), [
    "-c",
    `from urllib.parse import urlparse
import sys
from pypdf import PdfReader
pdf = PdfReader(sys.argv[1])
rendered = " ".join(" ".join((p.extract_text() or "").split()) for p in pdf.pages)
assert "Asbestos certificate reports not asbestos-safe" in rendered
assert "Electrical inspection is non-conforming" in rendered
assert "Asbestos certificate · page 1" in rendered
urls = []
for p in pdf.pages:
    for ref in p.get("/Annots", []):
        annotation = ref.get_object()
        if annotation.get("/Subtype") != "/Link":
            continue
        url = annotation.get("/A", {}).get("/URI")
        if url:
            urls.append(urlparse(url))
assert urls and all(u.scheme == "https" and u.hostname and (
    u.hostname.endswith(".vlaanderen.be") or u.hostname in {
        "ovam.vlaanderen.be", "economie.fgov.be", "www.ejustice.just.fgov.be",
    }
) and not u.path.startswith(("/workspaces/", "/api/")) for u in urls)
assert "127.0.0.1" not in rendered and "localhost" not in rendered and "blob:" not in rendered
`,
    destination,
  ]);
}

async function activate(locator: Locator) {
  await locator.focus();
  await locator.press("Enter");
}
async function accessible(page: Page) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa"])
    .analyze();
  expect(result.violations).toEqual([]);
}
async function humanSourcesOnly(page: Page) {
  await expect(page.locator(".technical-source, .source-details")).toHaveCount(
    0,
  );
  expect(await page.locator("body").textContent()).not.toMatch(
    /Technical source|Raw source|API endpoint|GRAR API URI|https:\/\/api\.basisregisters\.vlaanderen\.be/,
  );
  await expect(
    page.locator('a[href^="https://api.basisregisters.vlaanderen.be/"]'),
  ).toHaveCount(0);
}

test("address → private dossier → PDF → finding → question → source → print", async ({
  page,
  context,
}, testInfo) => {
  const external: string[] = [];
  page.on("request", (request) => {
    const u = new URL(request.url());
    if (
      ["http:", "https:", "ws:", "wss:"].includes(u.protocol) &&
      !["127.0.0.1", "localhost"].includes(u.hostname)
    )
      external.push(u.origin);
  });
  await page.goto("/");
  await expect(
    page.getByText(
      "Demo data · Fictional property and documents · No live register",
    ),
  ).toBeVisible();
  if (testInfo.project.name === "desktop") await accessible(page);
  if (testInfo.project.name === "mobile") {
    let checks = 0;
    // Exercise mobile ambiguity without spending another public-source quota.
    // Private creation below independently revalidates the selected fixture IDs.
    await page.route("**/api/v1/property-preview", async (route) => {
      checks += 1;
      await route.fulfill({
        json:
          checks === 1
            ? {
                status: "NEEDS_SELECTION",
                property: { ...fixture.property, status: "NEEDS_SELECTION" },
                truncated: false,
                is_demo: true,
                choices: [
                  {
                    address_id: "1",
                    unit_id: "10",
                    label: "Private unit 1 (demo)",
                  },
                  {
                    address_id: "1",
                    unit_id: "11",
                    label: "Private unit 2 (demo)",
                  },
                ],
              }
            : {
                status: "RESOLVED",
                property: fixture.property,
                choices: [],
                truncated: false,
                is_demo: true,
              },
      });
    });
  }
  const address = page.getByLabel("Enter the property address");
  await address.fill("Teststraat 42, 9000 Gent");
  await address.press("Enter");
  if (testInfo.project.name === "mobile") {
    const unit = page.getByRole("radio", { name: "Private unit 1 (demo)" });
    await unit.focus();
    await unit.press("Space");
    await activate(page.getByRole("button", { name: "Continue", exact: true }));
    await expect(
      page.getByRole("region", { name: "Property preview result" }),
    ).toBeFocused();
  }
  await expect(
    page.getByRole("heading", {
      name: "Teststraat 42, 9000 Gent",
      exact: true,
    }),
  ).toBeVisible();
  const create = page.getByRole("button", { name: "Create buyer dossier" });
  await activate(create);
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(create).toBeFocused();
  await activate(create);
  const issued = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/development/session" &&
      response.status() === 200,
  );
  await activate(
    page.getByRole("button", { name: "Start private evaluation" }),
  );
  evaluationToken = (await (await issued).json()).token as string;
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  const cookie = (await context.cookies()).find(
    (c) => c.name === "viesett-session",
  );
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe("Strict");
  expect(await page.evaluate(() => document.cookie)).not.toContain(
    "viesett-session",
  );
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  await activate(page.getByRole("link", { name: "Documents", exact: true }));
  const upload = page.getByLabel("Upload property PDFs");
  await upload.focus();
  await expect(upload).toBeFocused();
  await upload.setInputFiles(path.resolve("e2e/fixtures/epc.pdf"));
  await page.getByRole("checkbox").check();
  await activate(page.getByRole("button", { name: "Continue", exact: true }));
  await expect(page.getByText("Analyzed", { exact: true })).toBeVisible({
    timeout: 20_000,
  });
  await expect(
    page.getByRole("heading", { name: /Uploaded documents/ }),
  ).toBeFocused();
  await expect(
    page.getByRole("heading", { name: "May apply", exact: true }),
  ).toBeVisible();
  await activate(page.getByRole("link", { name: /^Findings/ }));
  await expect(
    page.getByRole("heading", { name: "Energy", exact: true }),
  ).toBeVisible();
  await humanSourcesOnly(page);
  await activate(page.getByRole("link", { name: "Questions", exact: true }));
  await activate(page.getByRole("button", { name: "Copy all questions" }));
  await expect(
    page.getByText(/Copied|Select the text to copy/).first(),
  ).toBeVisible();
  await humanSourcesOnly(page);
  await activate(page.getByRole("link", { name: "Evidence", exact: true }));
  await expect(
    page.getByRole("heading", { name: "Official records" }),
  ).toBeVisible();
  await expect(page.locator(".source-details[open]")).toHaveCount(0);
  const reference = page
    .locator(".evidence-row")
    .filter({ hasText: "Address registry reference" });
  await expect(
    reference.getByText("Provider object ID: 1", { exact: true }),
  ).toBeHidden();
  await activate(reference.getByText("Source details", { exact: true }));
  await expect(
    reference.getByText("Provider object ID: 1", { exact: true }),
  ).toBeVisible();
  await expect(
    reference.getByText("Provider: Digitaal Vlaanderen"),
  ).toBeVisible();
  expect(await page.locator("body").textContent()).not.toContain(
    "https://api.basisregisters.vlaanderen.be/",
  );
  await page.emulateMedia({ media: "print" });
  await expect(reference.locator(".source-details")).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  if (testInfo.project.name === "desktop") {
    await accessible(page);
    await reference.screenshot({
      path: testInfo.outputPath("evidence-source-details.png"),
    });
  }
  await activate(page.getByRole("link", { name: /^Findings/ }));
  const epcFinding = page.locator("article.finding-card").filter({
    has: page.getByRole("heading", {
      name: "EPC E/F: renovation applicability requires attention",
    }),
  });
  await activate(epcFinding.getByText("Sources & check details"));
  await humanSourcesOnly(page);
  await activate(
    epcFinding
      .getByRole("link", {
        name: "Energy performance certificate (EPC) · page 1",
      })
      .first(),
  );
  await expect(page.getByText("Target page 1", { exact: true })).toBeVisible();
  await expect(page.locator("iframe")).toHaveAttribute(
    "src",
    /^blob:.*#page=1$/,
  );
  const previousBlob = await page.locator("iframe").getAttribute("src");
  await activate(page.getByRole("button", { name: "Use download instead" }));
  await expect(page.locator("iframe")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Download PDF" })).toBeVisible();
  await activate(page.getByRole("button", { name: "Show PDF viewer" }));
  await page.reload();
  await expect(page.locator("iframe")).toHaveAttribute(
    "src",
    /^blob:.*#page=1$/,
  );
  expect(await page.locator("iframe").getAttribute("src")).not.toBe(
    previousBlob,
  );
  await activate(page.getByRole("link", { name: "Back to documents" }));
  await activate(page.getByRole("link", { name: "Prepare for notary" }));
  await expect(
    page.getByRole("heading", { name: "Source appendix" }),
  ).toBeVisible();
  await humanSourcesOnly(page);
  expect(
    await page.evaluate(() => localStorage.length + sessionStorage.length),
  ).toBe(0);
  expect(external).toEqual([]);
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".print-controls")).toBeHidden();
  await expect(page.locator(".print-help")).toBeHidden();
  await page.screenshot({
    path: testInfo.outputPath("notary-handoff.png"),
    fullPage: true,
  });
  await page.emulateMedia({ media: "screen" });
  await activate(page.getByRole("link", { name: "Back to dossier" }));
  await activate(page.getByRole("button", { name: "Log out", exact: true }));
  await expect(
    page.getByRole("button", { name: "Open my dossiers" }),
  ).toBeVisible();
  await page.reload();
  expect((await page.request.get("/api/v1/workspaces")).status()).toBe(401);
});

test("sample co-ownership shows funding assumptions and responsive navigation", async ({
  page,
}, testInfo) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore a sample dossier" }).click();
  if (evaluationToken) {
    await page.getByLabel("Access token").fill(evaluationToken);
    await activate(page.getByRole("button", { name: "Connect", exact: true }));
  } else
    await activate(
      page.getByRole("button", { name: "Start private evaluation" }),
    );
  await page.getByRole("checkbox").check();
  await activate(page.getByRole("button", { name: "Continue", exact: true }));
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30_000 });
  await accessible(page);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: testInfo.outputPath("overview.png"),
    fullPage: true,
  });
  await page.getByLabel("Known signed deed date").fill("2026-02-28");
  await activate(
    page.getByRole("button", { name: "Use as unverified transaction context" }),
  );
  await expect(page.getByText(/Buyer-provided deed date/)).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "One transaction detail to clarify" }),
  ).toBeFocused();
  const pages = [
    ["Documents", "The documents behind your decision"],
    ["Findings", "Energy"],
    ["Co-ownership", "Article 3.94 information"],
    ["Questions", "Ask the notary"],
    ["Evidence", "Official records"],
  ];
  for (const [name, heading] of pages) {
    await activate(
      page.getByRole("link", { name: new RegExp("^" + name) }).first(),
    );
    await expect(
      page.getByRole("heading", { name: heading, exact: true }),
    ).toBeVisible();
    if (testInfo.project.name === "desktop") await accessible(page);
    if (name === "Co-ownership") {
      await expect(
        page.getByText("Not determined", { exact: true }),
      ).toBeVisible();
      await expect(
        page.getByText("Assumptions & sources", { exact: true }),
      ).toBeVisible();
    }
  }
  await activate(page.getByRole("link", { name: "Prepare for notary" }));
  await expect(
    page.getByRole("heading", { name: "Source appendix" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Notary handoff", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Questions for the notary" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Ask the seller" }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: "Article 3.94 information" }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: "Document checklist" }),
  ).toHaveCount(0);
  await expect(
    page.getByText("Legal payment responsibility: Not determined"),
  ).toBeVisible();
  await humanSourcesOnly(page);
  await expect(page.locator(".print-help")).toContainText(
    "Headers and footers",
  );
  await expect(
    page.locator(
      '.citations a[href^="https://api.basisregisters.vlaanderen.be/"]',
    ),
  ).toHaveCount(0);
  if (testInfo.project.name === "desktop") {
    await accessible(page);
    await page.emulateMedia({ media: "print" });
    await expect(page.locator(".print-help")).toBeHidden();
    const notaryPath = testInfo.outputPath("sample-notary.pdf");
    const notaryPdf = await page.pdf({
      path: notaryPath,
      format: "A4",
      printBackground: true,
      preferCSSPageSize: true,
    });
    await page.screenshot({
      path: testInfo.outputPath("notary-handoff.png"),
      fullPage: true,
    });
    await page.emulateMedia({ media: "screen" });
    await activate(
      page.getByRole("link", { name: "Print full dossier", exact: true }),
    );
    await expect(
      page.getByRole("heading", { name: "Article 3.94 information" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Document checklist" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Ask the seller" }),
    ).toBeVisible();
    await humanSourcesOnly(page);
    await page.emulateMedia({ media: "print" });
    await expect(page.locator(".print-help")).toBeHidden();
    const fullPath = testInfo.outputPath("sample-full-dossier.pdf");
    const fullPdf = await page.pdf({
      path: fullPath,
      format: "A4",
      printBackground: true,
      preferCSSPageSize: true,
    });
    const counts = JSON.parse(
      execFileSync(
        path.resolve("../.venv/bin/python"),
        [
          "-c",
          "import json,sys; from pypdf import PdfReader; readers=[PdfReader(p) for p in sys.argv[1:]]; texts=['\\n'.join(page.extract_text() for page in r.pages) for r in readers]; assert all(not any(term in t for term in ['https://api.basisregisters.vlaanderen.be/', 'Technical source', 'Source details', 'Headers and footers']) for t in texts); assert 'Address object:' not in texts[0]; print(json.dumps([len(r.pages) for r in readers]))",
          notaryPath,
          fullPath,
        ],
        { encoding: "utf8" },
      ),
    ) as number[];
    expect(counts[0]).toBeLessThanOrEqual(5);
    expect(counts[0]).toBeLessThan(counts[1]);
    expect(notaryPdf.length).toBeLessThan(fullPdf.length);
    writeFileSync(
      testInfo.outputPath("print-metrics.json"),
      JSON.stringify({
        notary_pages: counts[0],
        full_pages: counts[1],
        notary_bytes: notaryPdf.length,
        full_bytes: fullPdf.length,
      }),
    );
    await page.emulateMedia({ media: "screen" });
  }
  await activate(page.getByRole("link", { name: "Back to dossier" }));
  await expect(
    page.getByRole("heading", { name: "Needs attention", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollHeight),
  ).toBeLessThan(8000);
  await page.screenshot({
    path: testInfo.outputPath("overview-final.png"),
    fullPage: false,
  });
});

test("search catalog and delete a whole dossier @desktop", async ({ page }) => {
  await page.goto("/");
  const input = page.getByLabel("Enter the property address");
  await input.fill("Teststraat 42 Gent");
  await input.press("Enter");
  await expect(
    page.getByRole("heading", {
      name: "Teststraat 42, 9000 Gent",
      exact: true,
    }),
  ).toBeVisible();
  await input.fill("Unrelated fictional street 999");
  await input.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Address not in the demo" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Create buyer dossier" }),
  ).toHaveCount(0);
  await input.fill("Teststraat 42 bus 1, 9000 Gent");
  await input.press("Enter");
  await expect(
    page.getByRole("heading", {
      name: "Teststraat 42 bus 1, 9000 Gent",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Create buyer dossier" }).click();
  if (evaluationToken) {
    await page.getByLabel("Access token").fill(evaluationToken);
    await page.getByRole("button", { name: "Connect", exact: true }).click();
  } else
    await page
      .getByRole("button", { name: "Start private evaluation" })
      .click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  const dossierPath = new URL(page.url()).pathname;
  const wid = dossierPath.split("/")[2];
  const remove = page.getByRole("button", { name: /^Delete dossier for/ });
  for (const width of [900, 393, 1440]) {
    await page.setViewportSize({ width, height: 1050 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await remove.click();
    await page.getByRole("button", { name: "Keep dossier" }).click();
    await expect(remove).toBeFocused();
  }
  await remove.click();
  const deleted = page.waitForResponse(
    (r) =>
      r.request().method() === "DELETE" &&
      new URL(r.url()).pathname === `/api/v1/workspaces/${wid}`,
  );
  await page
    .getByRole("button", { name: "Delete dossier permanently" })
    .click();
  expect((await deleted).status()).toBe(204);
  await expect(
    page.getByRole("button", { name: "Check property" }),
  ).toBeVisible();
  await expect(page.locator(`a[href^="/workspaces/${wid}/"]`)).toHaveCount(0);
  await page.reload();
  const list = await page.request.get("/api/v1/workspaces");
  expect((await list.json()).some((w: { id: string }) => w.id === wid)).toBe(
    false,
  );
  expect(
    (await page.request.get(`/api/v1/workspaces/${wid}/dossier`)).status(),
  ).toBe(404);
});

test("listing link → separate dossiers → isolated PDF upload", async ({
  page,
}) => {
  const listingUrl =
    "https://www.immoweb.be/nl/zoekertje/huis/te-koop/gent/9000/8811001";
  // Listing bytes and official fixtures are synthetic. Real-mode ownership and
  // current-date semantics are separately verified by backend integration tests.
  await page.route("**/api/v1/web-config", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      json: { ...(await response.json()), demo: false, listing_links: true },
    });
  });
  await page.route("**/api/v1/listing-preview", async (route) => {
    expect(route.request().postDataJSON().url).toBe(
      listingUrl + "?utm_source=sharing",
    );
    await route.fulfill({
      json: {
        status: "ADDRESS_FOUND",
        listing_url: listingUrl,
        address_query: "Teststraat 42, 9000 Gent",
        authority: "UNVERIFIED",
      },
    });
  });
  await page.goto("/");
  await page
    .getByLabel("Enter the property address")
    .fill(listingUrl + "?utm_source=sharing");
  await activate(page.getByRole("button", { name: "Check property" }));
  await expect(
    page.getByRole("status", { name: "Listing address result" }),
  ).toContainText("listing is unverified");
  await activate(page.getByRole("button", { name: "Create buyer dossier" }));
  if (evaluationToken) {
    await page.getByLabel("Access token").fill(evaluationToken);
    await page.getByRole("button", { name: "Connect", exact: true }).click();
  } else {
    const issued = page.waitForResponse(
      (r) =>
        new URL(r.url()).pathname === "/api/v1/development/session" &&
        r.status() === 200,
    );
    await page
      .getByRole("button", { name: "Start private evaluation" })
      .click();
    evaluationToken = (await (await issued).json()).token;
  }
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  const firstId = new URL(page.url()).pathname.split("/")[2];
  await activate(page.getByRole("link", { name: "Documents", exact: true }));
  await expect(
    page.getByRole("heading", { name: "No property documents yet" }),
  ).toBeVisible();
  await page
    .getByLabel("Upload property PDFs")
    .setInputFiles(path.resolve("e2e/fixtures/epc.pdf"));
  await page.getByRole("checkbox").check();
  await activate(page.getByRole("button", { name: "Continue", exact: true }));
  await expect(page.getByText("Analyzed", { exact: true })).toBeVisible({
    timeout: 20000,
  });
  const firstData = await (
    await page.request.get(`/api/v1/workspaces/${firstId}/dossier`)
  ).json();
  await activate(
    page
      .getByRole("link", { name: "Add another property", exact: true })
      .last(),
  );
  await page
    .getByLabel("Enter the property address")
    .fill("Teststraat 42 bus 1, 9000 Gent");
  await activate(page.getByRole("button", { name: "Check property" }));
  await activate(page.getByRole("button", { name: "Create buyer dossier" }));
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible();
  const secondId = new URL(page.url()).pathname.split("/")[2];
  expect(secondId).not.toBe(firstId);
  await activate(page.getByRole("link", { name: "Documents", exact: true }));
  await expect(
    page.getByRole("heading", { name: "No property documents yet" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "No property documents yet" }),
  ).toBeVisible();
  const secondData = await (
    await page.request.get(`/api/v1/workspaces/${secondId}/dossier`)
  ).json();
  expect(secondData.documents).toHaveLength(0);
  expect(
    (
      await page.request.get(
        `/api/v1/workspaces/${secondId}/documents/${firstData.documents[0].id}/content`,
      )
    ).status(),
  ).toBe(404);
  await activate(
    page
      .getByRole("link", { name: "Add another property", exact: true })
      .last(),
  );
  await expect(
    page.locator(`a[href="/workspaces/${firstId}/overview"]`),
  ).toBeVisible();
  await expect(
    page.locator(`a[href="/workspaces/${secondId}/overview"]`),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  if (test.info().project.name === "desktop") await accessible(page);
});
