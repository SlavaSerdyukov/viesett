import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { api, configureBrowserSessions, setCsrf } from "./api";
import type {
  ListingPreview,
  PreviewResponse,
  DossierSnapshotResponse,
} from "./contracts";
import raw from "./test-fixture.json";

const fixture = raw as DossierSnapshotResponse;
const url =
  "https://www.immoweb.be/nl/zoekertje/huis/te-koop/gent/9000/8811001?utm_source=sharing";
function mount() {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
beforeEach(() => {
  vi.spyOn(api, "config").mockResolvedValue({
    demo: false,
    listing_links: true,
    development_session: false,
    browser_sessions: true,
    max_upload_bytes: 1024,
  });
  vi.spyOn(api, "restore").mockResolvedValue({
    authenticated: true,
    csrf_token: "test-csrf",
    expires_at: "2030-01-01T00:00:00Z",
  });
  vi.spyOn(api, "workspaces").mockResolvedValue([]);
  vi.spyOn(api, "listing").mockResolvedValue({
    status: "ADDRESS_FOUND",
    listing_url: url.split("?")[0],
    address_query: fixture.property.address,
    authority: "UNVERIFIED",
  });
  vi.spyOn(api, "preview").mockResolvedValue({
    status: "RESOLVED",
    property: fixture.property,
    choices: [],
    truncated: false,
    is_demo: false,
  });
});
afterEach(() => {
  vi.restoreAllMocks();
  configureBrowserSessions(false);
  setCsrf(null);
});

it("keeps the input unavailable until configuration and private-session restoration finish", async () => {
  let finish!: (value: Awaited<ReturnType<typeof api.config>>) => void;
  vi.mocked(api.config).mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  mount();
  expect(
    screen.queryByLabelText("Enter the property address"),
  ).not.toBeInTheDocument();
  await act(async () =>
    finish({
      demo: false,
      listing_links: true,
      development_session: false,
      browser_sessions: true,
      max_upload_bytes: 1024,
    }),
  );
  expect(
    await screen.findByLabelText("Enter the property address"),
  ).toHaveValue("");
  await userEvent.type(
    screen.getByLabelText("Enter the property address"),
    url,
  );
  expect(screen.getByLabelText("Enter the property address")).toHaveValue(url);
});

it("imports a listing address as an unverified hint, checks the official property and creates an independent dossier", async () => {
  const first = structuredClone(fixture),
    second = structuredClone(fixture);
  first.is_demo = false;
  first.workspace.id = "first-property";
  first.documents = [];
  second.is_demo = false;
  second.workspace.id = "second-property";
  second.property.address = "Otherstraat 7, 9000 Gent";
  second.documents = [];
  vi.spyOn(api, "create")
    .mockResolvedValueOnce(first)
    .mockResolvedValueOnce(second);
  vi.spyOn(api, "dossier").mockImplementation(async (id) =>
    id === "first-property" ? first : second,
  );
  mount();
  await screen.findByRole("button", { name: "Log out" });
  await userEvent.type(
    screen.getByLabelText("Enter the property address"),
    url,
  );
  await userEvent.click(screen.getByRole("button", { name: "Check property" }));
  await screen.findByRole("button", { name: "Create buyer dossier" });
  expect(api.listing).toHaveBeenCalledWith(url);
  expect(api.preview).toHaveBeenCalledWith({ query: fixture.property.address });
  expect(screen.getByRole("status")).toHaveTextContent("listing is unverified");
  await userEvent.click(
    screen.getByRole("button", { name: "Create buyer dossier" }),
  );
  await screen.findByRole("heading", { name: "Dossier completeness" });
  expect(api.create).toHaveBeenCalledExactlyOnceWith(
    {
      query: fixture.property.address,
    },
    expect.any(String),
  );
  await userEvent.click(
    screen.getAllByRole("link", { name: "Add another property" })[0],
  );
  await userEvent.type(
    screen.getByLabelText("Enter the property address"),
    second.property.address!,
  );
  vi.mocked(api.preview).mockResolvedValueOnce({
    status: "RESOLVED",
    property: second.property,
    choices: [],
    truncated: false,
    is_demo: false,
  });
  await userEvent.click(screen.getByRole("button", { name: "Check property" }));
  await userEvent.click(
    await screen.findByRole("button", { name: "Create buyer dossier" }),
  );
  await screen.findByRole("heading", { name: second.property.address! });
  expect(api.create).toHaveBeenLastCalledWith(
    {
      query: second.property.address,
    },
    expect.any(String),
  );
  expect(vi.mocked(api.create).mock.calls[0][1]).not.toBe(
    vi.mocked(api.create).mock.calls[1][1],
  );
  expect(api.listing).toHaveBeenCalledTimes(1);
});

it.each([
  "ADDRESS_REQUIRED",
  "UNAVAILABLE",
  "UNSUPPORTED_LINK",
  "DISABLED",
] as const)(
  "shows a usable address fallback for listing status %s without inventing a property",
  async (status) => {
    vi.mocked(api.listing).mockResolvedValue({
      status,
      listing_url: null,
      address_query: null,
      authority: "UNVERIFIED",
    });
    mount();
    await screen.findByRole("button", { name: "Log out" });
    const input = screen.getByLabelText("Enter the property address");
    await userEvent.type(input, url);
    await userEvent.click(
      screen.getByRole("button", { name: "Check property" }),
    );
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent(/address/i),
    );
    expect(api.preview).not.toHaveBeenCalled();
    expect(
      screen.queryByRole("button", { name: "Create buyer dossier" }),
    ).not.toBeInTheDocument();
    await userEvent.clear(input);
    await userEvent.type(input, fixture.property.address!);
    await userEvent.click(
      screen.getByRole("button", { name: "Check property" }),
    );
    await screen.findByRole("button", { name: "Create buyer dossier" });
    expect(api.preview).toHaveBeenCalledWith({
      query: fixture.property.address,
    });
  },
);

