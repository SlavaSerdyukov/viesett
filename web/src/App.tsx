import { useLanguage, say } from "./language";
import { ConnectScreen } from "./ConnectScreen";
import { lazy, Suspense, useEffect, useState } from "react";
import { Link, Route, Routes, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { X, ShieldCheck, LoaderCircle } from "lucide-react";
import {
  api,
  ApiError,
  configureBrowserSessions,
  setCsrf,
  setToken,
} from "./api";
import { AccessContext, type Access } from "./access";
import { Brand, Busy, ErrorMessage, Modal, RouteFocus } from "./components";
import type { PolicyOut } from "./contracts";
import { Start } from "./pages/Start";
import { PdfViewer } from "./pages/PdfViewer";

// Load private routes only after connection. Provide a recovery path if an asset
// is no longer available, without replaying the previous creation or upload.
const DossierPage = lazy(async () => {
  try {
    const { DossierPage } = await import("./pages/Dossier");
    return { default: DossierPage };
  } catch {
    return { default: WorkspaceLoadError };
  }
});
export function WorkspaceLoadError() {
  return (
    <main className="start" id="main">
      <Brand />
      <h1>
        {say(
          "Couldn’t load the dossier view",
          "De dossierweergave kon niet worden geladen",
        )}
      </h1>
      <p role="alert">
        {say(
          "Check your connection, then reload this page. Check your documents before retrying an upload.",
          "Controleer je verbinding en herlaad de pagina. Controleer je documenten voordat je opnieuw uploadt.",
        )}
      </p>
      <button className="button" onClick={() => window.location.reload()}>
        {say("Reload page", "Pagina herladen")}
      </button>{" "}
      <Link to="/#dossiers">{say("My dossiers", "Mijn dossiers")}</Link>
    </main>
  );
}

export function App() {
  const language = useLanguage();
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  const [reopening, setReopening] = useState(false);
  const [sessionChecked, setSessionChecked] = useState(false);
  const [connected, setConnected] = useState(false),
    [pending, setPending] = useState<(() => Promise<void>) | null>(null);
  const [policies, setPolicies] = useState<PolicyOut[] | null>(null),
    [afterPolicy, setAfterPolicy] = useState<(() => Promise<void>) | null>(
      null,
    );
  const [tokenInput, setTokenInput] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null),
    [accepted, setAccepted] = useState(false);
  const config = useQuery({ queryKey: ["web-config"], queryFn: api.config });
  const client = useQueryClient(),
    navigate = useNavigate();
  useEffect(() => {
    const enabled = config.data?.browser_sessions ?? false;
    configureBrowserSessions(enabled);
    let active = true;
    if (enabled) {
      setSessionChecked(false);
      void api
        .restore()
        .then((s) => {
          if (active) {
            setCsrf(s.csrf_token);
            setConnected(true);
          }
        })
        .catch((e) => {
          if (active && !(e instanceof ApiError && e.status === 401))
            setError(e);
        })
        .finally(() => {
          if (active) setSessionChecked(true);
        });
    }
    return () => {
      active = false;
    };
  }, [config.data?.browser_sessions]);
  useEffect(() => {
    function expired() {
      setConnected(false);
      setCsrf(null);
      setToken(null);
      setPolicies(null);
      setPending(null);
      setAfterPolicy(null);
      client.removeQueries({
        predicate: (q) => q.queryKey[0] !== "web-config",
      });
    }
    window.addEventListener("viesett-session-expired", expired);
    return () => window.removeEventListener("viesett-session-expired", expired);
  }, [client]);
  async function connect(token: string) {
    client.removeQueries({
      predicate: (query) => query.queryKey[0] !== "web-config",
    });
    if (config.data?.browser_sessions) {
      const session = await api.exchange(token.trim());
      setCsrf(session.csrf_token);
      setToken(null);
    } else setToken(token.trim());
    setConnected(true);
    setTokenInput("");
  }
  async function disconnect() {
    if (config.data?.browser_sessions) {
      try {
        await api.logout();
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 401)) {
          setError(e);
          return;
        }
      }
    }
    setToken(null);
    setCsrf(null);
    setConnected(false);
    client.clear();
    navigate("/");
  }
  async function run(action: () => Promise<void>) {
    setError(null);
    setBusy(true);
    try {
      await action();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  async function completeConnection(token: string) {
    await connect(token);
    const action = pending;
    setPending(null);
    if (action) await run(action);
  }
  const access: Access = {
    connected,
    working: busy,
    connect,
    disconnect,
    request: (action, existingOnly = false) => {
      if (busy) return;
      if (connected) void run(action);
      else {
        setError(null);
        setReopening(existingOnly);
        setPending(() => action);
      }
    },
    uploads: (action) => {
      void run(async () => {
        setPolicies(await api.policies());
        setAfterPolicy(() => action);
        setAccepted(false);
      });
    },
  };
  return (
    <AccessContext.Provider value={access}>
      <RouteFocus />
      <a className="skip" href="#main">
        {say("Skip to content", "Ga naar de inhoud")}
      </a>
      {config.data?.demo && (
        <div className="demo-banner">
          <ShieldCheck size={14} />{" "}
          {say(
            "Demo data · Fictional property and documents · No live register",
            "Demogegevens · Fictief pand en fictieve documenten · Geen live register",
          )}
        </div>
      )}
      {config.isError && !config.data ? (
        <main className="start" id="main">
          <Brand />
          <h1>
            {say("We couldn’t open Viesett", "Viesett kon niet worden geopend")}
          </h1>
          <p role="alert">
            {say(
              "Check your connection and try again.",
              "Controleer je verbinding en probeer opnieuw.",
            )}
          </p>
          <button className="button" onClick={() => void config.refetch()}>
            {say("Try again", "Opnieuw proberen")}
          </button>
        </main>
      ) : config.isPending ||
        (config.data?.browser_sessions && !sessionChecked) ? (
        <main id="main" className="start">
          <Brand />
          <Busy>
            {config.isPending
              ? say("Opening Viesett…", "Viesett openen…")
              : say(
                  "Restoring your private session…",
                  "Je privésessie herstellen…",
                )}
          </Busy>
        </main>
      ) : (
        <Routes>
          <Route
            path="/"
            element={
              <Start
                demo={config.data?.demo ?? false}
                listingLinks={config.data?.listing_links ?? false}
              />
            }
          />
          <Route
            path="/workspaces/:id/documents/:documentId"
            element={connected ? <PdfViewer /> : <ConnectScreen />}
          />
          <Route
            path="/workspaces/:id/:section?"
            element={
              connected ? (
                <Suspense
                  fallback={
                    <main className="start" id="main">
                      <Busy />
                    </main>
                  }
                >
                  <DossierPage
                    maxBytes={config.data?.max_upload_bytes ?? 10 * 1024 * 1024}
                  />
                </Suspense>
              ) : (
                <ConnectScreen />
              )
            }
          />
          <Route
            path="*"
            element={
              <main id="main" className="start">
                <Brand />
                <h1>{say("Page not found.", "Pagina niet gevonden.")}</h1>
                <Link to="/">
                  {say("Return to Viesett", "Terug naar Viesett")}
                </Link>
              </main>
            }
          />
        </Routes>
      )}
      {!!error && !pending && (
        <div className="toast">
          <ErrorMessage error={error} />
          <button
            className="icon-button"
            onClick={() => setError(null)}
            aria-label={say("Dismiss message", "Melding sluiten")}
          >
            <X size={16} />
          </button>
        </div>
      )}
      {busy && (
        <div className="activity" role="status">
          <LoaderCircle size={15} className="spin" />{" "}
          {say("Updating your private dossier…", "Je privédossier bijwerken…")}
        </div>
      )}
      {pending && (
        <Modal
          title={
            reopening
              ? say("Reopen your dossiers", "Je dossiers opnieuw openen")
              : say("Open your private workspace", "Je privéomgeving openen")
          }
          close={() => {
            setPending(null);
            setTokenInput("");
            setError(null);
          }}
        >
          <p>
            {say(
              "Use the access token for your existing account. A new account cannot open your previous dossiers.",
              "Gebruik het toegangstoken van je bestaande account. Een nieuw account geeft geen toegang tot je eerdere dossiers.",
            )}
          </p>
          {reopening && (
            <p className="small">
              {say(
                "Lost or expired token? Ask the operator to restore access to your existing account.",
                "Token kwijt of verlopen? Vraag de beheerder om toegang tot je bestaande account te herstellen.",
              )}
            </p>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!busy) void run(() => completeConnection(tokenInput));
            }}
          >
            <label htmlFor="access-token">
              {say("Access token", "Toegangstoken")}
            </label>
            <input
              id="access-token"
              type="password"
              autoComplete="off"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              required
              minLength={40}
            />
            <button className="button" type="submit" disabled={busy}>
              {say("Connect", "Verbinden")}
            </button>
          </form>
          {!reopening && config.data?.development_session && (
            <>
              <div className="new-access">
                <h3>{say("First time here?", "Voor het eerst hier?")}</h3>
                <p>
                  {say(
                    "Start a separate, temporary account. Ask the operator about continued access before adding personal documents.",
                    "Start een apart, tijdelijk account. Vraag de beheerder hoe je toegang behoudt voordat je persoonlijke documenten toevoegt.",
                  )}
                </p>
              </div>
              <button
                className="button secondary"
                disabled={busy}
                onClick={() =>
                  void run(async () =>
                    completeConnection((await api.session()).token),
                  )
                }
              >
                {say("Start private evaluation", "Privéonderzoek starten")}
              </button>
            </>
          )}
          <ErrorMessage error={error} />
        </Modal>
      )}
      {policies && (
        <Modal
          title={say(
            "Before adding documents",
            "Voordat je documenten toevoegt",
          )}
          close={() => {
            setPolicies(null);
            setAfterPolicy(null);
          }}
        >
          <p>
            {say(
              "Upload only property documents you are entitled to provide. Avoid personal identity documents, private banking, health information and unrelated correspondence.",
              "Upload alleen vastgoeddocumenten die je mag delen. Vermijd identiteitsbewijzen, persoonlijke bankgegevens, medische informatie en correspondentie die hier los van staat.",
            )}
          </p>
          {policies
            .filter((p) =>
              ["UPLOAD_ATTESTATION", "PRIVACY_NOTICE"].includes(p.policy_type),
            )
            .map((p) => (
              <details key={p.id}>
                <summary>
                  {p.policy_type === "PRIVACY_NOTICE"
                    ? say("Privacy notice", "Privacyverklaring")
                    : say("Upload attestation", "Verklaring bij upload")}{" "}
                  · {p.version}
                </summary>
                {language === "nl" && (
                  <p className="small">Oorspronkelijke beleidstekst</p>
                )}
                <p className="policy-text">{p.text}</p>
              </details>
            ))}
          <label className="checkbox">
            <input
              type="checkbox"
              checked={accepted}
              onChange={(e) => setAccepted(e.target.checked)}
            />
            {say(
              "I confirm the upload attestation and have read the privacy notice. This does not provide consent on behalf of other people.",
              "Ik bevestig de uploadverklaring en heb de privacyverklaring gelezen. Hiermee geef ik geen toestemming namens anderen.",
            )}
          </label>
          <button
            className="button"
            disabled={!accepted || busy}
            onClick={() =>
              void run(async () => {
                for (const p of policies.filter((p) =>
                  ["UPLOAD_ATTESTATION", "PRIVACY_NOTICE"].includes(
                    p.policy_type,
                  ),
                ))
                  await api.acknowledge(p.id);
                setPolicies(null);
                setAfterPolicy(null);
                if (afterPolicy) await afterPolicy();
              })
            }
          >
            {say("Continue", "Doorgaan")}
          </button>
        </Modal>
      )}
    </AccessContext.Provider>
  );
}
