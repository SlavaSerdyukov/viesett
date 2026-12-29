import { say } from "./language";
import type {
  DocumentOut,
  PurchaseJourney,
  HandoffItem,
  CreateTask,
  TrackTask,
  RemoveTask,
  SetDecision,
  DossierSnapshotResponse as Dossier,
  PolicyOut,
  PreviewResponse,
  SessionResponse,
  WebConfigResponse,
  WorkspaceOut,
  BrowserSessionResponse,
  ListingPreview,
  AssistantHome,
  ContextReview,
  Conversation,
} from "./contracts";
let token: string | null = null;
let browserSessions = false;
let csrf: string | null = null;
export function configureBrowserSessions(enabled: boolean) {
  browserSessions = enabled;
  if (enabled) token = null;
}
export function setCsrf(value: string | null) {
  csrf = value;
}
export function setToken(value: string | null) {
  token = value;
}
export class ApiError extends Error {
  constructor(public status: number) {
    super(
      status === 401
        ? say(
            "Your private session has ended. Reconnect to continue.",
            "Je privésessie is verlopen. Maak opnieuw verbinding.",
          )
        : status === 429
          ? say(
              "Too many requests. Please wait a minute before trying again.",
              "Te veel aanvragen. Probeer over een minuut opnieuw.",
            )
          : status === 403
            ? say(
                "This action could not be verified. Reload your private session and try again.",
                "De actie kon niet worden geverifieerd. Herlaad je privésessie en probeer opnieuw.",
              )
            : status === 404
              ? say(
                  "This dossier or document is not available to this session.",
                  "Dit dossier of document is niet beschikbaar in deze sessie.",
                )
              : status === 413
                ? say(
                    "This PDF is too large. Choose a smaller file.",
                    "Deze pdf is te groot. Kies een kleiner bestand.",
                  )
                : status === 409
                  ? say(
                      "The dossier changed or a required acknowledgement is missing. Refresh and try again.",
                      "Het dossier is gewijzigd of een vereiste bevestiging ontbreekt. Vernieuw en probeer opnieuw.",
                    )
                  : status === 422 || status === 415
                    ? say(
                        "Please check the input and use a supported PDF.",
                        "Controleer je invoer en gebruik een ondersteunde pdf.",
                      )
                    : say(
                        "The service could not complete this request. Please try again.",
                        "De aanvraag is niet gelukt. Probeer opnieuw.",
                      ),
    );
  }
}
export async function request<T>(
  path: string,
  init: RequestInit = {},
  authenticated = true,
): Promise<T> {
  if (init.signal) {
    // Let an immediately unmounted view cancel before the read reaches the server.
    await Promise.resolve();
    init.signal.throwIfAborted();
  }
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, {
      ...init,
      credentials: authenticated && browserSessions ? "same-origin" : "omit",
      cache: "no-store",
      headers: {
        ...(init.body instanceof Blob
          ? {}
          : { "Content-Type": "application/json" }),
        ...(authenticated && token ? { Authorization: `Bearer ${token}` } : {}),
        ...(authenticated &&
        browserSessions &&
        csrf &&
        !["GET", "HEAD"].includes(init.method ?? "GET")
          ? { "X-CSRF-Token": csrf }
          : {}),
        ...init.headers,
      },
    });
  } catch {
    throw new Error(
      say(
        "Connection interrupted. Your property has not been marked as invalid. Try again.",
        "Verbinding onderbroken. Het pand is niet als ongeldig gemarkeerd. Probeer opnieuw.",
      ),
    );
  }
  if (!response.ok) {
    if (
      response.status === 401 &&
      authenticated &&
      browserSessions &&
      !["/browser-session", "/browser-session/exchange"].includes(path)
    )
      window.dispatchEvent(new Event("viesett-session-expired"));
    throw new ApiError(response.status);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}
