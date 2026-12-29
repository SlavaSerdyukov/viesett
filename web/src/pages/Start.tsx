import { LanguageSwitch } from "../LanguageSwitch";
import { say } from "../language";
import { SavedStatus } from "./SavedStatus";
import { useLayoutEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  Search,
  ShieldCheck,
  ListChecks,
  MessageSquare,
  FolderOpen,
  ChevronRight,
} from "lucide-react";
import { api, ApiError, type Selection } from "../api";
import { useAccess } from "../access";
import { DeleteDossier } from "../DeleteDossier";
import { Brand, Busy, ErrorMessage, Badge, PropertyFacts } from "../components";
import type {
  PreviewResponse,
  DossierSnapshotResponse as Dossier,
  ListingPreview,
} from "../contracts";
// UUIDv7 carries an expiry anchor. All non-time payload bits come from Web Crypto.
function newCreationKey() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const now = Date.now();
  for (let i = 0; i < 6; i++) bytes[5 - i] = Math.floor(now / 256 ** i) & 255;
  bytes[6] = 0x70 | (bytes[6] & 15);
  bytes[8] = 0x80 | (bytes[8] & 63);
  return Array.from(
    bytes,
    (b, i) =>
      ([4, 6, 8, 10].includes(i) ? "-" : "") + b.toString(16).padStart(2, "0"),
  ).join("");
}

