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
          "This creation attempt can’t be reused. Check My dossiers before starting a new property check.",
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
  const saved = useQuery({
    queryKey: ["workspaces"],
    queryFn: api.workspaces,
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
        <span className="product-label">A clearer view before you buy</span>
        {access.connected ? (
          <button className="text-button" onClick={access.disconnect}>
            Log out
          </button>
        ) : (
          <button
            className="text-button"
            onClick={() => access.request(async () => {})}
          >
            Open my dossiers <ArrowUpRight size={15} />
          </button>
        )}
      </header>
      <main id="main" className="start">
        <div className="eyebrow">
          <span className="small-line" /> Buyer-side property due diligence
        </div>
        <h1 ref={title} tabIndex={-1}>
          Check a property
          <br />
          before you buy<span className="brand-dot">.</span>
        </h1>
        <p className="lead">
          Know what you're buying. See what's missing.
          <br />
          Understand what to ask next.
        </p>
        {dossierDeleted && <p role="status">Dossier deleted.</p>}
        <form className="address-form" onSubmit={check}>
          <label htmlFor="address">Enter the property address</label>
          <div className="address-control">
            <Search size={20} />
            <input
              id="address"
              name="address"
              placeholder={
                listingLinks
                  ? "Immoweb link or street, house number, city"
                  : "Street, house number, city"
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
              Check property <ArrowRight size={17} />
            </button>
          </div>
        </form>
        <p className="small muted">
          {demo
            ? "Demo addresses: Teststraat 42, 9000 Gent and Teststraat 42 bus 1, 9000 Gent. Real addresses are not looked up in this mode."
            : listingLinks
              ? "Paste an Immoweb listing link or enter an address. Review the official property before creating its private dossier."
              : "Address queries are checked with official public sources. Preview history is not saved."}
        </p>
        {listing && (
          <div
            className="listing-notice"
            role="status"
            aria-label="Listing address result"
          >
            {listing.status === "ADDRESS_FOUND" ? (
              <p>
                Address from the listing:{" "}
                <strong>{listing.address_query}</strong>. The listing is
                unverified; official records are checked separately.
              </p>
            ) : (
              <p>
                {listing.status === "UNSUPPORTED_LINK"
                  ? "Use an Immoweb property listing link, or enter the full property address."
                  : listing.status === "DISABLED"
                    ? "Listing import is unavailable in this mode. Enter the full property address to continue."
                    : listing.status === "ADDRESS_REQUIRED"
                      ? "The listing does not publish an unambiguous full address. Enter the street, number, postcode and municipality to continue."
                      : "The listing could not be read. You can continue by entering the full property address."}
              </p>
            )}
          </div>
        )}
        <ErrorMessage error={error} />
        {busy && <Busy>Finding the property…</Busy>}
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
            <span>Want to take a look around?</span>
            <button
              className="text-button"
              onClick={() =>
                access.request(async () =>
                  access.uploads(async () => open(await api.demo())),
                )
              }
            >
              Explore a sample dossier <ArrowRight size={16} />
            </button>
            <small>Fictional data. No personal documents needed.</small>
          </div>
        )}
        {access.connected && saved.data && saved.data.length > 0 && (
          <section className="saved">
            <h2>Your dossiers</h2>
            {saved.data.map((w) => (
              <div key={w.id} className="saved-item">
                <Link to={`/workspaces/${w.id}/overview`} className="saved-row">
                  <FolderOpen size={18} />
                  <span>
                    {w.canonical_address ?? "Property to be resolved"}
                  </span>
                  {w.is_demo && <small className="badge">Demo data</small>}
                  <ChevronRight size={17} />
                </Link>
                <DeleteDossier
                  id={w.id}
                  address={w.canonical_address ?? "Unresolved property"}
                />
              </div>
            ))}
          </section>
        )}
        <div className="principles">
          <div>
            <ShieldCheck />
            <h3>Start with the source</h3>
            <p>
              Official records and the documents you receive, with references
              you can follow.
            </p>
          </div>
          <div>
            <ListChecks />
            <h3>See the missing pieces</h3>
            <p>
              One clear checklist of available, missing and conditional
              information.
            </p>
          </div>
          <div>
            <MessageSquare />
            <h3>Know what to ask</h3>
            <p>
              Specific questions to clarify with your seller, syndic or notary.
            </p>
          </div>
        </div>
      </main>
      <footer className="landing-footer">
        Viesett · Property information for informed decisions
        <span>Flanders, Belgium</span>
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
  actionLabel = "Create buyer dossier",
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
      aria-label="Property preview result"
      className="preview panel"
      aria-live="polite"
    >
      <div className="eyebrow">
        {preview.is_demo ? "Demo property preview" : "Property preview"}
      </div>
      {preview.status === "UPSTREAM_UNAVAILABLE" ? (
        <>
          <h2>
            {preview.property.status === "INVALID_SOURCE_RESPONSE"
              ? "Official source response could not be confirmed"
              : "Official source temporarily unavailable"}
          </h2>
          <p>
            {preview.property.status === "INVALID_SOURCE_RESPONSE"
              ? "The official register returned information we could not validate. Your"
              : "We couldn't reach the official property register right now. Your"}{" "}
            address has not been marked as invalid.
          </p>
          <button className="button secondary" onClick={check}>
            Try again
          </button>
        </>
      ) : preview.status === "NOT_FOUND" ? (
        <>
          <h2>
            {preview.is_demo ? "Address not in the demo" : "Property not found"}
          </h2>
          <p>
            {preview.is_demo
              ? "This local demo contains Teststraat 42 and Teststraat 42 bus 1 in Gent. No lookup of real properties was made."
              : "No matching official address was returned. Check the spelling or try a more complete address."}
          </p>
        </>
      ) : preview.status === "NEEDS_SELECTION" ? (
        <>
          <h2>Choose the right property</h2>
          <p>
            We found more than one address or private unit. Select the one you
            are reviewing.
          </p>
          <fieldset>
            <legend className="sr-only">Property selection</legend>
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
              More results exist. Refine the address if yours is not listed.
            </p>
          )}
          <button
            className="button"
            disabled={!selection.selected_address_object_id || busy}
            onClick={check}
          >
            Continue <ArrowRight size={16} />
          </button>
        </>
      ) : (
        <>
          <Badge status={preview.property.status} />
          <h2>{preview.property.address}</h2>
          <PropertyFacts property={preview.property} />
          <p className="muted">
            Heritage has not been checked in this preview. Public information
            can be refreshed in your dossier.
          </p>
          <button className="button" disabled={busy} onClick={create}>
            {actionLabel} <ArrowRight size={16} />
          </button>
        </>
      )}
    </section>
  );
}
