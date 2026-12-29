import { dutchName } from "./dutch";
import { language } from "./language";
import { say as ui } from "./language";
import { Link } from "react-router-dom";
import { ArrowUpRight, FileText } from "lucide-react";
import type {
  CitationResponse,
  DossierSnapshotResponse as Dossier,
} from "./contracts";
import { date } from "./copy";
import { groupSources, humanSourceUrl } from "./sources";

function DocumentReference({
  to,
  text,
  label,
  icon = false,
}: {
  to: string;
  text: string | number;
  label?: string;
  icon?: boolean;
}) {
  return (
    <>
      <Link
        to={to}
        aria-label={label}
        className="interactive-document-reference"
      >
        {icon && <FileText size={13} />}
        {text}
      </Link>
      <span className="printed-document-reference">{text}</span>
    </>
  );
}

function SourceLink({
  source,
  wid,
  nl = language() === "nl",
}: {
  source: CitationResponse;
  wid: string;
  nl?: boolean;
}) {
  const href = humanSourceUrl(source.human_url);
  return source.document_id ? (
    <DocumentReference
      to={`/workspaces/${wid}/documents/${source.document_id}?page=${source.page ?? 1}`}
      text={
        (nl ? dutchName(source.label) : source.label) +
        (source.page ? ` · ${nl ? "pagina" : "page"} ${source.page}` : "")
      }
      icon
    />
  ) : href ? (
    <a href={href} target="_blank" rel="noreferrer">
      {ui(source.label, dutchName(source.label))}
      <ArrowUpRight size={12} />
    </a>
  ) : (
    <span>{ui(source.label, dutchName(source.label))}</span>
  );
}

export function Citations({
  sources,
  wid,
  compact = false,
  nl = language() === "nl",
}: {
  sources: CitationResponse[];
  wid: string;
  compact?: boolean;
  nl?: boolean;
}) {
  const groups = groupSources(sources);
  if (!groups.length) return null;
  return (
    <div className={`citation-groups${compact ? " compact-citations" : ""}`}>
      {[false, true].map((authority) => {
        const label = authority
          ? nl
            ? "Regel / richtlijn"
            : "Rule / guidance"
          : nl
            ? "Bronnen"
            : "Evidence";
        const rows = groups.filter(
          (g) => (g.source.kind === "RULE_AUTHORITY") === authority,
        );
        return rows.length ? (
          <div
            className="citation-group"
            role="group"
            aria-label={label}
            key={String(authority)}
          >
            <strong className="citation-group-label">{label}</strong>
            <div className="citations">
              {rows.map((group) => (
                <div className="citation-item" key={group.key}>
                  <SourceLink source={group.source} wid={wid} nl={nl} />
                </div>
              ))}
            </div>
          </div>
        ) : null;
      })}
    </div>
  );
}

export function SourceAppendix({
  sources,
  data,
}: {
  sources: CitationResponse[];
  data: Dossier;
}) {
  const groups = groupSources(sources);
  const publicSources = groups.filter(
    (g) =>
      !g.source.document_id &&
      ["OFFICIAL_REGISTER", "PUBLIC_INFORMATION"].includes(g.source.kind),
  );
  const rules = groups.filter((g) => g.source.kind === "RULE_AUTHORITY");
  const other = groups.filter(
    (g) =>
      !g.source.document_id &&
      ["USER_CONTEXT", "DERIVED"].includes(g.source.kind),
  );
  const documents = new Map<string, { label: string; pages: Set<number> }>();
  for (const { source } of groups) {
    if (!source.document_id) continue;
    const document = documents.get(source.document_id) ?? {
      label: source.label,
      pages: new Set<number>(),
    };
    if (source.page) document.pages.add(source.page);
    documents.set(source.document_id, document);
  }
  return (
    <section className="source-appendix">
      <h2>{ui("Source appendix", "Bronnenbijlage")}</h2>
      <h3>
        {ui(
          "Official registers and public sources",
          "Officiële registers en openbare bronnen",
        )}
      </h3>
      {publicSources.length ? (
        <ul>
          {publicSources.map(({ source, key }) => {
            const credit = data.property.sources.find(
              (s) => s.provider === source.provider,
            );
            const terms = humanSourceUrl(credit?.terms_reference);
            return (
              <li key={key}>
                <SourceLink source={source} wid={data.workspace.id} />
                {credit && (
                  <span className="source-credit">
                    {credit.attribution_text}{" "}
                    {ui("· Retrieved", "· Opgehaald op")}{" "}
                    {date(credit.retrieved_at)}
                    {terms && terms !== source.human_url ? (
                      <>
                        {" "}
                        ·{" "}
                        <a href={terms} target="_blank" rel="noreferrer">
                          {ui(
                            "Reuse conditions",
                            "Voorwaarden voor hergebruik",
                          )}
                        </a>
                      </>
                    ) : terms ? (
                      ui(
                        " · Reuse conditions on the source page",
                        " · Voorwaarden voor hergebruik op de bronpagina",
                      )
                    ) : (
                      ui(
                        " · Reuse reference requires review in source metadata",
                        " · Controleer de voorwaarden voor hergebruik in de brongegevens",
                      )
                    )}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p>
          {ui(
            "No public source references supplied.",
            "Geen verwijzingen naar openbare bronnen opgegeven.",
          )}
        </p>
      )}
      <h3>{ui("Uploaded documents", "Geüploade documenten")}</h3>
      {documents.size ? (
        <ul>
          {[...documents]
            .sort((a, b) => a[1].label.localeCompare(b[1].label))
            .map(([id, doc]) => (
              <li key={id}>
                <DocumentReference
                  to={`/workspaces/${data.workspace.id}/documents/${id}?page=${doc.pages.size ? Math.min(...doc.pages) : 1}`}
                  text={doc.label}
                />
                {!!doc.pages.size && (
                  <span className="source-pages">
                    {ui("Pages:", "Pagina’s:")}{" "}
                    {[...doc.pages]
                      .sort((a, b) => a - b)
                      .map((page, index) => (
                        <span key={page}>
                          {index > 0 && ", "}
                          <DocumentReference
                            to={`/workspaces/${data.workspace.id}/documents/${id}?page=${page}`}
                            label={`${doc.label} · ${ui("page", "pagina")} ${page}`}
                            text={page}
                          />
                        </span>
                      ))}
                  </span>
                )}
              </li>
            ))}
        </ul>
      ) : (
        <p>
          {ui(
            "No uploaded documents cited.",
            "Geen geüploade documenten aangehaald.",
          )}
        </p>
      )}
      <h3>
        {ui("Rules and official guidance", "Regels en officiële richtlijnen")}
      </h3>
      {rules.length ? (
        <ul>
          {rules.map(({ source, key }) => (
            <li key={key}>
              <SourceLink source={source} wid={data.workspace.id} />
            </li>
          ))}
        </ul>
      ) : (
        <p>
          {ui(
            "No rule references supplied.",
            "Geen verwijzingen naar regels opgegeven.",
          )}
        </p>
      )}
      {!!other.length && (
        <>
          <h3>{ui("Other evidence", "Andere bronnen")}</h3>
          <ul>
            {other.map(({ source, key }) => (
              <li key={key}>{ui(source.label, dutchName(source.label))}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
