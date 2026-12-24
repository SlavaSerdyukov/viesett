import { test, expect } from "@playwright/test";

// Outside e2e/ so the ordinary suite never requests local inference.
test("planner, sources, fallback and durable follow-up", async ({ page }) => {
  const live = process.env.VIESETT_AUTHORIZE_M93 === "yes" && !process.env.CI;
  await page.goto("/");
  await page.getByRole("button", { name: "Explore a sample dossier" }).click();
  await page.getByRole("button", { name: "Start private evaluation" }).click();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Dossier completeness" }),
  ).toBeVisible({ timeout: 30000 });
  await page.getByRole("link", { name: "Assistant", exact: true }).click();
  await expect(page.getByText(/Experimental local AI/)).toBeVisible();
  const ask = async (question: string) => {
    await page.getByLabel("Your question").fill(question);
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    const turn = page.locator(".assistant-turn").last();
    await expect(turn).toContainText(question, { timeout: 25000 });
    return turn;
  };
  const pair = await ask(
    "Can you put the wiring report and the EPC side by side for me?",
  );
  await expect(pair).toContainText("non-compliance");
  await expect(pair).toContainText("Printed EPC label");
  await expect(pair).toContainText(
    live ? "Local AI interpreted" : "Simulated answer",
  );
  await pair
    .getByRole("link", { name: /Electrical inspection report.*page 1/ })
    .first()
    .click();
  await expect(page.getByText("Target page 1", { exact: true })).toBeVisible();
  await page.goBack();
  await expect(await ask("Explain that in simpler terms.")).toContainText(
    "non-compliance",
  );
  await page.reload();
  await expect(page.locator(".assistant-turn")).toHaveCount(2);
  if (!live) {
    for (const mode of ["invalid", "timeout"]) {
      const turn = await ask(
        "Can you put the EPC and wiring side by side for my " +
          mode +
          " check?",
      );
      await expect(turn).toContainText("This answer uses dossier rules only");
      await expect(turn).toContainText("non-compliance");
      await expect(turn).not.toContainText("Simulated answer");
    }
  }
  await page.getByRole("button", { name: "Delete conversation" }).click();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  await expect(page.locator(".assistant-turn")).toHaveCount(0);
});
