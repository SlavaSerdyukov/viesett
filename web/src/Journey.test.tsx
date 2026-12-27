import { render, screen, within, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import { api, ApiError } from "./api";
import { Journey } from "./pages/Journey";
import { HandoffSelection } from "./HandoffSelection";
import type {
  Action,
  DossierSnapshotResponse,
  PurchaseJourney,
} from "./contracts";
import fixture from "./test-fixture.json";

const data = fixture as unknown as DossierSnapshotResponse;
const request: Action = {
  key: "sys_test",
  kind: "REQUEST",
  origin: "FL_SOIL_REQUIRED",
  status: "AWAITING",
  stage: "COLLECTION",
  recipient: "SELLER",
  title: "Request the soil certificate",
  title_nl: "Vraag het bodemattest op",
  reason: "Missing certificate",
  reason_nl: "Het attest ontbreekt",
  request: "Please send the soil certificate.",
  request_nl: "Graag het bodemattest.",
  question_key: "soil-certificate",
  sources: [],
  finding_ids: ["f1"],
  options: ["OPEN", "AWAITING", "REQUESTED", "COMPLETED"],
  priority: 2,
  changed: false,
  note: "",
  target_date: null,
  completed_at: null,
};
const view: PurchaseJourney = {
  revision: "first",
  actions: [request],
  decision: null,
  focus: "COLLECTION",
  intent: "PURCHASE",
  history: [],
  limited: false,
  decision_needs_review: false,
};
const own: Action = {
  ...request,
  key: "own_personal",
  kind: "PERSONAL",
  status: "OPEN",
  recipient: "BUYER",
  title: "Meet the surveyor",
  origin: "buyer",
  request: null,
  question_key: null,
  finding_ids: [],
  options: ["OPEN", "COMPLETED"],
};
function mount(nl = false, archived = false) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const onLanguage = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <Journey
          data={
            archived
              ? {
                  ...data,
                  workspace: { ...data.workspace, status: "ARCHIVED" },
                }
              : data
          }
          nl={nl}
          onLanguage={onLanguage}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return userEvent.setup();
}
beforeEach(() => {
  vi.spyOn(api, "journey").mockResolvedValue(view);
  vi.spyOn(api, "changeJourney").mockResolvedValue(view);
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
});
afterEach(() => vi.restoreAllMocks());

it("filters in Dutch and exposes localized copy, controlled states and links", async () => {
  const user = mount(true);
  await user.selectOptions(
    await screen.findByLabelText("Filter op ontvanger"),
    "NOTARY",
  );
  expect(screen.getByText(/Geen acties/)).toBeVisible();
  await user.click(screen.getByText("Alle open acties"));
  await user.click(
    screen.getByRole("button", { name: /Vraag het bodemattest op/ }),
  );
  expect(screen.getByRole("dialog")).toHaveTextContent(
    "Graag het bodemattest.",
  );
  expect(screen.getByText("Bekijk bevinding")).toHaveAttribute(
    "href",
    expect.stringContaining("#finding-f1"),
  );
  expect(screen.getByText("Bekijk vraag")).toHaveAttribute(
    "href",
    expect.stringContaining("#question-soil-certificate"),
  );
  expect(
    within(screen.getByLabelText("Status van de actie")).getAllByRole("option"),
  ).toHaveLength(4);
  expect(screen.queryByText("Taak verwijderen")).toBeNull();
});