export type Selection = {
  query: string;
  selected_address_object_id?: string;
  selected_building_unit_object_id?: string;
};
export const api = {
  journey: (id: string) =>
    request<PurchaseJourney>(`/workspaces/${id}/journey`),
  changeJourney: (
    id: string,
    change: CreateTask | TrackTask | RemoveTask | SetDecision,
  ) =>
    request<PurchaseJourney>(`/workspaces/${id}/journey`, {
      method: "POST",
      body: JSON.stringify(change),
    }),
  handoffItems: (id: string) =>
    request<HandoffItem[]>(`/workspaces/${id}/journey/handoff`),
  assistant: (id: string, language: Conversation["language"]) =>
    request<AssistantHome>(`/workspaces/${id}/assistant?language=${language}`),
  conversation: (id: string, cid: string) =>
    request<Conversation>(
      `/workspaces/${id}/assistant/conversations/${encodeURIComponent(cid)}`,
    ),
  startConversation: (id: string, language: Conversation["language"]) =>
    request<Conversation>(`/workspaces/${id}/assistant/conversations`, {
      method: "POST",
      body: JSON.stringify({ language }),
    }),
  reviewQuestion: (id: string, cid: string, question: string) =>
    request<ContextReview>(
      `/workspaces/${id}/assistant/conversations/${cid}/preview`,
      { method: "POST", body: JSON.stringify({ question }) },
    ),
  ask: (
    id: string,
    cid: string,
    question: string,
    notice: string | null,
    confirmation?: string,
  ) =>
    request<Conversation>(
      `/workspaces/${id}/assistant/conversations/${cid}/messages`,
      {
        method: "POST",
        body: JSON.stringify({ question, notice, confirmation }),
      },
    ),
  deleteConversation: (id: string, cid: string) =>
    request<void>(`/workspaces/${id}/assistant/conversations/${cid}`, {
      method: "DELETE",
    }),
  config: () => request<WebConfigResponse>("/web-config", {}, false),
  preview: (selection: Selection) =>
    request<PreviewResponse>(
      "/property-preview",
      { method: "POST", body: JSON.stringify(selection) },
      false,
    ),
  listing: (url: string) =>
    request<ListingPreview>(
      "/listing-preview",
      {
        method: "POST",
        body: JSON.stringify({ url }),
      },
      false,
    ),
  session: () =>
    request<SessionResponse>("/development/session", { method: "POST" }, false),
  exchange: (accessToken: string) =>
    request<BrowserSessionResponse>("/browser-session/exchange", {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    }),
  restore: () => request<BrowserSessionResponse>("/browser-session"),
  logout: () => request<void>("/browser-session/logout", { method: "POST" }),
  workspaces: (signal?: AbortSignal) =>
    request<WorkspaceOut[]>("/workspaces", { signal }),
  removeDossier: (id: string) =>
    request<void>(`/workspaces/${id}`, { method: "DELETE" }),
  create: (selection: Selection, key: string) =>
    request<Dossier>("/dossiers", {
      method: "POST",
      headers: { "Idempotency-Key": key },
      body: JSON.stringify(selection),
    }),
  demo: () => request<Dossier>("/development/demo-dossier", { method: "POST" }),
  dossier: (id: string, signal?: AbortSignal) =>
    request<Dossier>(`/workspaces/${id}/dossier`, { signal }),
  answerContext: (id: string, value: string, code = "KNOWN_DEED_DATE") =>
    request<Dossier>(`/workspaces/${id}/context/${code}`, {
      method: "POST",
      body: JSON.stringify({ value }),
    }),
  clearContext: (id: string, code = "KNOWN_DEED_DATE") =>
    request<Dossier>(`/workspaces/${id}/context/${code}`, {
      method: "DELETE",
    }),
  refresh: (id: string) =>
    request<Dossier>(`/workspaces/${id}/refresh`, {
      method: "POST",
      body: JSON.stringify({ public_sources: true }),
    }),
  resolve: (id: string, selection: Selection) =>
    request<unknown>(`/workspaces/${id}/property-resolution`, {
      method: "POST",
      body: JSON.stringify(selection),
    }),
  retry: (wid: string, did: string) =>
    request<unknown>(`/workspaces/${wid}/documents/${did}/analyze`, {
      method: "POST",
      body: "{}",
    }),
  policies: () => request<PolicyOut[]>("/policies"),
  acknowledge: (id: string) =>
    request<void>("/me/policy-acknowledgements", {
      method: "POST",
      body: JSON.stringify({ policy_version_id: id }),
    }),
  receipts: (id: string) =>
    request<DocumentOut[]>("/workspaces/" + id + "/documents"),
  upload: (id: string, file: File) =>
    request<Dossier>(`/workspaces/${id}/document-intake`, {
      method: "POST",
      headers: {
        "Content-Type": "application/pdf",
        "X-Filename": encodeURIComponent(file.name),
      },
      body: file,
    }),
  remove: (wid: string, did: string) =>
    request<void>(`/workspaces/${wid}/documents/${did}`, { method: "DELETE" }),
  classify: (wid: string, did: string, kind: string) =>
    request<unknown>(`/workspaces/${wid}/documents/${did}/analyze`, {
      method: "POST",
      body: JSON.stringify({ manual_kind: kind }),
    }),
  draft: (id: string, kinds: string[], language = "en") =>
    request<{ generated_text: string }>(
      `/workspaces/${id}/document-request-draft`,
      {
        method: "POST",
        body: JSON.stringify({
          requested_document_types: kinds,
          language,
        }),
      },
    ),
};
export async function privatePdf(
  wid: string,
  did: string,
  signal: AbortSignal,
): Promise<string> {
  const response = await fetch(
    `/api/v1/workspaces/${wid}/documents/${did}/content`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: browserSessions ? "same-origin" : "omit",
      cache: "no-store",
      signal,
    },
  );
  if (!response.ok) {
    if (response.status === 401 && browserSessions)
      window.dispatchEvent(new Event("viesett-session-expired"));
    throw new ApiError(response.status);
  }
  return URL.createObjectURL(await response.blob());
}
