import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import { api, ApiError } from "./api";
import { Assistant } from "./pages/Assistant";
import type { AssistantHome, Conversation } from "./contracts";

const home: AssistantHome = {
  mode: "simulated",
  processor: null,
  region: null,
  notice: null,
  retention_days: 30,
  question_limit: 300,
  suggestions: ["Does the flood report match?"],
  conversations: [],
};
const chat: Conversation = {
  workspace_id: "wid",
  id: "one",
  language: "en",
  title: "Flood report",
  updated_at: "2026-12-20",
  turns: [
    {
      question: "Is it confirmed?",
      created_at: "2026-12-20",
      stale: false,
      answer: {
        journey_sources: [],
        summary: "Report only.",
        claims: [
          {
            authority: "DOCUMENTED",
            text: "P-score: A",
            source: {
              document_id: "report",
              document_type: "FLOOD_REPORT",
              label: "Waterinfo",
              page: 3,
              association: "UNVERIFIED",
              human_url: "https://evil.invalid/",
              attribution: null,
            },
          },
        ],
        uncertainties: ["Parcel unknown"],
        actions: ["Ask the agent."],
        buyer_questions: [],
        follow_up: "What next?",
        simulated: true,
        origin: "simulation",
        clarification: null,
        interpretations: [],
        excerpts: [],
      },
    },
  ],
};

function mount() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 15000 } },
  });
  return render(
    <MemoryRouter>
      <QueryClientProvider client={client}>
        <Assistant wid="wid" revision="one" />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.spyOn(api, "assistant").mockResolvedValue(home);
  vi.spyOn(api, "conversation").mockResolvedValue(chat);
  vi.spyOn(api, "startConversation").mockResolvedValue({ ...chat, turns: [] });
  vi.spyOn(api, "ask").mockResolvedValue(chat);
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
});
afterEach(() => vi.restoreAllMocks());

it("uses the keyboard suggestion, resolves a private page and shows uncertainty", async () => {
  mount();
  const prompt = await screen.findByRole("button", {
    name: home.suggestions[0],
  });
  prompt.focus();
  await userEvent.keyboard("{Enter}");
  const input = screen.getByLabelText("Your question");
  expect(input).toHaveFocus();
  expect(input).toHaveValue(home.suggestions[0]);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(api.ask).toHaveBeenCalledWith("wid", "one", home.suggestions[0], null);
  expect(await screen.findByText("Parcel unknown")).toBeVisible();
  expect(screen.getByText("Match unconfirmed")).toBeVisible();
  expect(screen.getByRole("link", { name: /Waterinfo/ })).toHaveAttribute(
    "href",
    "/workspaces/wid/documents/report?page=3",
  );
  await userEvent.click(screen.getByRole("button", { name: "What next?" }));
  expect(input).toHaveValue("What next?");
});

it("restores stale replies and deletes a conversation after confirmation", async () => {
  vi.mocked(api.assistant).mockResolvedValue({
    ...home,
    conversations: [chat],
  });
  vi.mocked(api.conversation).mockResolvedValue({
    ...chat,
    turns: chat.turns.map((turn) => ({ ...turn, stale: true })),
  });
  vi.spyOn(api, "deleteConversation").mockResolvedValue();
  mount();
  expect(await screen.findByText(/Earlier answer/)).toBeVisible();
  expect(screen.queryByText("What next?")).toBeNull();
  await userEvent.click(
    screen.getByRole("button", { name: "Delete conversation" }),
  );
  vi.mocked(api.assistant).mockResolvedValue(home);
  await userEvent.click(
    screen.getByRole("button", { name: "Delete permanently" }),
  );
  expect(api.deleteConversation).toHaveBeenCalledWith("wid", "one");
  await waitFor(() => expect(screen.queryByText("Report only.")).toBeNull());
});

it("retries a missing assistant endpoint without claiming a conversation changed", async () => {
  vi.mocked(api.assistant).mockRejectedValueOnce(new ApiError(404));
  mount();
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("The assistant is unavailable");
  expect(alert).not.toHaveTextContent("conversation changed");
  expect(api.conversation).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByLabelText("Your question")).toBeVisible();
  expect(api.assistant).toHaveBeenCalledTimes(2);
});

