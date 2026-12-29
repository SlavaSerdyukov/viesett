import { dutchDossier } from "../dutch";
import { useLanguage, selectLanguage, say } from "../language";
import { LanguageSwitch } from "../LanguageSwitch";
import { useMemo, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  House,
  Route,
  ArrowUpRight,
  FileText,
  Layers,
  ListChecks,
  MessageSquare,
  MessagesSquare,
  ShieldCheck,
  ChevronRight,
  Printer,
  RefreshCw,
} from "lucide-react";
import { api, type Selection } from "../api";
import { useAccess } from "../access";
import { Brand, Busy, Badge, ErrorMessage, Modal } from "../components";
import { date } from "../copy";
import { Overview } from "./Overview";
import { Journey } from "./Journey";
import { Documents } from "./Documents";
import { Findings } from "./Findings";
import { CoOwnership } from "./CoOwnership";
import { Questions } from "./Questions";
import { Assistant } from "./Assistant";
import { Evidence } from "./Evidence";
import { PreviewCard } from "./Start";
import type { PreviewResponse } from "../contracts";
import { PrintDossier } from "./Print";
import { NotaryHandoff } from "./Notary";
import { activeDocumentJob, processingInterval } from "../polling";
import { DeleteDossier } from "../DeleteDossier";
const sections = () =>
  [
    ["overview", say("Overview", "Overzicht"), House],
    ["journey", say("Purchase Journey", "Aankooptraject"), Route],
    ["assistant", say("Assistant", "Assistent"), MessagesSquare],
    ["documents", say("Documents", "Documenten"), FileText],
    ["findings", say("Findings", "Bevindingen"), ListChecks],
    ["co-ownership", say("Co-ownership", "Mede-eigendom"), Layers],
    ["questions", say("Questions", "Vragen"), MessageSquare],
    ["evidence", say("Evidence", "Bronnen"), ShieldCheck],
  ] as const;