it("ignores a late listing response after a different address has been entered", async () => {
  let resolve!: (value: ListingPreview) => void;
  vi.mocked(api.listing).mockImplementationOnce(
    () =>
      new Promise((r) => {
        resolve = r;
      }),
  );
  mount();
  await screen.findByRole("button", { name: "Log out" });
  const input = screen.getByLabelText("Enter the property address");
  await userEvent.type(input, url);
  await userEvent.click(screen.getByRole("button", { name: "Check property" }));
  await userEvent.clear(input);
  await userEvent.type(input, "Otherstraat 7 Gent");
  await act(async () =>
    resolve({
      status: "ADDRESS_FOUND",
      listing_url: url,
      address_query: "OLD LISTING ADDRESS",
      authority: "UNVERIFIED",
    }),
  );
  expect(api.preview).not.toHaveBeenCalled();
  expect(input).toHaveValue("Otherstraat 7 Gent");
  expect(screen.queryByText(/OLD LISTING ADDRESS/)).not.toBeInTheDocument();
});

it("retains official ambiguity and independently submits the selected address identifiers", async () => {
  const candidate: PreviewResponse = {
    status: "NEEDS_SELECTION",
    property: { ...fixture.property, address: null },
    choices: [
      { address_id: "101", unit_id: null, label: "First address" },
      { address_id: "102", unit_id: null, label: "Second address" },
    ],
    truncated: false,
    is_demo: false,
  };
  vi.mocked(api.preview).mockResolvedValueOnce(candidate);
  mount();
  await screen.findByRole("button", { name: "Log out" });
  await userEvent.type(
    screen.getByLabelText("Enter the property address"),
    url,
  );
  await userEvent.click(screen.getByRole("button", { name: "Check property" }));
  expect(
    await screen.findByRole("button", { name: "Continue" }),
  ).toBeDisabled();
  await userEvent.click(screen.getByRole("radio", { name: "Second address" }));
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await screen.findByRole("button", { name: "Create buyer dossier" });
  expect(api.preview).toHaveBeenLastCalledWith({
    query: fixture.property.address,
    selected_address_object_id: "102",
    selected_building_unit_object_id: undefined,
  });
});

it("reuses the same opaque creation key after a lost response", async () => {
  const create = vi
    .spyOn(api, "create")
    .mockRejectedValueOnce(new Error("Reply lost"))
    .mockResolvedValueOnce(fixture);
  vi.spyOn(api, "dossier").mockResolvedValue(fixture);
  mount();
  await screen.findByRole("button", { name: "Log out" });
  await userEvent.type(
    screen.getByLabelText("Enter the property address"),
    "Teststraat 42",
  );
  await userEvent.click(screen.getByRole("button", { name: "Check property" }));
  const button = await screen.findByRole("button", {
    name: "Create buyer dossier",
  });
  await userEvent.click(button);
  await screen.findByText("Reply lost");
  await userEvent.click(button);
  await screen.findByRole("heading", { name: "Dossier completeness" });
  expect(create).toHaveBeenCalledTimes(2);
  expect(create.mock.calls[0][1]).toMatch(
    /^[a-f0-9]{8}-[a-f0-9]{4}-7[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/,
  );
  expect(create.mock.calls[0]).toEqual(create.mock.calls[1]);
});