export function Start({
  demo,
  listingLinks = false,
}: {
  demo: boolean;
  listingLinks?: boolean;
}) {
  const [selection, setSelection] = useState<Selection>({ query: "" }),
    [preview, setPreview] = useState<PreviewResponse | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null);
  const [listing, setListing] = useState<ListingPreview | null>(null);
  const queryClient = useQueryClient();
  const previewRequest = useRef(0);
  const attempt = useRef<{ payload: string; key: string } | null>(null);
  async function create() {
    const payload = JSON.stringify(selection);
    if (attempt.current?.payload !== payload)
      attempt.current = { payload, key: newCreationKey() };
    try {
      const result = await api.create(selection, attempt.current.key);
      attempt.current = null;
      open(result);
    } catch (error) {
      if (error instanceof ApiError && [409, 410, 422].includes(error.status)) {
        throw new Error(
          say(
            "This creation attempt can’t be reused. Check My dossiers before starting a new property check.",
            "Deze poging kan niet worden hergebruikt. Controleer Mijn dossiers voordat je een nieuw onderzoek start.",
          ),
        );
      }
      throw error;
    }
  }
  const title = useRef<HTMLHeadingElement>(null);
  const location = useLocation();
  const dossierDeleted = location.state?.dossierDeleted === true;
  useLayoutEffect(() => {
    if (dossierDeleted) title.current?.focus();
  }, [dossierDeleted, location.key]);
  const access = useAccess(),
    navigate = useNavigate();
  const savedHeading = useRef<HTMLHeadingElement>(null);
  const address = useRef<HTMLInputElement>(null);
  useLayoutEffect(() => {
    if (access.connected && location.hash === "#dossiers")
      savedHeading.current?.focus();
    if (location.hash === "#address") address.current?.focus();
  }, [access.connected, location.key, location.hash]);
  const saved = useQuery({
    queryKey: ["workspaces"],
    queryFn: ({ signal }) => api.workspaces(signal),
    enabled: access.connected,
  });
  async function check(e?: FormEvent) {
    e?.preventDefault();
    const request = ++previewRequest.current;
    setBusy(true);
    setError(null);
    setPreview(null);
    setListing(null);
    try {
      let lookup = selection;
      if (/^https?:\/\//i.test(selection.query.trim())) {
        const found = await api.listing(selection.query.trim());
        if (request !== previewRequest.current) return;
        setListing(found);
        if (found.status !== "ADDRESS_FOUND" || !found.address_query) return;
        lookup = { query: found.address_query };
        setSelection(lookup);
      }
      const result = await api.preview(lookup);
      if (request === previewRequest.current) setPreview(result);
    } catch (e) {
      if (request === previewRequest.current) setError(e);
    } finally {
      if (request === previewRequest.current) setBusy(false);
    }
  }
  function open(data: Dossier) {
    queryClient.setQueryData(["dossier", data.workspace.id], data);
    navigate(`/workspaces/${data.workspace.id}/overview`);
  }
  return (
    <div className="landing">
      <header className="landing-header">
        <Brand />
        <span className="product-label">
          {say("Flanders, Belgium", "Vlaanderen, België")}
        </span>
        <LanguageSwitch />
        {access.connected ? (
          <button className="text-button" onClick={access.disconnect}>
            {say("Log out", "Afmelden")}
          </button>
        ) : (
          <button
            className="text-button"
            onClick={() =>
              access.request(async () => {
                navigate("/#dossiers");
              }, true)
            }
          >
            {say("Open my dossiers", "Mijn dossiers openen")}{" "}
            <ArrowUpRight size={15} />
          </button>
        )}
      </header>
      <main id="main" className="start">
        {access.connected && (
          <section
            id="dossiers"
            className="saved"
            aria-labelledby="saved-heading"
          >
            <div className="section-heading">
              <h2 id="saved-heading" tabIndex={-1} ref={savedHeading}>
                {say("Your dossiers", "Je dossiers")}
              </h2>
              <a href="#address" className="text-button">
                {say("Check another address", "Ander adres controleren")} ↓
              </a>
            </div>
            {saved.isPending && <Busy />}
            {saved.isError && (
              <p role="alert">
                {say(
                  "Your dossiers couldn’t be loaded.",
                  "Je dossiers konden niet worden geladen.",
                )}{" "}
                <button
                  className="text-button"
                  onClick={() => void saved.refetch()}
                >
                  {say("Try again", "Opnieuw proberen")}
                </button>
              </p>
            )}
            {saved.data?.length === 0 && (
              <p>
                {say(
                  "No dossiers in this account yet. Check an address below to begin.",
                  "Nog geen dossiers in dit account. Controleer hieronder een adres om te beginnen.",
                )}
              </p>
            )}
            {saved.data?.map((w) => (
              <div key={w.id} className="saved-item">
                <Link to={`/workspaces/${w.id}/overview`} className="saved-row">
                  <FolderOpen size={18} />
                  <span>
                    {w.canonical_address ??
                      say("Property to be resolved", "Pand nog te bevestigen")}
                  </span>
                  {w.is_demo && (
                    <small className="badge">
                      {say("Demo data", "Demogegevens")}
                    </small>
                  )}
                  <ChevronRight size={17} />
                </Link>
                <SavedStatus
                  id={w.id}
                  name={
                    w.canonical_address ??
                    say("Unresolved property", "Onbevestigd pand")
                  }
                />
                <DeleteDossier
                  id={w.id}
                  address={
                    w.canonical_address ??
                    say("Unresolved property", "Onbevestigd pand")
                  }
                />
              </div>
            ))}
          </section>
        )}
        <div className="intro-copy">
          <div className="eyebrow">
            <span className="small-line" />
            {say("Property review for buyers", "Woningonderzoek voor kopers")}
          </div>
          <h1 ref={title} tabIndex={-1}>
            {access.connected
              ? say("Check a property", "Een pand controleren")
              : say("Know what you're buying", "Weet wat je koopt")}
            <span className="brand-dot">.</span>
          </h1>
          <p className="lead">
            {say(
              "Check a Flemish address, review the documents and prepare questions for your seller or notary.",
              "Controleer een Vlaams adres, bekijk de documenten en bereid vragen voor de verkoper of notaris voor.",
            )}
          </p>
        </div>
        {dossierDeleted && (
          <p role="status">{say("Dossier deleted.", "Dossier verwijderd.")}</p>
        )}
        <form className="address-form" onSubmit={check}>
          <label htmlFor="address">
            {say(
              "Enter the property address",
              "Voer het adres van het pand in",
            )}
          </label>
          <div className="address-control">
            <Search size={20} />
            <input
              ref={address}
              id="address"
              name="address"
              placeholder={
                listingLinks
                  ? say(
                      "Immoweb link or street, house number, city",
                      "Immoweb-link of straat, huisnummer, gemeente",
                    )
                  : say(
                      "Street, house number, city",
                      "Straat, huisnummer, gemeente",
                    )
              }
              value={selection.query}
              onChange={(e) => {
                previewRequest.current += 1;
                attempt.current = null;
                setSelection({ query: e.target.value });
                setPreview(null);
                setError(null);
                setListing(null);
                setBusy(false);
              }}
              minLength={3}
              maxLength={listingLinks ? 2048 : 500}
              required
              autoComplete="street-address"
            />
            <button className="button" disabled={busy}>
              {say("Check property", "Pand controleren")}{" "}
              <ArrowRight size={17} />
            </button>
          </div>
        </form>
        <p className="small muted">
          {demo
            ? say(
                "Demo addresses: Teststraat 42, 9000 Gent and Teststraat 42 bus 1, 9000 Gent. Real addresses are not looked up in this mode.",
                "Demoadressen: Teststraat 42, 9000 Gent en Teststraat 42 bus 1, 9000 Gent. In deze modus worden geen echte adressen opgezocht.",
              )
            : listingLinks
              ? say(
                  "Paste an Immoweb listing link or enter an address. Review the official property before creating its private dossier.",
                  "Plak een Immoweb-link of voer een adres in. Controleer het officiële pand voordat je een privédossier aanmaakt.",
                )
              : say(
                  "Address queries are checked with official public sources. Preview history is not saved.",
                  "Adressen worden bij officiële openbare bronnen gecontroleerd. De geschiedenis van de voorvertoningen wordt niet bewaard.",
                )}
        </p>
        {listing && (
          <div
            className="listing-notice"
            role="status"
            aria-label={say(
              "Listing address result",
              "Adres uit de advertentie",
            )}
          >
            {listing.status === "ADDRESS_FOUND" ? (
              <p>
                {say("Address from the listing:", "Adres uit de advertentie:")}{" "}
                <strong>{listing.address_query}</strong>
                {say(
                  ". The listing is unverified; official records are checked separately.",
                  ". De advertentie is niet geverifieerd. De officiële registers worden apart gecontroleerd.",
                )}
              </p>
            ) : (
              <p>
                {listing.status === "UNSUPPORTED_LINK"
                  ? say(
                      "Use an Immoweb property listing link, or enter the full property address.",
                      "Gebruik een Immoweb-link naar een pand of voer het volledige adres in.",
                    )
                  : listing.status === "DISABLED"
                    ? say(
                        "Listing import is unavailable in this mode. Enter the full property address to continue.",
                        "Advertenties importeren is in deze modus niet beschikbaar. Voer het volledige adres in.",
                      )
                    : listing.status === "ADDRESS_REQUIRED"
                      ? say(
                          "The listing does not publish an unambiguous full address. Enter the street, number, postcode and municipality to continue.",
                          "De advertentie bevat geen eenduidig volledig adres. Voer straat, nummer, postcode en gemeente in.",
                        )
                      : say(
                          "The listing could not be read. You can continue by entering the full property address.",
                          "De advertentie kon niet worden gelezen. Voer het volledige adres in om verder te gaan.",
                        )}
              </p>
            )}
          </div>
        )}
        <ErrorMessage error={error} />
        {busy && <Busy>{say("Finding the property…", "Pand zoeken…")}</Busy>}
        {preview && (
          <PreviewCard
            busy={access.working}
            preview={preview}
            selection={selection}
            choose={setSelection}
            check={() => void check()}
            create={() => access.request(create)}
          />
        )}
        {demo && (
          <div className="demo-entry">
            <span>
              {say("Want to take a look around?", "Eerst even rondkijken?")}
            </span>
            <button
              className="text-button"
              onClick={() =>
                access.request(async () =>
                  access.uploads(async () => open(await api.demo())),
                )
              }
            >
              {say("Explore a sample dossier", "Voorbeelddossier bekijken")}{" "}
              <ArrowRight size={16} />
            </button>
            <small>
              {say(
                "Fictional data. No personal documents needed.",
                "Fictieve gegevens. Geen persoonlijke documenten nodig.",
              )}
            </small>
          </div>
        )}
        <div className="principles">
          <div>
            <ShieldCheck />
            <h3>{say("Start with the source", "Begin bij de bron")}</h3>
            <p>
              {say(
                "Official records and the documents you receive, with references you can follow.",
                "Officiële registers en ontvangen documenten, met verwijzingen die je kunt volgen.",
              )}
            </p>
          </div>
          <div>
            <ListChecks />
            <h3>{say("See the missing pieces", "Bekijk wat ontbreekt")}</h3>
            <p>
              {say(
                "One clear checklist of available, missing and conditional information.",
                "Eén duidelijke lijst van beschikbare, ontbrekende en voorwaardelijke informatie.",
              )}
            </p>
          </div>
          <div>
            <MessageSquare />
            <h3>{say("Know what to ask", "Weet wat je moet vragen")}</h3>
            <p>
              {say(
                "Specific questions to clarify with your seller, syndic or notary.",
                "Gerichte vragen voor je verkoper, syndicus of notaris.",
              )}
            </p>
          </div>
        </div>
        <p className="privacy-line">
          <ShieldCheck size={17} aria-hidden />
          {say(
            "PDFs are reviewed in your private dossier. Viesett highlights what needs checking. It cannot certify a property or replace professional advice.",
            "Pdf’s worden in je privédossier onderzocht. Viesett toont wat je moet controleren, maar geeft geen garanties en vervangt geen professioneel advies.",
          )}
        </p>
      </main>
      <footer className="landing-footer">
        {say(
          "Viesett · Property information for informed decisions",
          "Viesett · Vastgoedinformatie voor weloverwogen beslissingen",
        )}
        <span>{say("Flanders, Belgium", "Vlaanderen, België")}</span>
      </footer>
    </div>
  );
}

