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
        Full buyer dossier {data.is_demo ? "· DEMO DATA" : ""}
      </div>
      <h1>{data.property.address ?? "Property review"}</h1>
      <p>
        Generated {date(new Date().toISOString())} · Information evaluated{" "}
        {date(data.evaluation_date)} · Dossier updated {date(data.last_updated)}
      </p>
      <PropertyFacts property={data.property} />
      <BuyerSummary data={data} nl={nl} />
      <Completeness value={data.completeness} />
      <h2>Findings and open questions</h2>
      {findings.length ? (
        findings.map((f) => (
          <FindingCard key={f.id} finding={f} wid={data.workspace.id} />
        ))
      ) : (
        <p>No current findings from the information analyzed so far.</p>
      )}
      <h2>Document checklist</h2>
      <Requirements
        items={data.requirements}
        interactive={false}
        documents={data.documents}
        nl={nl}
      />
      <h2>Documents supplied</h2>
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
              {d.display_name || (nl ? "Document" : "Supplied file")}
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
                    !lines.length || /^(Issue date|Printed validity):/.test(s),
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
          <h2>Buyer-provided transaction context · Unverified</h2>
          {data.context_answers.map((a) => (
            <p key={a.evidence_id}>{contextSummary(a)}</p>
          ))}
        </section>
      )}
      {data.co_ownership && <CoOwnership co={data.co_ownership} data={data} />}
      <Questions data={data} nl={nl} />
      <SourceAppendix data={data} sources={fullDossierSources(data)} />
      <PrintDisclaimer />
    </main>
  );
}
