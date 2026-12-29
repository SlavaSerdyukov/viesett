import { dutchName } from "../dutch";
import { useLanguage } from "../language";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, FileText, Plus, Trash2 } from "lucide-react";
import { api, ApiError } from "../api";
import { Modal } from "../components";
import type {
  Conversation,
  Turn,
  AssistantSource,
  ContextReview,
} from "../contracts";
import { humanSourceUrl } from "../sources";

type Language = Conversation["language"];
type Translate = (en: string, nl: string) => string;

function Source({
  source,
  wid,
  t,
}: {
  source: AssistantSource;
  wid: string;
  t: Translate;
}) {
  const url = humanSourceUrl(source.human_url);
  if (source.document_id) {
    const match =
      source.association === "MATCHED"
        ? t("Property matched", "Pand gekoppeld")
        : source.association === "MISMATCH"
          ? t("Different property details", "Afwijkende pandgegevens")
          : t("Match unconfirmed", "Koppeling onbevestigd");
    return (
      <div className="assistant-source">
        <Link
          to={`/workspaces/${wid}/documents/${source.document_id}?page=${source.page ?? 1}`}
        >
          <FileText size={14} />
          {t(source.label, dutchName(source.label))}{" "}
          {source.page && " · " + t("page", "pagina") + " " + source.page}
        </Link>
        <span>{match}</span>
      </div>
    );
  }
  return (
    <div className="assistant-source">
      {url ? (
        <a href={url} target="_blank" rel="noreferrer">
          {t(source.label, dutchName(source.label))}
          <ArrowUpRight size={14} />
        </a>
      ) : (
        t(source.label, dutchName(source.label))
      )}
      {source.attribution}
    </div>
  );
}

