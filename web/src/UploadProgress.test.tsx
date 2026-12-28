import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { webcrypto, createHash } from "node:crypto";
import { Documents } from "./pages/Documents";
import { AccessContext } from "./access";
import { api, ApiError } from "./api";
import raw from "./test-fixture.json";
import type { DossierSnapshotResponse, DocumentOut } from "./contracts";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
const names = ["first.pdf", "second.pdf", "third.pdf"];
const data = structuredClone(raw) as DossierSnapshotResponse;
data.documents = [];
const bytes = "synthetic second file";
const receipt = {
  workspace_id: data.workspace.id,
  original_filename: "different-name.pdf",
  sha256: createHash("sha256").update(bytes).digest("hex"),
  status: "READY",
} as DocumentOut;

async function batch(
  error?: Error,
  options: {
    pause?: Promise<DossierSnapshotResponse>;
    empty?: boolean;
    duplicate?: boolean;
    receipts?: DocumentOut[];
  } = {},
) {
  vi.stubGlobal("crypto", webcrypto);
  const stored = vi.spyOn(Storage.prototype, "setItem");
  const list = vi
    .spyOn(api, "receipts")
    .mockResolvedValue(options.receipts ?? []);
  let first = true;
  const sent: string[] = [];
  vi.spyOn(api, "upload").mockImplementation(async (_id, file) => {
    sent.push(file.name);
    if (options.pause) return options.pause;
    if (file.name === names[1] && first && error) {
      first = false;
      throw error;
    }
    return data;
  });
  const uploads = vi.fn((f: () => Promise<void>) => void f());
  const client = new QueryClient();
  const view = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <AccessContext.Provider
          value={{
            connected: true,
            working: false,
            connect: vi.fn(),
            disconnect: vi.fn(),
            request: vi.fn(),
            uploads,
          }}
        >
          <Documents data={data} maxBytes={10485760} />
        </AccessContext.Provider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const files = names.map((name, i) => {
    const text =
      options.empty && i === 1
        ? ""
        : options.duplicate || i === 1
          ? bytes
          : name;
    const file = new File([text], name, { type: "application/pdf" });
    // jsdom's File does not implement Blob.arrayBuffer yet.
    file.arrayBuffer = async () => new TextEncoder().encode(text).buffer;
    return file;
  });
  await userEvent.upload(screen.getByLabelText("Upload property PDFs"), files);
  return { sent, stored, list, uploads, client, ...view };
}
const retry = () =>
  userEvent.click(
    screen.getByRole("button", { name: "Retry outstanding uploads" }),
  );

it.each([413, 415, 422])(
  "continues after %i and only retries the failed upload",
  async (code) => {
    const { sent, uploads, stored } = await batch(new ApiError(code));
    expect(await screen.findByText(/2 of 3 files received/)).toHaveTextContent(
      "1 file could not be uploaded.",
    );
    expect(screen.getByText(names[1]).parentElement).toHaveTextContent(
      code === 413 ? "smaller PDF" : "valid PDF",
    );
    expect(sent).toEqual(names);
    await retry();
    expect(await screen.findByText(/3 of 3 files received/)).toBeVisible();
    expect(sent).toEqual([...names, names[1]]);
    expect(uploads).toHaveBeenCalledTimes(2);
    expect(stored).not.toHaveBeenCalled();
  },
);
it("checks local bounds independently for each PDF", async () => {
  const { sent } = await batch(undefined, { empty: true });
  expect(await screen.findByText(/2 of 3 files received/)).toBeVisible();
  expect(sent).toEqual([names[0], names[2]]);
});
it.each([401, 403, 429, 503])(
  "pauses after %i and keeps the remaining file visible",
  async (code) => {
    const { sent, list } = await batch(new ApiError(code));
    expect(await screen.findByText("Not yet uploaded")).toBeVisible();
    expect(screen.getByText(names[1]).parentElement).toHaveTextContent(
      code === 503
        ? "temporarily unavailable"
        : code === 429
          ? "Wait a minute"
          : "Reconnect",
    );
    expect(sent).toEqual(names.slice(0, 2));
    if (code !== 503) expect(list).not.toHaveBeenCalled();
    else {
      await retry();
      expect(await screen.findByText(/3 of 3 files received/)).toBeVisible();
      expect(sent).toEqual([names[0], names[1], names[1], names[2]]);
    }
  },
);
it("recovers a lost reply using digest and workspace, including renamed duplicates", async () => {
  const { sent, list } = await batch(new Error("network"), {
    receipts: [receipt],
    duplicate: true,
  });
  expect(await screen.findByText(/3 of 3 files received/)).toBeVisible();
  expect(sent).toEqual(names);
  expect(list).toHaveBeenCalledWith(data.workspace.id);
  expect(screen.queryByText("Retry outstanding uploads")).toBeNull();
});
it("checks again before a manual retry and accepts a late receipt without resending", async () => {
  const { sent, list } = await batch(new Error("network"), {
    receipts: [
      { ...receipt, workspace_id: "other" },
      { ...receipt, original_filename: names[1], sha256: "different" },
    ],
  });
  expect(await screen.findByText(/Receipt uncertain/)).toBeVisible();
  expect(sent).toEqual(names.slice(0, 2));
  list.mockResolvedValueOnce([receipt]);
  await retry();
  expect(await screen.findByText(/3 of 3 files received/)).toBeVisible();
  expect(sent).toEqual(names);
});
it("does not resend while the receipt check is offline", async () => {
  const { sent, list } = await batch(new Error("network"));
  await screen.findByText(/Receipt uncertain/);
  list.mockRejectedValueOnce(new Error("still offline"));
  await retry();
  expect(await screen.findByText(/Receipt uncertain/)).toBeVisible();
  expect(sent).toEqual(names.slice(0, 2));
  expect(screen.getByText(names[2]).parentElement).toHaveTextContent(
    "Not yet uploaded",
  );
});
it("warns before reload and stops the queue on navigation without restoring private cache", async () => {
  let finish!: (value: DossierSnapshotResponse) => void;
  const pause = new Promise<DossierSnapshotResponse>((resolve) => {
    finish = resolve;
  });
  const { sent, unmount, stored, client } = await batch(undefined, { pause });
  expect(screen.getAllByText("Queued for upload")).toHaveLength(2);
  expect(
    window.dispatchEvent(new Event("beforeunload", { cancelable: true })),
  ).toBe(false);
  unmount();
  await act(async () => finish(data));
  await waitFor(() => expect(sent).toEqual([names[0]]));
  expect(
    window.dispatchEvent(new Event("beforeunload", { cancelable: true })),
  ).toBe(true);
  expect(client.getQueryData(["dossier", data.workspace.id])).toBeUndefined();
  expect(stored).not.toHaveBeenCalled();
});
