import { afterEach, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { api, ApiError } from "./api";
import { App, WorkspaceLoadError } from "./App";
import { SavedStatus } from "./pages/SavedStatus";
import { summary } from "./pages/BuyerSummary";
import { dutchDossier, dutchText } from "./dutch";
import { language, selectLanguage } from "./language";
import raw from "./test-fixture.json";
import type { DossierSnapshotResponse } from "./contracts";

function synthetic() {
  return structuredClone(raw) as DossierSnapshotResponse;
}
function mount(body: React.ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{body}</MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("blocks address entry until configuration has recovered", async () => {
  const config = vi
    .spyOn(api, "config")
    .mockRejectedValueOnce(new ApiError(503))
    .mockResolvedValue({
      development_session: false,
      browser_sessions: false,
      demo: true,
      listing_links: false,
      max_upload_bytes: 10 * 1024 * 1024,
    });
  mount(<App />);
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Check your connection",
  );
  expect(screen.queryByLabelText("Enter the property address")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(
    await screen.findByLabelText("Enter the property address"),
  ).toBeVisible();
  expect(config).toHaveBeenCalledTimes(2);
});
it("checks only the chosen property, cancels in-flight reads and forgets the closed view", async () => {
  const d = synthetic();
  const request = vi
    .spyOn(api, "dossier")
    .mockImplementationOnce(() => new Promise(() => {}))
    .mockResolvedValue(d);
  const client = mount(
    <>
      <SavedStatus id="one" name="First" />
      <SavedStatus id="two" name="Second" />
    </>,
  );
  expect(request).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("button", { name: /Check status · Second/ }),
  );
  expect(request.mock.calls[0][0]).toBe("two");
  const signal = request.mock.calls[0][1];
  await userEvent.click(screen.getByRole("button", { name: /Hide status/ }));
  expect(signal?.aborted).toBe(true);
  await userEvent.click(
    screen.getByRole("button", { name: /Check status · Second/ }),
  );
  expect(await screen.findByText(/Supplied files/)).toBeVisible();
  expect(request).toHaveBeenCalledTimes(2);
  await userEvent.click(screen.getByRole("button", { name: /Hide status/ }));
  await waitFor(() =>
    expect(client.getQueryData(["dossier", "two"])).toBeUndefined(),
  );
});
it("keeps unavailable status distinct from a dossier with no documents", async () => {
  const d = synthetic();
  d.documents = [];
  vi.spyOn(api, "dossier")
    .mockRejectedValueOnce(new ApiError(503))
    .mockResolvedValue(d);
  mount(<SavedStatus id="one" name="Demo" />);
  await userEvent.click(screen.getByRole("button"));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Status unavailable",
  );
  expect(screen.queryByText(/Supplied files/)).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText(/Supplied files/)).toHaveTextContent(/0/);
});
it("avoids a second network request for a read canceled on mount", async () => {
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  const cancel = new AbortController();
  const operation = api.dossier("demo", cancel.signal);
  cancel.abort();
  await expect(operation).rejects.toMatchObject({ name: "AbortError" });
  expect(network).not.toHaveBeenCalled();
});
it("only saves an explicit language preference and works if storage is unavailable", () => {
  const setItem = vi.fn();
  vi.stubGlobal("localStorage", { setItem });
  selectLanguage("fr");
  expect(setItem).not.toHaveBeenCalled();
  selectLanguage("nl");
  expect(setItem.mock.calls).toEqual([["viesett.language", "nl"]]);
  expect(new ApiError(429).message).toContain("Te veel aanvragen");
  setItem.mockImplementation(() => {
    throw new Error("disabled");
  });
  selectLanguage("en");
  expect(language()).toBe("en");
});
it("localizes controlled copy without changing evidence, quotations, source identity or request language", () => {
  const d = synthetic();
  const original = "Electrical inspection is non-conforming";
  d.evidence[0].value = original;
  d.documents[0].filename = "My original.pdf";
  const before = structuredClone(d);
  const nl = dutchDossier(d);
  expect(
    nl.findings.find((f) => f.code === "BE_ELECTRICAL_NEGATIVE_SALE")?.title,
  ).toBe("Elektrische keuring is niet conform");
  expect(nl.evidence[0].value).toBe(original);
  expect(nl.documents[0].filename).toBe("My original.pdf");
  expect(
    nl.evidence.map((e) => e.sources.map((s) => [s.document_id, s.page])),
  ).toEqual(
    d.evidence.map((e) => e.sources.map((s) => [s.document_id, s.page])),
  );
  expect(nl.questions.map((q) => q.question_text)).toEqual(
    d.questions.map((q) => q.question_text),
  );
  expect(nl.completeness).toEqual(d.completeness);
  expect(d).toEqual(before);
});
it("preserves provisional deadline qualifications and keeps unknown wording explicit", () => {
  const original =
    "For a qualifying transfer, the current baseline targets EPC D or better within six years. Provisional deadline using an unverified buyer-provided deed date (confirm with your notary): 2031-02-28.";
  expect(dutchText(original)).toMatch(
    /zes jaar.*onbevestigde.*notaris.*2031-02-28/,
  );
  expect(dutchText(original + " New caveat.")).toBe(
    "Oorspronkelijke toelichting (EN) · " + original + " New caveat.",
  );
});
it("prevents stale or mismatched material from entering the shared property summary", () => {
  const d = synthetic();
  d.property.stale = true;
  expect(summary(d, false).selected).toEqual([]);
  d.property.stale = false;
  for (const doc of d.documents) doc.association = "MISMATCH";
  expect(summary(d, true).selected).toEqual([]);
});

it("offers recovery from an unavailable route chunk without replaying any upload", () => {
  const network = vi.fn();
  vi.stubGlobal("fetch", network);
  mount(<WorkspaceLoadError />);
  expect(screen.getByRole("alert")).toHaveTextContent(
    "before retrying an upload",
  );
  expect(screen.getByRole("link", { name: "My dossiers" })).toHaveAttribute(
    "href",
    "/#dossiers",
  );
  expect(screen.getByRole("button", { name: "Reload page" })).toBeEnabled();
  expect(network).not.toHaveBeenCalled();
});
