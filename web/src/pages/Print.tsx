import { say as ui } from "../language";
import { useLayoutEffect, useRef } from "react";
import { Brand, PropertyFacts, Completeness } from "../components";
import { FindingCard } from "./Findings";
import { CoOwnership } from "./CoOwnership";
import { Questions } from "./Questions";
import type { DossierSnapshotResponse as Dossier } from "../contracts";
import { associationLabel, date, documentReadingStatus } from "../copy";
import { Requirements } from "../Requirements";
import { PrintActions, PrintDisclaimer } from "../PrintActions";
import { SourceAppendix } from "../SourceCitations";
import { fullDossierSources, importantFindings } from "../print-presentation";
import { contextSummary } from "../TransactionContext";
import { BuyerSummary } from "./BuyerSummary";
import { fulfilment, observations, parcelNote } from "../document-review";
import { matchNL, readingNL } from "./DocumentQuality";
export function PrintDossier({
  data,
  nl = false,
}: {
  data: Dossier;
  nl?: boolean;
}) {
  const findings = [
    ...importantFindings(data),
    ...data.findings.filter((finding) => finding.severity === "INFO"),
  ];
  const root = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    root.current
      ?.querySelectorAll<HTMLDetailsElement>("details:not(.source-details)")
      .forEach((detail) => {
        detail.open = true;
      });
  }, [data]);
  return (
    <main id="main" className="print-dossier" ref={root}>
      <PrintActions wid={data.workspace.id} notary={false} />
      <Brand linked={false} />
      <div className="eyebrow">
        {ui("Full buyer dossier", "Volledig koopdossier")}{" "}
        {data.is_demo ? ui("· DEMO DATA", "· DEMOGEGEVENS") : ""}
      </div>
      <h1>
        {data.property.address ?? ui("Property review", "Woningonderzoek")}
      </h1>
      <p>
        {ui("Generated", "Aangemaakt op")} {date(new Date().toISOString())}{" "}
        {ui("· Information evaluated", "· Informatie beoordeeld op")}{" "}
        {date(data.evaluation_date)}{" "}
        {ui("· Dossier updated", "· Dossier bijgewerkt op")}{" "}
        {date(data.last_updated)}
      </p>
      <BuyerSummary data={data} nl={nl} />
      <PropertyFacts property={data.property} />
      <Completeness value={data.completeness} />
      <h2>{ui("Findings and open questions", "Bevindingen en open vragen")}</h2>
      {findings.length ? (
        findings.map((f) => (
          <FindingCard key={f.id} finding={f} wid={data.workspace.id} />
        ))
      ) : (
        <p>
          {ui(
            "No current findings from the information analyzed so far.",
            "Geen actuele bevindingen op basis van de onderzochte informatie.",
          )}
        </p>
      )}
      <h2>{ui("Document checklist", "Controlelijst documenten")}</h2>
      <Requirements
        items={data.requirements}
        interactive={false}
        documents={data.documents}
        nl={nl}
      />
      <h2>{ui("Documents supplied", "Aangeleverde documenten")}</h2>
      {data.documents.map((d) => {
        const { lines, pages } = observations(data, d, nl);
        const covered = fulfilment(d, data.requirements, nl);
        const note = parcelNote(d, nl);
        const documentOnly = d.association !== "MATCHED" || data.property.stale;
        const showOriginal =
          documentOnly &&
          d.can_view &&
          d.status === "ANALYZED" &&
          d.summary.length > 0;
        const original = showOriginal
          ? (nl
              ? "Alleen op het document. Niet bevestigd voor dit pand. "
              : "Document only. These details are not confirmed for this property. ") +
            d.summary.join(" · ")
          : null;
        return (
          <article className="print-document" key={d.id}>
            <h3>
              {d.display_name ||
                (nl
                  ? ui("Document", "Document")
                  : ui("Supplied file", "Aangeleverd bestand"))}
              {!!pages.size &&
                " · p. " + [...pages].sort((a, b) => a - b).join(", ")}
            </h3>
            <p>
              {nl
                ? readingNL(d)
                : documentReadingStatus(d.status, d.extraction_quality)}{" "}
              · {nl ? matchNL(d) : associationLabel(d.association)}
            </p>
            {original ? (
              <p>{original}</p>
            ) : (
              lines.map((line) => <p key={line}>{line}</p>)
            )}
            {!documentOnly &&
              d.summary
                .filter(
                  (s) =>
                    !lines.length ||
                    /^(Issue date|Printed validity|afgiftedatum|vermelde geldigheid):/.test(
                      s,
                    ),
                )
                .map((s) => <p key={s}>{s}</p>)}
            {note && <p>{note}</p>}
            {covered && <p>{covered}</p>}
            {d.next_action && !nl && <p>{d.next_action}</p>}
          </article>
        );
      })}
      {!!data.context_answers?.length && (
        <section>
          <h2>
            {ui(
              "Buyer-provided transaction context · Unverified",
              "Informatie van de koper over de overdracht · Onbevestigd",
            )}
          </h2>
          {data.context_answers.map((a) => (
            <p key={a.evidence_id}>{contextSummary(a)}</p>
          ))}
        </section>
      )}
      {data.co_ownership && <CoOwnership co={data.co_ownership} data={data} />}
      <Questions data={data} nl={nl} print />
      <SourceAppendix data={data} sources={fullDossierSources(data)} />
      <PrintDisclaimer />
    </main>
  );
}