export function PreviewCard({
  preview,
  selection,
  choose,
  check,
  create,
  actionLabel = say("Create buyer dossier", "Koopdossier aanmaken"),
  busy = false,
}: {
  preview: PreviewResponse;
  selection: Selection;
  choose: (s: Selection) => void;
  check: () => void;
  create: () => void;
  actionLabel?: string;
  busy?: boolean;
}) {
  const result = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    result.current?.focus();
  }, [preview]);
  return (
    <section
      ref={result}
      tabIndex={-1}
      aria-label={say(
        "Property preview result",
        "Resultaat van het woningonderzoek",
      )}
      className="preview panel"
      aria-live="polite"
    >
      <div className="eyebrow">
        {preview.is_demo
          ? say("Demo property preview", "Voorbeeld van een fictief pand")
          : say("Property preview", "Voorvertoning van het pand")}
      </div>
      {preview.status === "UPSTREAM_UNAVAILABLE" ? (
        <>
          <h2>
            {preview.property.status === "INVALID_SOURCE_RESPONSE"
              ? say(
                  "Official source response could not be confirmed",
                  "Antwoord van de officiële bron kon niet worden bevestigd",
                )
              : say(
                  "Official source temporarily unavailable",
                  "Officiële bron tijdelijk niet beschikbaar",
                )}
          </h2>
          <p>
            {preview.property.status === "INVALID_SOURCE_RESPONSE"
              ? say(
                  "The official register returned information we could not validate. Your",
                  "Het officiële register leverde informatie die we niet konden valideren. Je",
                )
              : say(
                  "We couldn't reach the official property register right now. Your",
                  "We konden het officiële register niet bereiken. Je",
                )}{" "}
            {say(
              "address has not been marked as invalid.",
              "adres is niet als ongeldig gemarkeerd.",
            )}
          </p>
          <button className="button secondary" onClick={check}>
            {say("Try again", "Opnieuw proberen")}
          </button>
        </>
      ) : preview.status === "NOT_FOUND" ? (
        <>
          <h2>
            {preview.is_demo
              ? say("Address not in the demo", "Adres ontbreekt in de demo")
              : say("Property not found", "Pand niet gevonden")}
          </h2>
          <p>
            {preview.is_demo
              ? say(
                  "This local demo contains Teststraat 42 and Teststraat 42 bus 1 in Gent. No lookup of real properties was made.",
                  "Deze lokale demo bevat Teststraat 42 en Teststraat 42 bus 1 in Gent. Er zijn geen echte panden opgezocht.",
                )
              : say(
                  "No matching official address was returned. Check the spelling or try a more complete address.",
                  "Geen overeenkomend officieel adres gevonden. Controleer de spelling of geef een vollediger adres op.",
                )}
          </p>
        </>
      ) : preview.status === "NEEDS_SELECTION" ? (
        <>
          <h2>{say("Choose the right property", "Kies het juiste pand")}</h2>
          <p>
            {say(
              "We found more than one address or private unit. Select the one you are reviewing.",
              "Er zijn meerdere adressen of privatieve eenheden gevonden. Kies wat je onderzoekt.",
            )}
          </p>
          <fieldset>
            <legend className="sr-only">
              {say("Property selection", "Pandselectie")}
            </legend>
            {preview.choices.map((c) => (
              <label className="choice" key={c.address_id + ":" + c.unit_id}>
                <input
                  type="radio"
                  name="property-choice"
                  checked={
                    selection.selected_address_object_id === c.address_id &&
                    selection.selected_building_unit_object_id ===
                      (c.unit_id ?? undefined)
                  }
                  onChange={() =>
                    choose({
                      ...selection,
                      selected_address_object_id: c.address_id,
                      selected_building_unit_object_id: c.unit_id ?? undefined,
                    })
                  }
                />
                {c.label}
              </label>
            ))}
          </fieldset>
          {preview.truncated && (
            <p>
              {say(
                "More results exist. Refine the address if yours is not listed.",
                "Er zijn meer resultaten. Verfijn het adres als het jouwe er niet bij staat.",
              )}
            </p>
          )}
          <button
            className="button"
            disabled={!selection.selected_address_object_id || busy}
            onClick={check}
          >
            {say("Continue", "Doorgaan")} <ArrowRight size={16} />
          </button>
        </>
      ) : (
        <>
          <Badge status={preview.property.status} />
          <h2>{preview.property.address}</h2>
          <PropertyFacts property={preview.property} />
          <p className="muted">
            {say(
              "Heritage has not been checked in this preview. Public information can be refreshed in your dossier.",
              "Erfgoed is in deze voorvertoning niet gecontroleerd. Vernieuw de openbare gegevens in je dossier.",
            )}
          </p>
          <button className="button" disabled={busy} onClick={create}>
            {actionLabel} <ArrowRight size={16} />
          </button>
        </>
      )}
    </section>
  );
}
