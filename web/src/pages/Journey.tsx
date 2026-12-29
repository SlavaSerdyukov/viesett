import { useState, useRef } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Check,
  ChevronRight,
  Clock3,
  FileSearch,
  Files,
  House,
  ListChecks,
  MessagesSquare,
  Plus,
  Scale,
  BookOpenCheck,
  ClipboardList,
  FolderOpen,
  MessageCircle,
  UserRound,
  TriangleAlert,
} from "lucide-react";
import { api, ApiError } from "../api";
import type {
  DossierSnapshotResponse as Dossier,
  Action,
  PurchaseJourney,
} from "../contracts";
import { Busy } from "../components";
import {
  closed,
  roles,
  stageLabels,
  statuses,
  dateText,
  labelFor,
  type Translate,
} from "../journey-copy";
import { ActionEditor, type Editor, type Edit } from "./ActionEditor";
import "../journey.css";

const symbols = {
  DISCOVERY: House,
  COLLECTION: Files,
  REVIEW: FileSearch,
  CLARIFICATIONS: MessagesSquare,
  DECISION: Scale,
  NOTARY: BookOpenCheck,
};
type Stage = Action["stage"];
const categories = [
  "active",
  "documents",
  "questions",
  "personal",
  "closed",
  "history",
] as const;
type Category = (typeof categories)[number];
function inGroup(a: Action, group: Category) {
  if (group === "active") return !closed(a);
  if (group === "closed") return closed(a);
  if (group === "personal") return a.kind === "PERSONAL";
  if (group === "documents")
    return ["REQUEST", "COPY", "ASSOCIATION"].includes(a.kind);
  return ["QUESTION", "CONFLICT", "ISSUE"].includes(a.kind);
}
function marker(a: Action) {
  if (a.status === "COMPLETED") return Check;
  if (["REQUESTED", "AWAITING"].includes(a.status)) return Clock3;
  if (a.kind === "PERSONAL") return UserRound;
  if (a.kind === "QUESTION") return MessageCircle;
  if (a.kind === "ASSOCIATION" || a.kind === "ISSUE" || a.kind === "CONFLICT")
    return TriangleAlert;
  return a.kind === "REQUEST" ? FolderOpen : ListChecks;
}

function earlierName(a: PurchaseJourney["history"][number], t: Translate) {
  if (a.title) return a.title;
  const subjects: Record<string, string> = {
    FL_SOIL_REQUIRED: t("Soil certificate", "Bodemattest"),
    FL_EPC_REQUIRED: "EPC",
    BE_ELECTRICAL_REQUIRED: t("Electrical inspection", "Elektrische keuring"),
    "question:electrical-works": t(
      "Electrical repairs",
      "Elektrische herstellingen",
    ),
    LATEST_APPROVED_BALANCE_SHEET: t(
      "Latest approved balance sheet",
      "Laatst goedgekeurde balans",
    ),
    DOCUMENT_PROPERTY_ASSOCIATION: t(
      "Property match",
      "Koppeling met het pand",
    ),
    "readable-copy": t("Clearer document copy", "Duidelijkere kopie"),
  };
  return (
    subjects[a.origin] ??
    stageLabels(t)[a.stage] + " · " + roles(t)[a.recipient]
  );
}