it("recovers from a failed read without creating any data", async () => {
  vi.mocked(api.journey).mockRejectedValueOnce(new ApiError(503));
  const user = mount();
  await user.click(await screen.findByRole("button", { name: "Try again" }));
  expect(
    await screen.findByRole("button", { name: /Request the soil certificate/ }),
  ).toBeVisible();
  expect(api.changeJourney).not.toHaveBeenCalled();
});
it("prevents a stale editor from overwriting a newer edit", async () => {
  vi.mocked(api.changeJourney).mockRejectedValue(new ApiError(409));
  vi.mocked(api.journey)
    .mockResolvedValueOnce(view)
    .mockResolvedValue({ ...view, revision: "second" });
  const user = mount();
  await user.click(
    await screen.findByRole("button", { name: /Request the soil certificate/ }),
  );
  await user.type(screen.getByLabelText("Private note"), "My private note");
  await user.click(screen.getByText("Save changes"));
  expect(await screen.findByText(/Close and reopen/)).toBeVisible();
  expect(screen.getByText("Save changes")).toBeDisabled();
  expect(api.changeJourney).toHaveBeenCalledWith(data.workspace.id, {
    operation: "track",
    revision: "first",
    note: "My private note",
    target_date: null,
    status: "AWAITING",
    key: request.key,
  });
});
it("creates a clearly personal task, requires explicit removal and never sends an origin", async () => {
  vi.mocked(api.changeJourney).mockResolvedValueOnce({
    ...view,
    actions: [request, own],
    revision: "second",
  });
  const user = mount();
  await user.click(await screen.findByText("Add task"));
  await user.type(screen.getByLabelText("Task name"), own.title);
  await user.click(
    within(screen.getByRole("dialog")).getByRole("button", {
      name: "Add task",
    }),
  );
  expect(await screen.findByText(own.title)).toBeVisible();
  expect(api.changeJourney).toHaveBeenCalledWith(data.workspace.id, {
    operation: "create",
    revision: "first",
    title: own.title,
    note: "",
    target_date: null,
    stage: "COLLECTION",
    recipient: "BUYER",
  });
  await user.click(screen.getByText(own.title));
  await user.click(screen.getByText("Remove task"));
  expect(api.changeJourney).toHaveBeenCalledTimes(1);
  await user.click(screen.getByText("Confirm removal"));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(api.changeJourney).toHaveBeenLastCalledWith(data.workspace.id, {
    operation: "remove",
    revision: "second",
    key: own.key,
  });
});
it("keeps decisions personal and shows gaps even after buyer completion", async () => {
  vi.mocked(api.journey).mockResolvedValue({
    ...view,
    actions: [{ ...request, status: "COMPLETED" }],
  });
  const user = mount();
  expect(await screen.findByText(/No actions in this view/)).toBeVisible();
  expect(
    screen.getByRole("link", { name: /Missing or incomplete/ }),
  ).toHaveTextContent("1");
  await user.selectOptions(screen.getByLabelText("My decision"), "PAUSED");
  await waitFor(() =>
    expect(api.changeJourney).toHaveBeenCalledWith(data.workspace.id, {
      operation: "decide",
      decision: "PAUSED",
      revision: "first",
    }),
  );
});
it("keeps archived workspaces read only", async () => {
  const user = mount(false, true);
  expect(await screen.findByText("Add task")).toBeDisabled();
  expect(screen.getByLabelText("My decision")).toBeDisabled();
  await user.click(
    screen.getByRole("button", { name: /Request the soil certificate/ }),
  );
  expect(screen.getByText("Save changes")).toBeDisabled();
});
it("adds only explicitly selected questions to a handoff and clears on refresh", async () => {
  const user = userEvent.setup();
  const get = vi.spyOn(api, "handoffItems").mockResolvedValue([
    {
      key: "test",
      question: "Which repairs remain?",
      question_nl: "Welke herstellingen blijven over?",
      recipient: "SELLER",
      status: "REQUESTED",
    },
  ]);
  render(<HandoffSelection wid="sample" />);
  expect(get).not.toHaveBeenCalled();
  await user.click(screen.getByText("Select buyer follow-ups"));
  const option = await screen.findByRole("checkbox");
  expect(option).not.toBeChecked();
  expect(screen.queryByRole("listitem")).toBeNull();
  await user.click(option);
  expect(screen.getByRole("listitem")).toHaveTextContent("Seller · Requested");
  await user.click(screen.getByText("Refresh and clear selections"));
  expect(screen.queryByRole("listitem")).toBeNull();
});
