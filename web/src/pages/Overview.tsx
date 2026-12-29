import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { Completeness, PropertyFacts } from "../components";
import { Exposure } from "./CoOwnership";
import { TransactionContext } from "../TransactionContext";
import type { DossierSnapshotResponse as Dossier } from "../contracts";
import { label } from "../copy";
import { humanSourceUrl, providerSource } from "../sources";
import { summary } from "./BuyerSummary";
import { language, say } from "../language";
import { parcelNote } from "../document-review";
import { missingInformation } from "../print-presentation";
export function Overview({ data }: { data: Dossier }) {
  const missing = missingInformation(data);
  const nl = language() === "nl";
  const { matters: attention, selected, first, flood } = summary(data, nl);
  const base = "/workspaces/" + data.workspace.id;
  return (
    <>
      <div className="intro-line">
        <h2>{say("Buyer summary", "Overzicht voor de koper")}</h2>
        <Link
          className="text-button"
          to={base + (data.documents.length ? "/journey" : "/documents")}
        >
          {data.documents.length
            ? say("Continue preparation", "Voorbereiding hervatten")
            : say("Add documents", "Documenten toevoegen")}{" "}
          <ArrowRight size={16} />
        </Link>
      </div>
      <div className="overview-columns">
        <section className="panel">
          <div className="section-heading">
            <h2>{say("Needs attention", "Aandachtspunten")}</h2>
            <span className="count">
              {data.findings.filter((f) => f.severity !== "INFO").length}
            </span>
          </div>
          {attention.length ? (
            attention.slice(0, 3).map((f) => (
              <div className="attention-row" key={f.id}>
                <span
                  className={`status-dot ${f.severity === "WARNING" ? "amber" : ""}`}
                />
                <div>
                  <Link
                    className="finding-link"
                    to={base + "/findings#finding-" + f.id}
                  >
                    <strong>{f.title}</strong>
                  </Link>
                  <p>
                    {f.group} · {label(f.severity)}
                    {f.sources
                      .filter(
                        (s) =>
                          s.page &&
                          data.documents.some(
                            (d) => d.can_view && d.id === s.document_id,
                          ),
                      )
                      .slice(0, 1)
                      .map((s) => (
                        <Link
                          className="page-link"
                          key={s.document_id}
                          to={
                            base +
                            "/documents/" +
                            s.document_id +
                            "?page=" +
                            s.page
                          }
                        >
                          {s.label} · p. {s.page}
                        </Link>
                      ))}
                  </p>
                </div>
              </div>
            ))
          ) : (
            <p className="muted">
              {say(
                "No current findings from the information analyzed so far. This does not guarantee the property has no issues.",
                "Geen actuele bevindingen op basis van de onderzochte informatie. Dit garandeert niet dat het pand vrij is van problemen.",
              )}
            </p>
          )}
          <Link
            className="text-button"
            to={`/workspaces/${data.workspace.id}/findings`}
          >
            {say("Review findings", "Bevindingen bekijken")}{" "}
            <ArrowRight size={15} />
          </Link>
        </section>
        <section className="panel">
          <div className="section-heading">
            <h2>{say("Missing information", "Ontbrekende informatie")}</h2>
            <span className="count">{missing.length}</span>
          </div>
          {missing.length ? (
            <>
              <p>
                {say(
                  "These items need more information before the relevant checks can be completed.",
                  "Er is meer informatie nodig om deze controles af te ronden.",
                )}
              </p>
              <ul className="missing-list">
                {missing.slice(0, 5).map((r) => (
                  <li key={r.key}>{r.text}</li>
                ))}
              </ul>
            </>
          ) : (
            <p>
              {say(
                "Check Documents for conditional requirements and source usability.",
                "Bekijk bij Documenten de voorwaardelijke vereisten en bruikbaarheid van bronnen.",
              )}
            </p>
          )}
          {data.completeness.conditional_count > 0 && (
            <p className="small">
              {say("May also apply", "Mogelijk ook van toepassing")} ·{" "}
              {data.completeness.conditional_count}
            </p>
          )}
          <Link
            className="text-button"
            to={`/workspaces/${data.workspace.id}/documents`}
          >
            {say("Review document checklist", "Controlelijst bekijken")}{" "}
            <ArrowRight size={15} />
          </Link>
        </section>
      </div>
      {(selected.length > 0 || flood) && (
        <section className="panel summary-lines">
          <h2>{say("From your documents", "Uit je documenten")}</h2>
          {selected.map(({ doc, lines, pages }) => (
            <div key={doc.id}>
              <strong>{doc.display_name}</strong>{" "}
              {[...pages]
                .sort((a, b) => a - b)
                .map((page) => (
                  <Link
                    key={page}
                    className="page-link"
                    aria-label={doc.display_name + " · p. " + page}
                    to={base + "/documents/" + doc.id + "?page=" + page}
                  >
                    p. {page}
                  </Link>
                ))}
              <p>{lines.join(" ")}</p>
            </div>
          ))}
          {flood && <p>Waterinfo — {parcelNote(flood, nl)}</p>}
        </section>
      )}
      <section className="next-action">
        <div>
          <div className="eyebrow">
            {say("Your next step", "Je volgende stap")}
          </div>
          <h2>{say("What to ask first", "Stel eerst deze vragen")}</h2>
          {first.length ? (
            <ol>
              {first.map((q) => (
                <li key={q.key}>
                  <Link to={base + "/questions#question-" + q.key}>
                    {nl && q.question_text_nl
                      ? q.question_text_nl
                      : q.question_text}
                  </Link>
                </li>
              ))}
            </ol>
          ) : (
            <p>
              {say(
                "Prepare a focused conversation with the seller, syndic or notary.",
                "Bereid een gericht gesprek voor met de verkoper, syndicus of notaris.",
              )}
            </p>
          )}
        </div>
        <Link
          className="button"
          to={`/workspaces/${data.workspace.id}/questions`}
        >
          {say("Review your questions", "Je vragen bekijken")}{" "}
          <ArrowRight size={16} />
        </Link>
      </section>
      <Completeness value={data.completeness} />
      <TransactionContext data={data} />
      <section className="panel">
        <div className="section-heading">
          <h2>{say("Property facts", "Gegevens over het pand")}</h2>
          <span className="small muted">
            {say(
              "According to the available official records",
              "Volgens de beschikbare officiële registers",
            )}
          </span>
        </div>
        <PropertyFacts property={data.property} />
        {data.property.source_states.some(
          (s) =>
            s.provider === "HERITAGE" && s.current_refresh_status === "SUCCESS",
        ) ? (
          <p>
            {data.property.heritage.length
              ? data.property.heritage.length +
                say(
                  " heritage record(s) matched the selected area. Review their published status and source.",
                  " erfgoedvermelding(en) gevonden in het geselecteerde gebied. Controleer de gepubliceerde status en bron.",
                )
              : say(
                  "No matching heritage designation or inventory record returned for the selected area.",
                  "Voor het geselecteerde gebied is geen overeenkomende aanduiding of inventarisvermelding van erfgoed gevonden.",
                )}
          </p>
        ) : (
          <p className="muted">
            {say(
              "Heritage information has not been confirmed. Refresh public information when the source is available.",
              "Erfgoedinformatie is niet bevestigd. Vernieuw de openbare gegevens zodra de bron beschikbaar is.",
            )}
          </p>
        )}
        {data.property.sources.map((s) => (
          <a
            className="small source-credit"
            href={humanSourceUrl(providerSource(s.provider)?.human_url)}
            key={s.provider}
            target="_blank"
            rel="noreferrer"
          >
            {s.attribution_text}
          </a>
        ))}
      </section>
      {data.co_ownership?.financial_exposure_estimates.length ? (
        <section>
          <div className="section-heading">
            <h2>
              {say(
                "Major works & potential exposure",
                "Grote werken en mogelijke kosten",
              )}
            </h2>
            <Link to={`/workspaces/${data.workspace.id}/co-ownership`}>
              {say("View co-ownership", "Mede-eigendom bekijken")}
            </Link>
          </div>
          <Exposure co={data.co_ownership} data={data} />
        </section>
      ) : null}
    </>
  );
}