function DecisionReview({
  data,
  view,
  t,
  nl,
  disabled,
  save,
}: {
  data: Dossier;
  view: PurchaseJourney;
  t: Translate;
  nl: boolean;
  disabled: boolean;
  save: (e: Edit) => void;
}) {
  const base = "/workspaces/" + data.workspace.id + "/";
  const p = data.property;
  const confirmed = p.address_id && p.status === "RESOLVED" && !p.stale;
  const counts = (category: string) =>
    data.findings.filter((f) => f.category === category);
  const issues = counts("DOCUMENTED_ISSUE");
  const conflicts = counts("CONFLICTING_INFORMATION");
  const pending = view.actions.filter((a) => !closed(a));
  const missing = view.actions.filter((a) => a.kind === "REQUEST");
  const unsure = view.actions.filter((a) => a.kind === "ASSOCIATION");
  const professional = pending.filter((a) =>
    ["SPECIALIST", "NOTARY"].includes(a.recipient),
  );
  const facts = [
    [
      t("Documented issues", "Gedocumenteerde problemen"),
      issues.length,
      "findings",
    ],
    [
      t("Missing or incomplete", "Ontbrekend of onvolledig"),
      missing.length,
      "documents",
    ],
    [
      t("Conflicting information", "Tegenstrijdige gegevens"),
      conflicts.length,
      "findings",
    ],
    [
      t("Unconfirmed matches", "Onbevestigde koppelingen"),
      unsure.length,
      "documents",
    ],
    [
      t("Professional questions", "Vragen voor deskundigen"),
      professional.length,
      "questions",
    ],
  ] as const;
  const choices = {
    REVIEWING: t("Continue reviewing", "Verder bekijken"),
    PAUSED: t("Pause for now", "Voorlopig pauzeren"),
    STOPPED: t("Stop considering", "Niet verder overwegen"),
  };
  return (
    <aside className="j-review">
      <div className="j-summary">
        <h3>{t("Before you decide", "Voor je beslist")}</h3>
        <p>
          {confirmed
            ? t("Official address confirmed", "Officieel adres bevestigd")
            : t(
                "Check the property identity",
                "Controleer de identiteit van het pand",
              )}
          {confirmed && p.parcels.length > 0 && " · " + p.parcels.join(", ")}
        </p>
        {view.intent && (
          <p>
            {t("Your context", "Je context")} ·{" "}
            {view.intent === "PURCHASE"
              ? t("Considering a purchase", "Aankoop overwegen")
              : view.intent === "OTHER"
                ? t("Other situation", "Andere situatie")
                : t("Undecided", "Nog niet beslist")}
          </p>
        )}
        <div className="j-matters">
          {facts.map(([text, count, path]) => (
            <Link key={text} to={base + path}>
              {text}
              <span>
                {count}
                <ChevronRight size={13} />
              </span>
            </Link>
          ))}
        </div>
        <details>
          <summary>{t("Review the details", "Bekijk de details")}</summary>
          <ul>
            {[...issues, ...conflicts].map((f) => (
              <li key={f.id}>
                <Link to={base + "findings#finding-" + f.id}>
                  {nl && f.code === "BE_ELECTRICAL_NEGATIVE_SALE"
                    ? "Elektrische keuring is niet conform"
                    : nl && f.code === "FL_ASBESTOS_ADVERSE_OBSERVATION"
                      ? "Asbestattest vermeldt niet-asbestveilig"
                      : f.title}
                </Link>
              </li>
            ))}
            {[...missing, ...unsure, ...professional].map((a) => (
              <li key={a.key}>{nl ? a.title_nl : a.title}</li>
            ))}
          </ul>
          {data.requirements.map((r) => (
            <p key={r.rule.code}>
              {(
                {
                  EPC: "EPC",
                  ELECTRICAL_INSPECTION: t(
                    "Electrical inspection",
                    "Elektrische keuring",
                  ),
                  ASBESTOS_CERTIFICATE: t(
                    "Asbestos certificate",
                    "Asbestattest",
                  ),
                  SOIL_CERTIFICATE: t("Soil certificate", "Bodemattest"),
                } as Record<string, string>
              )[r.kind] ?? r.kind}{" "}
              ·{" "}
              {r.variant &&
                r.variant !== "UNSPECIFIED" &&
                {
                  PRIVATE_UNIT: t("Private unit", "Privatieve delen"),
                  COMMON_PARTS: t("Common parts", "Gemeenschappelijke delen"),
                  COMMONLY_USED_PARTS: t(
                    "Shared use",
                    "Gezamenlijk gebruikte delen",
                  ),
                }[r.variant] + " · "}
              {r.applicability === "NOT_REQUIRED"
                ? t(
                    "Not required for this check",
                    "Niet vereist voor deze controle",
                  )
                : r.applicability === "NOT_YET_EFFECTIVE"
                  ? t("Not yet in effect", "Nog niet van kracht")
                  : r.applicability === "REQUIRED"
                    ? r.presence === "PRESENT" &&
                      r.validity_status !== "EXPIRED"
                      ? t(
                          "Present for this check",
                          "Aanwezig voor deze controle",
                        )
                      : t("Still needed", "Nog nodig")
                    : t("Check applicability", "Toepassing controleren")}
            </p>
          ))}
          <Link className="text-button" to={base + "documents"}>
            {t("Check document details", "Bekijk de documentdetails")}{" "}
            <ArrowUpRight size={14} />
          </Link>
        </details>
        <p>
          {t(
            "Your task status never changes the facts. These checks do not determine whether to buy.",
            "Je opvolging wijzigt de feiten niet. Je kiest zelf of je koopt.",
          )}
        </p>
        <label>
          {t("My decision", "Mijn keuze")}
          <select
            disabled={disabled}
            value={view.decision_needs_review ? "" : (view.decision ?? "")}
            onChange={(e) =>
              save({
                operation: "decide",
                revision: view.revision,
                decision: (e.target.value ||
                  null) as PurchaseJourney["decision"],
              })
            }
          >
            <option value="">
              {t("No decision recorded", "Geen keuze vastgelegd")}
            </option>
            {Object.entries(choices).map(([v, text]) => (
              <option key={v} value={v}>
                {text}
              </option>
            ))}
          </select>
        </label>
        {view.decision_needs_review && (
          <p>
            {t(
              "Your previous decision was for a different property selection.",
              "Je eerdere keuze ging over een andere pandselectie.",
            )}
          </p>
        )}
        <small>
          {t(
            "Private to you. You can change this anytime.",
            "Privé. Je kunt dit altijd wijzigen.",
          )}
        </small>
      </div>
      <Link to={base + "notary"} className="j-notary">
        <BookOpenCheck size={23} />
        <span>
          {t("Prepare for your notary", "Bereid je notarisgesprek voor")}
          <small>
            {t("Review questions and attachments", "Bekijk vragen en bijlagen")}
          </small>
        </span>
        <ArrowUpRight size={17} />
      </Link>
    </aside>
  );
}