it("keeps the dossier reachable without a provider", async () => {
  vi.mocked(api.assistant).mockResolvedValue({ ...home, mode: "disabled" });
  mount();
  expect(
    await screen.findByRole("link", { name: "Open overview" }),
  ).toHaveAttribute("href", "/workspaces/wid/overview");
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("starts a Dutch conversation and localizes the simulated state", async () => {
  mount();
  await userEvent.selectOptions(
    await screen.findByLabelText("Language for a new conversation"),
    "nl",
  );
  expect(await screen.findByText(/Lokale simulatie/)).toBeVisible();
  await userEvent.type(
    screen.getByLabelText("Uw vraag"),
    "Welke documenten ontbreken?",
  );
  await userEvent.click(screen.getByRole("button", { name: "Stel vraag" }));
  expect(api.startConversation).toHaveBeenCalledWith("wid", "nl");
});

it("allows retry after an explicit error and never automatically resends", async () => {
  vi.mocked(api.ask).mockRejectedValueOnce(new ApiError(504));
  mount();
  await userEvent.type(
    await screen.findByLabelText("Your question"),
    "Waterinfo?",
  );
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "could not be verified",
  );
  expect(api.ask).toHaveBeenCalledTimes(1);
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Report only.")).toBeVisible();
  expect(api.startConversation).toHaveBeenCalledTimes(1);
});

it("requires the contextual external notice before asking", async () => {
  vi.mocked(api.assistant).mockResolvedValue({
    ...home,
    mode: "openai",
    notice: "current",
    processor: "Reviewed processor",
    region: "EU",
  });
  vi.spyOn(api, "acknowledge").mockResolvedValue();
  mount();
  await userEvent.type(await screen.findByLabelText("Your question"), "EPC?");
  const submit = screen.getByRole("button", { name: "Ask" });
  expect(submit).toBeDisabled();
  await userEvent.click(screen.getByText("I have read this notice"));
  expect(api.acknowledge).toHaveBeenCalledWith("current");
  await userEvent.click(submit);
  expect(api.ask).toHaveBeenCalledWith("wid", "one", "EPC?", "current");
});

const contextual: AssistantHome = {
  ...home,
  mode: "contextual",
  notice: "policy",
  processor: "Test processor",
  region: "EU",
};
const preview = {
  question: "what does this mean?",
  focus: ["Soil"],
  observations: ["File 1 · Soil"],
  limitations: ["Check the original."],
  excerpts: ["File 1 · Visual inspection."],
  processor: "Test processor",
  region: "EU",
  notice: "policy",
  confirmation: "single",
};
it("reviews exactly one selection and requires a new review after cancellation", async () => {
  vi.mocked(api.assistant).mockResolvedValue(contextual);
  vi.spyOn(api, "reviewQuestion").mockResolvedValue(preview);
  vi.spyOn(api, "acknowledge").mockResolvedValue();
  mount();
  await userEvent.type(
    await screen.findByLabelText("Your question"),
    "What does this mean?",
  );
  await userEvent.click(screen.getByText("Review for AI explanation"));
  expect(await screen.findByRole("dialog")).toHaveTextContent(
    "File 1 · Visual inspection.",
  );
  expect(api.ask).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Keep local"));
  expect(api.acknowledge).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Review for AI explanation"));
  await userEvent.click(await screen.findByText("Confirm and send once"));
  expect(api.reviewQuestion).toHaveBeenCalledTimes(2);
  expect(api.acknowledge).toHaveBeenCalledWith("policy");
  expect(api.ask).toHaveBeenCalledWith(
    "wid",
    "one",
    "What does this mean?",
    "policy",
    "single",
  );
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("offers a local answer when external preparation fails", async () => {
  vi.mocked(api.assistant).mockResolvedValue(contextual);
  vi.spyOn(api, "reviewQuestion").mockRejectedValue(new ApiError(422));
  mount();
  await userEvent.type(
    await screen.findByLabelText("Your question"),
    "EPC for Alice?",
  );
  await userEvent.click(screen.getByText("Review for AI explanation"));
  expect(await screen.findByText(/cannot be shared safely/)).toBeVisible();
  expect(api.ask).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Ask locally"));
  expect(api.ask).toHaveBeenCalledWith("wid", "one", "EPC for Alice?", null);
});
it("shows Dutch simulated interpretations, source links and clarification", async () => {
  const answer = chat.turns[0].answer;
  const nl = {
    ...chat,
    language: "nl" as const,
    turns: [
      {
        ...chat.turns[0],
        answer: {
          ...answer,
          origin: "contextual_mock" as const,
          clarification: "Welk verslag bedoelt u?",
          interpretations: [
            {
              text: "Controleer de methode.",
              source: answer.claims[0].source,
              quote: "Visueel onderzoek",
              start: 0,
              end: 18,
            },
          ],
        },
      },
    ],
  };
  vi.mocked(api.assistant).mockResolvedValue({
    ...contextual,
    conversations: [nl],
  });
  vi.mocked(api.conversation).mockResolvedValue(nl);
  mount();
  expect(await screen.findByText("Gesimuleerde interpretatie")).toBeVisible();
  expect(screen.getByText("Welk verslag bedoelt u?")).toBeVisible();
  expect(screen.getByText("Visueel onderzoek")).toBeVisible();
  expect(screen.getAllByRole("link", { name: /pagina 3/ })).toHaveLength(2);
  expect(screen.getByText("Bekijk selectie voor AI-uitleg")).toBeVisible();
});

it.each([
  ["local_plan", "Local AI interpreted your question"],
  ["local_fallback", "This answer uses dossier rules only"],
  ["local", "Local answer"],
  ["local_plan_mock", "Simulated answer"],
] as const)(
  "identifies %s and shows a source excerpt without an AI paraphrase",
  async (origin, label) => {
    const answer = chat.turns[0].answer;
    const conversation = {
      ...chat,
      turns: [
        {
          ...chat.turns[0],
          answer: {
            ...answer,
            origin,
            simulated: origin === "local_plan_mock",
            excerpts: [
              {
                text: "Inspection method as printed",
                quote: "No sampling.",
                source: answer.claims[0].source,
                start: 2,
                end: 14,
              },
            ],
          },
        },
      ],
    };
    vi.mocked(api.assistant).mockResolvedValue({
      ...home,
      mode: "ollama",
      conversations: [conversation],
    });
    vi.mocked(api.conversation).mockResolvedValue(conversation);
    mount();
    expect(await screen.findByText(/Experimental local AI/)).toBeVisible();
    expect(await screen.findByText(new RegExp(label))).toBeVisible();
    expect(screen.getByText("No sampling.")).toBeVisible();
    expect(screen.getAllByRole("link", { name: /page 3/ })).toHaveLength(2);
    expect(
      screen.queryByText("Review for AI explanation"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/AI interpretation/)).not.toBeInTheDocument();
  },
);