export function DossierPage({ maxBytes }: { maxBytes: number }) {
  const { id = "", section = "overview" } = useParams(),
    { hash } = useLocation(),
    client = useQueryClient(),
    access = useAccess();
  const failures = useRef(0);
  const locale = useLanguage();
  const observation = useRef({ id, started: 0 });
  const q = useQuery({
    queryKey: ["dossier", id],
    queryFn: async ({ signal }) => {
      try {
        const result = await api.dossier(id, signal);
        failures.current = 0;
        return result;
      } catch (e) {
        if (!signal.aborted) failures.current += 1;
        throw e;
      }
    },
    refetchIntervalInBackground: false,
    refetchInterval: (query) => {
      const active = query.state.data?.documents.some((d) =>
        activeDocumentJob(d.job_status),
      );
      if (!active || observation.current.id !== id)
        observation.current = { id, started: 0 };
      if (active && !observation.current.started)
        observation.current.started = Date.now();
      return processingInterval(
        query.state.data,
        failures.current,
        Date.now(),
        observation.current.started,
      );
    },
  });
  useLayoutEffect(() => {
    if (!q.data?.workspace.id) return;
    const heading = document.querySelector<HTMLElement>("main h1");
    if (heading) {
      heading.tabIndex = -1;
      heading.focus();
    }
  }, [q.data?.workspace.id]);
  useEffect(() => {
    if (!q.data?.workspace.id || !/^#(finding|question)-/.test(hash)) return;
    const target = document.getElementById(hash.slice(1));
    if (target) {
      target.tabIndex = -1;
      target.focus();
      target.scrollIntoView?.({ block: "center" });
    }
  }, [section, hash, q.data?.workspace.id]);
  const [error, setError] = useState<unknown>(null),
    [refreshing, setRefreshing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [selection, setSelection] = useState<Selection>({ query: "" });
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  async function checkProperty() {
    setRefreshing(true);
    setError(null);
    try {
      setPreview(await api.preview(selection));
    } catch (e) {
      setError(e);
    } finally {
      setRefreshing(false);
    }
  }
  async function confirmProperty() {
    setRefreshing(true);
    setError(null);
    try {
      await api.resolve(id, selection);
      setConfirming(false);
      await client.invalidateQueries({ queryKey: ["dossier", id] });
    } catch (e) {
      setError(e);
    } finally {
      setRefreshing(false);
    }
  }
  async function refresh() {
    setRefreshing(true);
    setError(null);
    try {
      const refreshed = await api.refresh(id);
      await client.cancelQueries({ queryKey: ["dossier", id] });
      if (client.getQueryState(["dossier", id]))
        client.setQueryData(["dossier", id], refreshed);
    } catch (e) {
      setError(e);
    } finally {
      setRefreshing(false);
    }
  }
  const data = useMemo(
    () => (locale === "nl" && q.data ? dutchDossier(q.data) : q.data),
    [locale, q.data],
  );
  if (q.isPending)
    return (
      <main id="main" className="start">
        <Brand />
        <Busy />
      </main>
    );
  if (!data)
    return (
      <main id="main" className="start">
        <Brand />
        <h1>{say("Dossier unavailable", "Dossier niet beschikbaar")}</h1>
        <ErrorMessage error={q.error} />
        <button className="button secondary" onClick={() => void q.refetch()}>
          {say("Try again", "Opnieuw proberen")}
        </button>
        <Link to="/">{say("Return to start", "Terug naar start")}</Link>
      </main>
    );

  if (section === "print")
    return <PrintDossier data={data} nl={locale === "nl"} />;
  if (section === "notary")
    return <NotaryHandoff data={data} nl={locale === "nl"} />;
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-caption">
          {say("BUYER DOSSIER", "KOOPDOSSIER")}
        </div>
        <nav aria-label={say("Dossier sections", "Dossieronderdelen")}>
          {sections().map(([path, title, Icon]) => (
            <NavLink key={path} to={`/workspaces/${id}/${path}`}>
              <Icon size={18} />
              {title}
              {path === "findings" && data.findings.length > 0 && (
                <span className="nav-count">{data.findings.length}</span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <span className="small muted">
            {say("Your private workspace", "Je privéomgeving")}
          </span>
          <Link to="/#dossiers">
            {say("All dossiers", "Alle dossiers")} <ArrowUpRight size={14} />
          </Link>
          <Link to="/#address">
            {say("Add another property", "Ander pand toevoegen")}
          </Link>
          <button className="text-button muted" onClick={access.disconnect}>
            {say("Log out", "Afmelden")}
          </button>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="workspace-header">
          <span>
            <Link to="/#dossiers">{say("My dossiers", "Mijn dossiers")}</Link>
            <ChevronRight size={13} />
            <span className="crumb-name">
              {sections().find(([key]) => key === section)?.[1]}
            </span>
          </span>
          <Link className="text-button" to={`/workspaces/${id}/notary`}>
            <Printer size={16} />
            {say("Prepare for notary", "Voor de notaris")}
          </Link>
          <Link className="text-button" to={`/workspaces/${id}/print`}>
            {say("Print full dossier", "Volledig dossier afdrukken")}
          </Link>
          <LanguageSwitch />
          <button
            className="text-button mobile-logout"
            onClick={access.disconnect}
          >
            {say("Log out", "Afmelden")}
          </button>
        </header>
        <main id="main" className="dossier-content">
          {q.isError && (
            <div role="status">
              <p>
                {say(
                  "Refresh is unavailable. Showing the last retrieved dossier.",
                  "Vernieuwen is niet mogelijk. Je ziet het laatst opgehaalde dossier.",
                )}
              </p>
              <ErrorMessage error={q.error} />
            </div>
          )}
          <div className="property-header">
            <div>
              <div className="eyebrow">
                {data.is_demo
                  ? say(
                      "Demo data · Fictional buyer dossier · As of ",
                      "Demogegevens · Fictief koopdossier · Op ",
                    ) + date(data.evaluation_date)
                  : say("Your property dossier", "Je vastgoeddossier")}
              </div>
              <h1>
                {data.property.address ??
                  say("Property to be resolved", "Pand nog te bevestigen")}
              </h1>
              <div className="property-meta">
                {data.property.stale ? (
                  <Badge
                    status="REVIEW"
                    text={say(
                      "Official information may be outdated",
                      "Officiële gegevens zijn mogelijk verouderd",
                    )}
                  />
                ) : (
                  <Badge status={data.property.status} />
                )}
                <span>
                  {say("Updated", "Bijgewerkt")} {date(data.last_updated)}
                </span>
              </div>
            </div>
            <button
              className="button secondary"
              disabled={
                refreshing ||
                !["RESOLVED", "PARTIALLY_RESOLVED"].includes(
                  data.property.status,
                )
              }
              onClick={() => void refresh()}
            >
              <RefreshCw size={15} className={refreshing ? "spin" : ""} />
              {refreshing
                ? say("Refreshing sources…", "Bronnen vernieuwen…")
                : say("Refresh public sources", "Openbare bronnen vernieuwen")}
            </button>
          </div>
          <ErrorMessage error={error} />
          {!["RESOLVED", "PARTIALLY_RESOLVED"].includes(
            data.property.status,
          ) && (
            <section className="panel">
              <h2>{say("Confirm the property", "Pand bevestigen")}</h2>
              <p>
                {say(
                  "The official property selection is not confirmed. Source downtime does not mean your address is invalid.",
                  "De officiële selectie is niet bevestigd. Een onbereikbare bron betekent niet dat je adres ongeldig is.",
                )}
              </p>
              <button
                className="button secondary"
                onClick={() => {
                  setSelection({
                    query: data.property.query ?? data.property.address ?? "",
                  });
                  setPreview(null);
                  setConfirming(true);
                }}
              >
                {say("Check this property again", "Pand opnieuw controleren")}
              </button>
            </section>
          )}
          {confirming && (
            <Modal
              title={say("Confirm the property", "Pand bevestigen")}
              close={() => setConfirming(false)}
            >
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void checkProperty();
                }}
              >
                <label htmlFor="property-query">
                  {say("Property address", "Adres van het pand")}
                </label>
                <input
                  id="property-query"
                  value={selection.query}
                  required
                  minLength={3}
                  onChange={(e) => {
                    setSelection({ query: e.target.value });
                    setPreview(null);
                  }}
                />
                <button className="button" disabled={refreshing}>
                  {say("Check official address", "Officieel adres controleren")}
                </button>
              </form>
              {refreshing && (
                <Busy>
                  {say(
                    "Checking official property information…",
                    "Officiële vastgoedgegevens controleren…",
                  )}
                </Busy>
              )}
              {preview && (
                <PreviewCard
                  preview={preview}
                  selection={selection}
                  choose={setSelection}
                  check={() => void checkProperty()}
                  create={() => void confirmProperty()}
                  actionLabel={say(
                    "Confirm this selection",
                    "Selectie bevestigen",
                  )}
                  busy={refreshing}
                />
              )}
            </Modal>
          )}
          {data.truncated && (
            <p className="notice">
              {say(
                "This view is limited to 100 documents, 200 current findings and 500 facts. Additional sources and older details remain in your private dossier; this is a limited current view.",
                "Deze weergave bevat maximaal 100 documenten, 200 actuele bevindingen en 500 feiten. Aanvullende bronnen en oudere gegevens blijven in je privédossier.",
              )}
            </p>
          )}
          {section === "overview" ? (
            <Overview data={data} />
          ) : section === "journey" ? (
            <Journey
              key={id}
              data={data}
              nl={locale === "nl"}
              onLanguage={selectLanguage}
            />
          ) : section === "assistant" ? (
            <Assistant
              key={id}
              wid={id}
              revision={data.last_updated}
              onLanguage={selectLanguage}
            />
          ) : section === "documents" ? (
            <Documents
              key={data.workspace.id}
              data={data}
              maxBytes={maxBytes}
              nl={locale === "nl"}
              onLanguage={selectLanguage}
            />
          ) : section === "findings" ? (
            <Findings data={data} />
          ) : section === "co-ownership" ? (
            <CoOwnership co={data.co_ownership} data={data} />
          ) : section === "questions" ? (
            <Questions data={data} nl={locale === "nl"} />
          ) : section === "evidence" ? (
            <Evidence data={data} />
          ) : (
            <>
              <h2>{say("Section not found", "Onderdeel niet gevonden")}</h2>
              <Link to={`/workspaces/${id}/overview`}>
                {say("Open Overview", "Overzicht openen")}
              </Link>
            </>
          )}
          <footer className="dossier-footer">
            <Link className="text-button" to="/#address">
              {say("Add another property", "Ander pand toevoegen")}
            </Link>
            <span>
              {say(
                "Source-backed information. A clearer next step.",
                "Informatie met bronnen. Een duidelijke volgende stap.",
              )}
            </span>
            <span>
              {say("Private dossier · Viesett", "Privédossier · Viesett")}
            </span>
            <DeleteDossier
              id={id}
              address={
                data.property.address ??
                say("Unresolved property", "Onbevestigd pand")
              }
            />
          </footer>
        </main>
      </div>
    </div>
  );
}