export function Journey({
  data,
  nl,
  onLanguage,
}: {
  data: Dossier;
  nl: boolean;
  onLanguage: (l: "en" | "nl") => void;
}) {
  const id = data.workspace.id,
    client = useQueryClient();
  const t: Translate = (en, du) => (nl ? du : en);
  const key = [
    "journey",
    id,
    data.last_updated,
    data.property.status,
    data.documents.map((d) => [d.analysis_id, d.status, d.id]),
    data.context_answers.map((c) => c.evidence_id),
  ];
  const query = useQuery({
    queryKey: key,
    queryFn: () => api.journey(id),
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: true,
  });
  const [category, setCategory] = useState<Category>("active");
  const [stage, setStage] = useState<Stage | "">("");
  const [status, setStatus] = useState("");
  const [recipient, setRecipient] = useState("");
  const [editor, setEditor] = useState<Editor | null>(null);
  const [notice, setNotice] = useState("");
  const focus = useRef<HTMLHeadingElement>(null);
  const [error, setError] = useState("");
  const change = useMutation({
    mutationFn: (e: Edit) => api.changeJourney(id, e),
    onSuccess: (next, input) => {
      client.setQueryData(key, next);
      setEditor(null);
      setError("");
      setNotice(
        input.operation === "remove"
          ? t("Personal task removed.", "Eigen taak verwijderd.")
          : t(
              "Saved in your private journey.",
              "Opgeslagen in je privétraject.",
            ),
      );
      if (input.operation === "create") {
        choose("personal");
      }
      if (input.operation === "track" && input.status === "COMPLETED") {
        choose("closed");
      }
      if (input.operation === "track" && input.status === "OPEN") {
        choose("active");
      }
      if (input.operation !== "decide")
        requestAnimationFrame(() => focus.current?.focus());
    },
    onError: (e) => {
      setError(
        e instanceof ApiError && e.status === 409
          ? t(
              "Refresh and check for a changed action or a duplicate personal task.",
              "Vernieuw en controleer op een gewijzigde of dubbele taak.",
            )
          : t(
              "Could not save this action. Check your input and try again.",
              "Opslaan mislukt. Controleer je invoer en probeer opnieuw.",
            ),
      );
      void query.refetch();
    },
  });
  function choose(c: Category) {
    setCategory(c);
    setStage("");
    setRecipient("");
    setStatus("");
  }
  if (query.isPending)
    return <Busy>{t("Loading your actions…", "Acties laden…")}</Busy>;
  if (!query.data)
    return (
      <div role="alert">
        {t(
          "Your journey could not be loaded.",
          "Je aankooptraject kon niet geladen worden.",
        )}{" "}
        <button className="text-button" onClick={() => void query.refetch()}>
          {t("Try again", "Opnieuw proberen")}
        </button>
      </div>
    );
  const view = query.data;
  const stages = stageLabels(t);
  const tabs = {
    active: t("To do", "Te doen"),
    documents: t("Documents", "Documenten"),
    questions: t("Clarifications", "Vragen"),
    personal: t("Personal", "Eigen taken"),
    closed: t("Completed & closed", "Afgerond"),
    history: t("History", "Historiek"),
  };
  const disabled =
    change.isPending || data.workspace.status !== "ACTIVE" || query.isError;
  const actions = view.actions.filter(
    (a) =>
      inGroup(a, category) &&
      (!stage || a.stage === stage) &&
      (!status || a.status === status) &&
      (!recipient || a.recipient === recipient),
  );
  const open = view.actions.filter((a) => !closed(a));
  const next =
    open.find((a) => a.status === "IN_PROGRESS") ??
    open.find((a) => a.stage === view.focus && a.status === "OPEN") ??
    open.find((a) => a.status === "OPEN");
  function edit(task?: Action) {
    setError("");
    setNotice("");
    setEditor({ task, revision: view.revision, stage: stage || view.focus });
  }
  return (
    <div className="journey" lang={nl ? "nl" : "en"}>
      <header className="j-header">
        <div>
          <h2>{t("Purchase journey", "Aankooptraject")}</h2>
          <p>
            {t("Suggested focus", "Voorgestelde aandacht")} ·{" "}
            <strong>{stages[view.focus]}</strong>
          </p>
        </div>
        <div className="j-actions">
          <select
            aria-label={t("Journey language", "Taal van aankooptraject")}
            value={nl ? "nl" : "en"}
            onChange={(e) => onLanguage(e.target.value as "nl" | "en")}
          >
            <option value="en">English</option>
            <option value="nl">Nederlands</option>
          </select>
          <button className="button" disabled={disabled} onClick={() => edit()}>
            <Plus size={16} />
            {t("Add task", "Taak toevoegen")}
          </button>
        </div>
      </header>
      <div className="journey-resume">
        <div>
          <p className="small">
            {t("Requested", "Aangevraagd")} ·{" "}
            {open.filter((a) => a.status === "REQUESTED").length}　
            {t("Awaiting response", "Wacht op antwoord")} ·{" "}
            {open.filter((a) => a.status === "AWAITING").length}
          </p>
          {next && (
            <strong>
              {t("Next suggestion · ", "Volgende suggestie · ")}
              {nl ? next.title_nl : next.title}
            </strong>
          )}
          <p className="small">
            {t(
              "Marking a task done only updates your plan. Open checks stay in the document checklist.",
              "Een taak afvinken wijzigt alleen je planning. Open controles blijven in de documentenlijst.",
            )}
          </p>
        </div>
        {next && (
          <button
            className="button secondary"
            disabled={disabled}
            onClick={() => edit(next)}
          >
            {t("Resume task", "Taak hervatten")}
          </button>
        )}
      </div>
      <div
        className="j-stages"
        role="group"
        aria-label={t("Preparation stages", "Voorbereidingsfasen")}
      >
        {(Object.keys(stages) as Stage[]).map((s) => {
          const Icon = symbols[s];
          const count = open.filter((a) => a.stage === s).length;
          return (
            <button
              key={s}
              onClick={() => {
                choose("active");
                setStage(stage === s ? "" : s);
              }}
              aria-pressed={stage === s}
              className={s === view.focus ? "suggested" : ""}
            >
              <Icon size={20} />
              <span>{stages[s]}</span>
              <small>
                {count
                  ? count + t(" open", " open")
                  : t("No open tasks", "Geen open taken")}
              </small>
            </button>
          );
        })}
      </div>
      <p className="j-guide">
        {t(
          "Work on any stage, in any order. These are preparation steps, not legal milestones.",
          "Werk in elke fase en in je eigen volgorde. Dit zijn praktische stappen, geen wettelijke vereisten.",
        )}
      </p>
      {query.isError && (
        <p role="alert">
          {t("Showing earlier actions.", "Eerdere acties getoond.")}{" "}
          <button className="text-button" onClick={() => void query.refetch()}>
            {t("Refresh", "Vernieuwen")}
          </button>
        </p>
      )}
      {data.workspace.status !== "ACTIVE" && (
        <p>
          {t(
            "Archived dossier · Read only",
            "Gearchiveerd dossier · Alleen lezen",
          )}
        </p>
      )}
      {!editor && error && <p role="alert">{error}</p>}
      <div className="j-layout">
        <div className="j-list">
          <h3 ref={focus} tabIndex={-1}>
            {t("Your actions", "Je acties")}{" "}
            <span>
              {open.length} {t("open", "open")}
            </span>
          </h3>
          <div role="status" className="j-saved">
            {notice}
          </div>
          <div
            className="j-tabs"
            role="group"
            aria-label={t("Action groups", "Actiegroepen")}
          >
            {categories.map((g) => (
              <button
                key={g}
                aria-pressed={category === g}
                onClick={() => choose(g)}
              >
                {tabs[g]}
              </button>
            ))}
          </div>
          {category !== "history" ? (
            <>
              <div className="j-filters">
                <select
                  aria-label={t("Filter by stage", "Filter op fase")}
                  value={stage}
                  onChange={(e) => setStage(e.target.value as Stage | "")}
                >
                  <option value="">{t("All stages", "Alle fasen")}</option>
                  {Object.entries(stages).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                <select
                  aria-label={t("Filter by recipient", "Filter op ontvanger")}
                  value={recipient}
                  onChange={(e) => setRecipient(e.target.value)}
                >
                  <option value="">
                    {t("All recipients", "Alle ontvangers")}
                  </option>
                  {Object.entries(roles(t)).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                <select
                  aria-label={t("Filter by status", "Filter op status")}
                  value={status}
                  onChange={(e) => {
                    setStatus(e.target.value);
                    if (category === "closed" || category === "active")
                      setCategory(
                        ["COMPLETED", "DISMISSED"].includes(e.target.value)
                          ? "closed"
                          : "active",
                      );
                  }}
                >
                  <option value="">
                    {t("All statuses", "Alle statussen")}
                  </option>
                  {Object.entries(statuses(t)).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
              </div>
              {!actions.length && (
                <p className="j-empty">
                  {t(
                    "No actions in this view.",
                    "Geen acties in deze weergave.",
                  )}{" "}
                  <button
                    className="text-button"
                    onClick={() => choose("active")}
                  >
                    {t("View all open actions", "Alle open acties")}
                  </button>
                </p>
              )}
              {actions.map((a) => {
                const Icon = marker(a);
                return (
                  <button
                    key={a.key}
                    className={"j-row " + a.status}
                    onClick={() => edit(a)}
                  >
                    <span className="j-symbol">
                      <Icon size={18} />
                    </span>
                    <span className="j-name">
                      {nl ? a.title_nl : a.title}
                      <small>
                        {labelFor(a, t)} · {roles(t)[a.recipient]}
                        {a.target_date && " · " + dateText(a.target_date, nl)}
                        {a.changed &&
                          t(" · Review again", " · Opnieuw bekijken")}
                      </small>
                    </span>
                    <span className="j-status">
                      {a.options.length
                        ? statuses(t)[a.status]
                        : t("Processing", "In verwerking")}
                    </span>
                    <ChevronRight size={15} />
                  </button>
                );
              })}
            </>
          ) : (
            <>
              <p className="small">
                {t(
                  "Earlier tracking is kept separate from current checks. Check Documents for current coverage.",
                  "Eerdere opvolging staat los van actuele controles. Bekijk Documenten voor de huidige dekking.",
                )}
              </p>
              {!view.history.length && (
                <p>
                  {t("No earlier actions yet.", "Nog geen eerdere acties.")}
                </p>
              )}
              {view.history.map((a, i) => (
                <details className="j-history" key={i}>
                  <summary>
                    {earlierName(a, t)} · {statuses(t)[a.status]}
                  </summary>
                  <p>
                    {a.archived === "REOPENED"
                      ? t("Reopened", "Heropend")
                      : a.archived === "INACTIVE"
                        ? t("No longer suggested", "Niet langer voorgesteld")
                        : t(
                            "Underlying information changed",
                            "Onderliggende informatie is gewijzigd",
                          )}
                    {a.completed_at && " · " + dateText(a.completed_at, nl)}
                  </p>
                  {a.note && <p>{a.note}</p>}
                </details>
              ))}
            </>
          )}
          <Link className="j-upload" to={"/workspaces/" + id + "/documents"}>
            <ClipboardList size={17} />
            {t(
              "Upload a document or check what it covers",
              "Upload een document of controleer de dekking",
            )}
            <ArrowUpRight size={14} />
          </Link>
        </div>
        <DecisionReview
          data={data}
          view={view}
          t={t}
          nl={nl}
          disabled={disabled}
          save={change.mutate}
        />
      </div>
      {editor && (
        <ActionEditor
          editor={editor}
          journey={view}
          wid={id}
          nl={nl}
          t={t}
          save={change.mutate}
          pending={disabled}
          error={error}
          close={() => {
            setEditor(null);
            setError("");
          }}
        />
      )}
    </div>
  );
}
