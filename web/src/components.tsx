import { say as ui } from "./language";
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Check,
  House,
  LoaderCircle,
  FolderOpen,
  X,
  ArrowUpRight,
} from "lucide-react";
import type {
  CompletenessResponse,
  DossierSnapshotResponse as Dossier,
} from "./contracts";
import { label, date } from "./copy";
import { SOURCE_CATALOG } from "./contracts";
export { Citations } from "./SourceCitations";
export function RouteFocus() {
  const { pathname } = useLocation();
  const previous = useRef(pathname);
  useLayoutEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    if (document.querySelector("dialog[open]")) return;
    const heading = document.querySelector<HTMLElement>("main h1, main h2");
    if (heading) {
      heading.tabIndex = -1;
      heading.focus();
    }
  }, [pathname]);
  return null;
}
export function ErrorMessage({ error }: { error: unknown }) {
  return error ? (
    <p className="error" role="alert">
      {error instanceof Error
        ? error.message
        : ui(
            "This action could not be completed. Please try again.",
            "Deze actie is niet gelukt. Probeer opnieuw.",
          )}
    </p>
  ) : null;
}

export function Busy({
  children = ui("Loading your dossier…", "Je dossier laden…"),
}: {
  children?: ReactNode;
}) {
  return (
    <p className="busy" role="status">
      <LoaderCircle size={17} className="spin" />
      {children}
    </p>
  );
}

export function Brand({ linked = true }: { linked?: boolean }) {
  const mark = (
    <>
      <span className="brand-icon">
        <House size={19} />
      </span>
      viesett<span className="brand-dot">.</span>
    </>
  );
  return linked ? (
    <Link
      className="brand"
      to="/"
      aria-label={ui("Viesett home", "Startpagina Viesett")}
    >
      {mark}
    </Link>
  ) : (
    <span className="brand">{mark}</span>
  );
}

export function Badge({ status, text }: { status: string; text?: string }) {
  return (
    <span
      className={`badge ${["WARNING", "REVIEW", "MISSING", "PARTIAL", "BLOCKING_DATA_GAP", "FAILED", "OCR_REQUIRED", "MISMATCH"].includes(status) ? "review" : ["ANALYZED", "MATCHED", "PRESENT", "EXPLICIT_NONE", "RESOLVED"].includes(status) ? "good" : ""}`}
    >
      {text ?? label(status)}
    </span>
  );
}

export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    const previous = document.activeElement as HTMLElement | null;
    el?.showModal();
    return () => {
      el?.close();
      if (previous?.isConnected) previous.focus();
      else {
        const heading = document.querySelector<HTMLElement>("main h1, main h2");
        if (heading) {
          heading.tabIndex = -1;
          heading.focus();
        }
      }
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      <button
        className="icon-button dialog-close"
        aria-label={ui("Close dialog", "Venster sluiten")}
        onClick={close}
      >
        <X size={20} />
      </button>
      <h2 id="dialog-title">{title}</h2>
      {children}
    </dialog>
  );
}

export function PageIntro({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="page-intro">
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  );
}

export function Empty({ title, text }: { title: string; text: string }) {
  return (
    <section className="panel empty">
      <FolderOpen size={27} />
      <h3>{title}</h3>
      <p>{text}</p>
    </section>
  );
}

export function CopyButton({
  text,
  children = ui("Copy text", "Tekst kopiëren"),
}: {
  text: string;
  children?: ReactNode;
}) {
  const [done, setDone] = useState(false),
    [failed, setFailed] = useState(false);
  return (
    <>
      <button
        className="button secondary small-button"
        onClick={() => {
          void (async () => {
            try {
              if (!navigator.clipboard)
                throw new Error(
                  ui("Clipboard unavailable", "Klembord niet beschikbaar"),
                );
              await navigator.clipboard.writeText(text);
              setDone(true);
            } catch {
              setFailed(true);
            }
          })();
        }}
      >
        {done ? (
          <>
            <Check size={14} />
            {ui("Copied", "Gekopieerd")}
          </>
        ) : (
          children
        )}
      </button>
      {failed && (
        <span role="status">
          {ui(
            "Select the text to copy it manually.",
            "Selecteer de tekst om die zelf te kopiëren.",
          )}
        </span>
      )}
    </>
  );
}

export function Completeness({ value }: { value: CompletenessResponse }) {
  return (
    <section className="completeness panel">
      <div className="section-heading">
        <div>
          <div className="eyebrow">
            {ui("Information, not risk", "Volledigheid van informatie")}
          </div>
          <h2>{ui("Dossier completeness", "Volledigheid van het dossier")}</h2>
        </div>
        {value.percentage != null && (
          <span className="completion-number">{value.percentage}%</span>
        )}
      </div>
      {value.applicable_count > 0 ? (
        <>
          <progress
            aria-label={ui(
              "Dossier completeness",
              "Volledigheid van het dossier",
            )}
            value={value.completed_count}
            max={Math.max(1, value.applicable_count)}
          />
          <div className="completion-foot">
            <strong>
              {value.completed_count} {ui("of", "van")} {value.applicable_count}{" "}
              {ui(
                "applicable checks complete",
                "toepasselijke controles afgerond",
              )}
            </strong>
            <span>{label(value.state)}</span>
          </div>
        </>
      ) : (
        <strong>
          {ui(
            "Document requirements not yet established",
            "Documentvereisten nog niet vastgesteld",
          )}
        </strong>
      )}
      <p className="small muted">
        {value.conditional_count
          ? value.conditional_count +
            ui(
              " conditional checks await applicability information and are excluded from the percentage. ",
              " voorwaardelijke controles wachten op verduidelijking en tellen niet mee in het percentage. ",
            )
          : ""}
        {ui(
          "Completeness does not certify that the property has no issues.",
          "Een volledig dossier garandeert niet dat het pand vrij is van problemen.",
        )}
      </p>
    </section>
  );
}

export function PropertyFacts({ property }: { property: Dossier["property"] }) {
  return (
    <dl className="facts">
      <div>
        <dt>{ui("Building unit", "Gebouweenheid")}</dt>
        <dd>
          {property.unit_id
            ? ui(
                "Matched to the official address",
                "Gekoppeld aan het officiële adres",
              )
            : ui("Not confirmed", "Onbevestigd")}
        </dd>
      </div>
      <div>
        <dt>
          {property.parcels.length === 1
            ? ui("Parcel", "Perceel")
            : ui("Parcels", "Percelen")}
        </dt>
        <dd>
          {property.parcels.length
            ? property.parcels.join(" · ")
            : ui("Not available", "Niet beschikbaar")}
        </dd>
      </div>
      <div>
        <dt>{ui("Flood information", "Overstromingsinformatie")}</dt>
        <dd>
          {ui(
            "Official automatic score unavailable",
            "Geen automatische officiële score beschikbaar",
          )}{" "}
          <a
            href={SOURCE_CATALOG.FLOOD.human_url}
            target="_blank"
            rel="noreferrer"
          >
            {ui("Check via Waterinfo", "Controleren via Waterinfo")}{" "}
            <ArrowUpRight size={13} />
          </a>
        </dd>
      </div>
      <div>
        <dt>{ui("Last official refresh", "Laatste officiële bijwerking")}</dt>
        <dd>
          {date(property.last_refreshed)}
          {property.stale &&
            ui(
              " · Previous data, refresh needed",
              " · Eerdere gegevens, vernieuwen nodig",
            )}
        </dd>
      </div>
    </dl>
  );
}