function Reply({ turn, wid, t }: { turn: Turn; wid: string; t: Translate }) {
  const answer = turn.answer;
  return (
    <article className="assistant-turn">
      <h3>{turn.question}</h3>
      {turn.stale && (
        <p className="notice">
          {t(
            "Earlier answer · The dossier changed. Ask again for a current check.",
            "Eerder antwoord · Het dossier is gewijzigd. Stel de vraag opnieuw.",
          )}
        </p>
      )}
      {answer.simulated && (
        <div className="eyebrow">
          {t("Simulated answer", "Gesimuleerd antwoord")}
        </div>
      )}
      {answer.origin === "local" && (
        <div className="eyebrow">{t("Local answer", "Lokaal antwoord")}</div>
      )}
      {answer.origin === "journey" && (
        <>
          <Link className="text-button" to={`/workspaces/${wid}/journey`}>
            {t(
              "Your purchase journey · Buyer tracking",
              "Je aankooptraject · Eigen opvolging",
            )}
          </Link>
          {answer.journey_sources.map((s, i) => (
            <Source key={i} source={s} wid={wid} t={t} />
          ))}
        </>
      )}
      {answer.origin === "local_plan" && (
        <div className="eyebrow">
          {t(
            "Local AI interpreted your question · Dossier facts",
            "Lokale AI duidde uw vraag · Dossiergegevens",
          )}
        </div>
      )}
      {answer.origin === "local_fallback" && (
        <p role="status">
          {t(
            "Local AI could not verify a selection. This answer uses dossier rules only.",
            "Lokale AI kon geen selectie bevestigen. Dit antwoord gebruikt alleen dossierregels.",
          )}
        </p>
      )}
      {answer.origin === "structured" && (
        <div className="eyebrow">
          {t(
            "AI-assisted selection · verified wording",
            "Selectie met AI · vaste formulering",
          )}
        </div>
      )}
      <p>{answer.summary}</p>
      {answer.excerpts?.map((block, index) => (
        <section className="assistant-claim" key={index}>
          <strong>{block.text}</strong>
          <blockquote>{block.quote}</blockquote>
          <Source source={block.source} wid={wid} t={t} />
        </section>
      ))}
      {!!answer.interpretations?.length && (
        <section className="assistant-interpretations">
          <strong>
            {answer.simulated
              ? t("Simulated interpretation", "Gesimuleerde interpretatie")
              : t(
                  "AI interpretation · check the source",
                  "AI-interpretatie · controleer de bron",
                )}
          </strong>
          {answer.interpretations.map((block, index) => (
            <div className="assistant-claim" key={index}>
              <p>{block.text}</p>
              {block.quote && <blockquote>{block.quote}</blockquote>}
              <Source source={block.source} wid={wid} t={t} />
            </div>
          ))}
        </section>
      )}
      {answer.clarification && (
        <p>
          <strong>{answer.clarification}</strong>
        </p>
      )}
      {answer.claims.map((claim, index) => (
        <div className="assistant-claim" key={index}>
          <span className="assistant-authority">
            {
              {
                OFFICIAL: t("Official register", "Officieel register"),
                DOCUMENTED: t("Documented", "Gedocumenteerd"),
                INFERRED: t("Inferred", "Afgeleid"),
                UNVERIFIED: t("Unverified", "Onbevestigd"),
              }[claim.authority]
            }
          </span>
          <div>{claim.text}</div>
          <Source source={claim.source} wid={wid} t={t} />
        </div>
      ))}
      {!!answer.uncertainties.length && (
        <div className="assistant-uncertain">
          <strong>{t("Missing or uncertain", "Ontbrekend of onzeker")}</strong>
          <ul>
            {answer.uncertainties.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {!!answer.actions.length && (
        <strong>
          {t("Suggested next steps", "Aanbevolen vervolgstappen")}
        </strong>
      )}
      <ul>
        {answer.actions.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      {!!answer.buyer_questions.length && (
        <>
          <strong>
            {t("Questions from your dossier", "Vragen uit uw dossier")}
          </strong>
          {answer.buyer_questions.map((item) => (
            <blockquote key={item}>{item}</blockquote>
          ))}
        </>
      )}
    </article>
  );
}

function failure(error: unknown, t: Translate) {
  const code = error instanceof ApiError ? error.status : 0;
  if (code === 422)
    return t(
      "Try a shorter, more specific question without personal details.",
      "Stel een kortere, gerichte vraag zonder persoonsgegevens.",
    );
  if (code === 409 || code === 404)
    return t(
      "The dossier or conversation changed. Reload before continuing.",
      "Het dossier of gesprek is gewijzigd. Laad de pagina opnieuw.",
    );
  if (code === 429)
    return t(
      "Assistant limit reached. Try again later.",
      "Limiet bereikt. Probeer het later opnieuw.",
    );
  return t(
    "An answer could not be verified. Your dossier is still available.",
    "Het antwoord kon niet worden gecontroleerd. Uw dossier blijft beschikbaar.",
  );
}

export function Assistant({
  wid,
  revision,
  onLanguage,
}: {
  wid: string;
  revision: string;
  onLanguage?: (value: Language) => void;
}) {
  const uiLanguage = useLanguage();
  const [chosen, setLanguage] = useState<Language>();
  const language = chosen ?? uiLanguage;
  const location = useLocation();
  const navigate = useNavigate();
  const [selected, select] = useState<string | null>(() =>
    typeof location.state?.conversation === "string" &&
    /^[a-f0-9-]{36}$/.test(location.state.conversation)
      ? location.state.conversation
      : null,
  );
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [review, setReview] = useState<{
    data: ContextReview;
    revision: string;
    id: string;
    question: string;
    updated: string;
  } | null>(null);
  const [localOnly, setLocalOnly] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const latest = useRef<HTMLDivElement>(null);
  const focusNext = useRef(false);
  const client = useQueryClient();
  const prefix = ["assistant", wid];
  const list = useQuery({
    queryKey: [...prefix, revision, "home", language],
    queryFn: () => api.assistant(wid, language),
    retry: false,
    refetchOnWindowFocus: "always",
    gcTime: 0,
  });
  const home = list.data;
  const current = selected ?? home?.conversations[0]?.id ?? "";
  const thread = useQuery({
    queryKey: [...prefix, revision, "thread", current],
    queryFn: () => api.conversation(wid, current),
    enabled: !!current,
    retry: false,
    refetchOnWindowFocus: "always",
    gcTime: 0,
  });
  const chat = thread.data;
  const pending =
    review &&
    home?.mode === "contextual" &&
    review.id === current &&
    review.revision === revision &&
    review.question === draft.trim() &&
    review.updated === chat?.updated_at &&
    review.data.notice === home.notice &&
    review.data.processor === home.processor &&
    review.data.region === home.region
      ? review.data
      : null;
  const lang = chat?.language ?? language;
  const controls = onLanguage ? uiLanguage : lang;
  const t: Translate = (en, nl) => (controls === "nl" ? nl : en);
  const active = !!home && home.mode !== "disabled";
  const turns = chat?.turns ?? [];
  const follow = turns.at(-1)?.stale ? null : turns.at(-1)?.answer.follow_up;
  const needsNotice =
    home?.mode === "openai" && (!notice || notice !== home.notice);
  const blocked = busy || !!(current && (!chat || thread.isError));

  useEffect(() => {
    if (
      home &&
      selected === null &&
      home.conversations[0] &&
      home.conversations[0].language !== language
    ) {
      setLanguage(home.conversations[0].language);
    }
  }, [home, selected, language]);
  useEffect(() => {
    if (focusNext.current && chat && turns.length) {
      latest.current?.focus();
      focusNext.current = false;
    }
  }, [chat, turns.length]);
  function choose(id: string, next: Language) {
    void navigate(".", { replace: true, state: { conversation: id } });
    select(id);
    setLanguage(next);
    setDraft("");
    setReview(null);
    setLocalOnly(false);
    setError(null);
  }
  function fill(text: string) {
    setDraft(text);
    input.current?.focus();
  }
  async function submit(action: "ask" | "preview" | "confirm" = "ask") {
    if (!home || blocked || !draft.trim() || needsNotice) return;
    if (action === "confirm" && !pending) return;
    setReview(null);
    setLocalOnly(false);
    setBusy(true);
    setError(null);
    try {
      let id = current;
      let updated = chat?.updated_at;
      if (!id) {
        const created = await api.startConversation(wid, language);
        if (!input.current) return;
        id = created.id;
        updated = created.updated_at;
        client.setQueryData([...prefix, revision, "thread", id], created);
        select(id);
        void navigate(".", { replace: true, state: { conversation: id } });
      }
      if (action === "preview" && updated) {
        const data = await api.reviewQuestion(wid, id, draft.trim());
        setReview({ data, revision, id, question: draft.trim(), updated });
        return;
      }
      if (action === "confirm" && pending)
        await api.acknowledge(pending.notice);
      const answer =
        action === "confirm" && pending
          ? await api.ask(
              wid,
              id,
              draft.trim(),
              pending.notice,
              pending.confirmation,
            )
          : await api.ask(
              wid,
              id,
              draft.trim(),
              home.mode === "openai" ? home.notice : null,
            );
      if (!input.current) return;
      focusNext.current = true;
      await client.cancelQueries({
        queryKey: [...prefix, revision, "thread", id],
      });
      client.setQueryData([...prefix, revision, "thread", id], answer);
      setDraft("");
      await client.invalidateQueries({
        queryKey: [...prefix, revision, "home"],
      });
    } catch (reason) {
      if (
        action === "preview" &&
        reason instanceof ApiError &&
        reason.status === 422
      )
        setLocalOnly(true);
      else setError(reason);
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    setBusy(true);
    try {
      await api.deleteConversation(wid, current);
      setConfirm(false);
      choose("", lang);
      await client.invalidateQueries({ queryKey: prefix });
    } catch (reason) {
      setConfirm(false);
      setError(reason);
    } finally {
      setBusy(false);
    }
  }
  if (list.isPending)
    return (
      <p role="status">{t("Loading conversations…", "Gesprekken laden…")}</p>
    );
  if (!home || list.isError)
    return (
      <div role="alert">
        {list.error instanceof ApiError && list.error.status === 404
          ? t(
              "The assistant is unavailable for this dossier.",
              "De assistent is niet beschikbaar voor dit dossier.",
            )
          : failure(list.error, t)}{" "}
        <button className="text-button" onClick={() => void list.refetch()}>
          {t("Try again", "Opnieuw proberen")}
        </button>
      </div>
    );
  return (
    <section
      className="assistant panel"
      lang={controls}
      aria-labelledby="assistant-title"
    >
      <div className="assistant-bar">
        <h2 id="assistant-title">{t("Buyer assistant", "Koopassistent")}</h2>
        <select
          aria-label={t(
            "Language for a new conversation",
            "Taal voor een nieuw gesprek",
          )}
          value={lang}
          disabled={busy}
          onChange={(event) => {
            const next = event.target.value as Language;
            choose("", next);
            onLanguage?.(next);
          }}
        >
          <option value="en">English</option>
          <option value="nl">Nederlands</option>
        </select>
      </div>
      {lang !== controls && (
        <p className="small" role="status">
          {t(
            "This conversation is in Dutch. Choose English to start a separate conversation.",
            "Dit gesprek is in het Engels. Kies Nederlands om een apart gesprek te beginnen.",
          )}
        </p>
      )}
      {home.mode === "simulated" && (
        <p className="assistant-mode">
          {t(
            "Local simulation · No external AI",
            "Lokale simulatie · Geen externe AI",
          )}
        </p>
      )}
      {home.mode === "deterministic" && (
        <p className="assistant-mode">
          {t(
            "Local answers · No external AI",
            "Lokale antwoorden · Geen externe AI",
          )}
        </p>
      )}
      {home.mode === "ollama" && (
        <p className="assistant-mode">
          {t(
            "Experimental local AI can help interpret complex questions. Facts and quotes come from your dossier. Keep personal details out of questions.",
            "Experimentele lokale AI kan complexe vragen helpen duiden. Feiten en citaten komen uit uw dossier. Vermijd persoonsgegevens in uw vragen.",
          )}
        </p>
      )}
      {home.mode === "contextual" && (
        <p className="assistant-mode">
          {t(
            "Ask locally, or review the selected information before sending one question to an external AI service.",
            "Stel lokaal een vraag of bekijk eerst de selectie voor u één vraag naar een externe AI-dienst stuurt.",
          )}
        </p>
      )}
      {pending && (
        <Modal
          title={t("Review before sending", "Controleer voor verzending")}
          close={() => setReview(null)}
        >
          <div className="assistant-review">
            <p>
              <strong>
                {pending.processor} · {pending.region}
              </strong>
            </p>
            <p>
              {t(
                "This service may retain data. Check for personal details, including anyone else’s. Filtering can miss them. No PDF or full conversation will be sent.",
                "Deze dienst kan gegevens bewaren. Controleer op persoonsgegevens, ook van anderen. Het filter kan ze missen. We sturen geen pdf of volledig gesprek.",
              )}
            </p>
            <strong>{t("Prepared question", "Voorbereide vraag")}</strong>
            <blockquote>{pending.question}</blockquote>
            {[
              [t("Recent topics", "Recente onderwerpen"), pending.focus],
              [
                t("Selected facts", "Geselecteerde gegevens"),
                pending.observations,
              ],
              [t("Limitations", "Beperkingen"), pending.limitations],
              [t("Exact passages", "Letterlijke passages"), pending.excerpts],
            ].map(
              ([label, rows]) =>
                Array.isArray(rows) &&
                rows.length > 0 && (
                  <div key={String(label)}>
                    <strong>{label}</strong>
                    <ul>
                      {rows.map((entry, i) => (
                        <li key={i}>{entry}</li>
                      ))}
                    </ul>
                  </div>
                ),
            )}
            <p>
              {t(
                "By sending, you acknowledge this notice for the selected information. Check any interpretation against the original.",
                "Bij verzending bevestigt u deze melding voor de geselecteerde informatie. Controleer elke interpretatie aan de hand van het origineel.",
              )}
            </p>
            <div className="assistant-bar">
              <button
                type="button"
                className="button secondary"
                onClick={() => setReview(null)}
              >
                {t("Keep local", "Lokaal houden")}
              </button>
              <button
                type="button"
                className="button"
                disabled={blocked}
                onClick={() => void submit("confirm")}
              >
                {t("Confirm and send once", "Bevestigen en eenmalig sturen")}
              </button>
            </div>
          </div>
        </Modal>
      )}
      {!active && (
        <p role="status">
          {t(
            "The assistant is off. You can still review your dossier.",
            "De assistent staat uit. U kunt uw dossier blijven bekijken.",
          )}{" "}
          <Link to={`/workspaces/${wid}/overview`}>
            {t("Open overview", "Naar overzicht")}
          </Link>
        </p>
      )}
      <div className="assistant-tools">
        <select
          aria-label={t("Conversation history", "Gespreksgeschiedenis")}
          disabled={busy}
          value={current}
          onChange={(event) =>
            choose(
              event.target.value,
              home.conversations.find((row) => row.id === event.target.value)
                ?.language ?? language,
            )
          }
        >
          <option value="">{t("New conversation", "Nieuw gesprek")}</option>
          {home.conversations.map((row) => (
            <option key={row.id} value={row.id}>
              {row.title || t("Empty conversation", "Leeg gesprek")}
            </option>
          ))}
        </select>
        {active && (
          <button
            className="text-button"
            disabled={busy}
            onClick={() => {
              choose("", lang);
              input.current?.focus();
            }}
          >
            <Plus size={16} />
            {t("New conversation", "Nieuw gesprek")}
          </button>
        )}
        {current && (
          <button
            className="text-button"
            disabled={busy}
            onClick={() => setConfirm(true)}
          >
            <Trash2 size={15} />
            {t("Delete conversation", "Gesprek verwijderen")}
          </button>
        )}
      </div>
      {confirm && (
        <Modal
          title={t("Delete this conversation?", "Dit gesprek verwijderen?")}
          close={() => setConfirm(false)}
        >
          <p>
            {t(
              "All questions and replies in this conversation will be removed.",
              "Alle vragen en antwoorden in dit gesprek worden verwijderd.",
            )}
          </p>
          <button
            className="button"
            disabled={busy}
            onClick={() => void remove()}
          >
            {t("Delete permanently", "Definitief verwijderen")}
          </button>
        </Modal>
      )}
      {current && thread.isPending && (
        <p role="status">{t("Loading replies…", "Antwoorden laden…")}</p>
      )}
      {current && thread.isError ? (
        <p role="alert">
          {failure(thread.error, t)}{" "}
          <button
            className="text-button"
            onClick={() => {
              select(null);
              void client.invalidateQueries({ queryKey: prefix });
            }}
          >
            {t("Reload conversations", "Gesprekken vernieuwen")}
          </button>
        </p>
      ) : (
        turns.map((turn, index) => (
          <div
            key={turn.created_at}
            lang={lang}
            ref={index === turns.length - 1 ? latest : null}
            tabIndex={-1}
          >
            <Reply
              turn={turn}
              wid={wid}
              t={(en, dutch) => (lang === "nl" ? dutch : en)}
            />
          </div>
        ))
      )}
      {active && (
        <>
          {!current || (!turns.length && chat) ? (
            <>
              <p>
                {t(
                  "Ask about the evidence, what is missing or what to check before an offer.",
                  "Vraag naar het bewijs, ontbrekende informatie of wat u voor een bod moet controleren.",
                )}
              </p>
              <p className="assistant-help">
                {t(
                  "I can explain this dossier and point to its sources. I can’t give legal advice or decide whether to buy.",
                  "Ik licht dit dossier toe met bronverwijzingen. Ik geef geen juridisch advies of koopadvies.",
                )}{" "}
                <Link to={`/workspaces/${wid}/evidence`}>
                  {t("Review sources", "Bronnen bekijken")}
                </Link>
              </p>
              <div className="assistant-prompts" lang={language}>
                {home.suggestions.map((text) => (
                  <button
                    type="button"
                    disabled={busy}
                    key={text}
                    onClick={() => fill(text)}
                  >
                    {text}
                  </button>
                ))}
              </div>
            </>
          ) : null}
          {follow && (
            <button
              className="text-button"
              disabled={busy}
              onClick={() => fill(follow)}
            >
              {follow}
            </button>
          )}
          {needsNotice && (
            <div className="notice">
              <p>
                {home.processor} ({home.region}) ·{" "}
                {t(
                  "For this answer, selected dossier observations and question topics go to OpenAI. No PDFs or raw questions. Provider retention may apply.",
                  "Voor dit antwoord gaan geselecteerde dossiergegevens en vraagonderwerpen naar OpenAI. Geen pdf’s of letterlijke vragen. Bewaring door de provider is mogelijk.",
                )}
              </p>
              <button
                className="button secondary"
                onClick={async () => {
                  if (home.notice)
                    try {
                      await api.acknowledge(home.notice);
                      setNotice(home.notice);
                      setError(null);
                    } catch (reason) {
                      setError(reason);
                    }
                }}
              >
                {t("I have read this notice", "Ik heb deze melding gelezen")}
              </button>
            </div>
          )}
          <form
            className="assistant-input"
            onSubmit={(event) => {
              event.preventDefault();
              void submit();
            }}
          >
            <label htmlFor="buyer-question">
              {t("Your question", "Uw vraag")}
            </label>
            <textarea
              id="buyer-question"
              rows={3}
              ref={input}
              value={draft}
              required
              maxLength={home.question_limit}
              onChange={(event) => {
                setReview(null);
                setLocalOnly(false);
                setDraft(event.target.value);
              }}
              disabled={busy}
              aria-describedby="assistant-privacy"
            />
            <div className="assistant-bar">
              <small id="assistant-privacy">
                {t(
                  "Leave out personal and financial details. Inactive conversations expire after",
                  "Laat persoonlijke en financiële gegevens weg. Inactieve gesprekken vervallen na",
                )}{" "}
                {home.retention_days} {t("days.", "dagen.")}{" "}
                {t(
                  "Deleting a document clears all conversations in this dossier.",
                  "Als u een document verwijdert, verdwijnen alle gesprekken in dit dossier.",
                )}
              </small>
              <button
                className="button"
                disabled={blocked || needsNotice || !draft.trim()}
              >
                {home.mode === "contextual"
                  ? t("Ask locally", "Lokaal vragen")
                  : t("Ask", "Stel vraag")}
              </button>
            </div>
            {home.mode === "contextual" && (
              <button
                type="button"
                className="button secondary"
                disabled={blocked || !draft.trim()}
                onClick={() => void submit("preview")}
              >
                {t(
                  "Review for AI explanation",
                  "Bekijk selectie voor AI-uitleg",
                )}
              </button>
            )}
            {localOnly && (
              <p role="status">
                {t(
                  "This question or its sources cannot be shared safely. Ask locally or rephrase without personal details.",
                  "Deze vraag of de bronnen kunnen niet veilig worden gedeeld. Stel de vraag lokaal of laat persoonsgegevens weg.",
                )}
              </p>
            )}
          </form>
        </>
      )}
      {busy && (
        <p role="status">
          {t("Working on your request…", "Uw verzoek wordt verwerkt…")}
        </p>
      )}
      {!!error && (
        <p role="alert">
          {failure(error, t)}{" "}
          {active && draft && !needsNotice && (
            <button
              className="text-button"
              disabled={blocked}
              onClick={() => void submit()}
            >
              {home.mode === "contextual"
                ? t("Ask locally", "Lokaal vragen")
                : t("Try again", "Opnieuw proberen")}
            </button>
          )}
        </p>
      )}
    </section>
  );
}
