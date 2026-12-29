import { say as ui } from "../language";
import { Brand, Citations } from "../components";
import { HandoffSelection } from "../HandoffSelection";
import { observations, parcelNote } from "../document-review";
import { SourceAppendix } from "../SourceCitations";
import { PrintActions, PrintDisclaimer } from "../PrintActions";
import { associationLabel, date, label, money } from "../copy";
import { ObservationDetails } from "./Findings";
import { contextSummary } from "../TransactionContext";
import {
  handoffSources,
  importantFindings,
  missingInformation,
  notaryQuestions,
  requirementName,
} from "../print-presentation";
import { sourcesForEvidence } from "../sources";
import type { DossierSnapshotResponse as Dossier } from "../contracts";

export function NotaryHandoff({
  data,
  nl = false,
}: {
  data: Dossier;
  nl?: boolean;
}) {
  const matters = importantFindings(data),
    questions = notaryQuestions(data);
  const missing = missingInformation(data);
  const attachments = data.documents
    .filter((doc) => doc.can_view)
    .map((doc) => {
      const { lines, pages } = observations(data, doc, nl);
      return {
        doc,
        lines,
        pages: [
          ...new Set([
            ...pages,
            ...matters
              .flatMap((f) => f.sources)
              .filter((source) => source.document_id === doc.id)
              .flatMap((source) => (source.page ? [source.page] : [])),
          ]),
        ].sort((a, b) => a - b),
      };
    });
  const conditional = data.requirements.filter((r) =>
    ["CONDITIONAL", "UNKNOWN"].includes(r.applicability),
  );
  const co =
    data.co_ownership?.co_ownership_status !== "NOT_ESTABLISHED"
      ? data.co_ownership
      : null;
  const approved =
    co?.planned_works.filter((w) => w.decision_status === "APPROVED") ?? [];
  const litigationState = co?.article_3_94_completeness.find(
    (c) => c.code === "PENDING_LITIGATION",
  );
  return (
    <main id="main" className="print-dossier notary-handoff">
      <PrintActions wid={data.workspace.id} notary />
      <Brand linked={false} />
      <p className="eyebrow">
        {ui(
          "Buyer property review · Prepared for notary review",
          "Woningonderzoek voor de koper · Voorbereid voor bespreking met de notaris",
        )}
        {data.is_demo ? ui(" · DEMO DATA", " · DEMOGEGEVENS") : ""}
      </p>
      <h1>{ui("Notary handoff", "Overzicht voor de notaris")}</h1>
      <p className="notary-address">
        {data.property.address ??
          ui(
            "Property identity not confirmed",
            "Identiteit van het pand onbevestigd",
          )}
      </p>
      <p className="print-dates">
        {ui("Generated", "Aangemaakt op")} {date(new Date().toISOString())}{" "}
        {ui("· Information evaluated", "· Informatie beoordeeld op")}{" "}
        {date(data.evaluation_date)}
      </p>

      <section className="notary-identity">
        <h2>{ui("Property identity", "Identificatie van het pand")}</h2>
        <p>
          {label(data.property.status)}
          {data.property.stale
            ? ui(
                " · Previous official data; refresh needed",
                " · Eerdere officiële gegevens, vernieuwen nodig",
              )
            : ""}
        </p>
        <p>
          {ui("Building unit:", "Gebouweenheid:")}{" "}
          {data.property.unit_id
            ? ui(
                "Matched to the official address",
                "Gekoppeld aan het officiële adres",
              )
            : ui("Not confirmed", "Onbevestigd")}
          {data.property.box
            ? ui(" · Box ", " · Bus ") + data.property.box
            : ""}
        </p>
        <p>
          {ui("Parcels:", "Percelen:")}{" "}
          {data.property.parcels.length
            ? data.property.parcels.join(" · ")
            : ui("Not confirmed", "Onbevestigd")}
        </p>
      </section>
      <section className="notary-status">
        <h2>{ui("Dossier status", "Dossierstatus")}</h2>
        <p>
          <strong>
            {data.completeness.percentage == null
              ? ui(
                  "Document requirements not yet established",
                  "Documentvereisten nog niet vastgesteld",
                )
              : data.completeness.percentage +
                ui("% information coverage", "% van de informatie beschikbaar")}
          </strong>{" "}
          {data.completeness.applicable_count > 0 && (
            <>
              · {data.completeness.completed_count}/
              {data.completeness.applicable_count}{" "}
              {ui(
                "applicable checks complete ·",
                "toepasselijke controles afgerond ·",
              )}{" "}
              {Math.max(
                0,
                data.completeness.applicable_count -
                  data.completeness.completed_count,
              )}{" "}
              {ui(
                "confirmed information gaps",
                "bevestigde informatietekorten",
              )}{" "}
            </>
          )}{" "}
          · {data.completeness.conditional_count}{" "}
          {ui("open applicability checks", "open vragen over toepasselijkheid")}
        </p>
        <p>
          {ui(
            "Completeness is information coverage, not a safety score. A data gap does not by itself establish a legally blocked sale.",
            "Volledigheid geeft de beschikbare informatie weer. Het is geen veiligheidsscore. Ontbrekende gegevens op zich betekenen niet dat de verkoop wettelijk geblokkeerd is.",
          )}
        </p>
      </section>
      {data.truncated && (
        <p className="notice">
          {ui(
            "This handoff uses a bounded current dossier projection. Additional sources/history remain in the private export; review the full record before relying on completeness.",
            "Dit overzicht toont een beperkte actuele selectie. Controleer het volledige dossier en de aanvullende bronnen en geschiedenis in de privé-export voordat je op de volledigheid vertrouwt.",
          )}
        </p>
      )}
      <section className="notary-matters">
        <h2>
          {ui(
            "Matters requiring professional attention",
            "Punten voor professionele beoordeling",
          )}
        </h2>
        {matters.length ? (
          matters.map((f, i) => (
            <article className="notary-matter" key={f.id}>
              <h3>{f.title}</h3>
              <p>{f.explanation}</p>
              <ObservationDetails observation={f.observation} />
              {!matters
                .slice(0, i)
                .some((other) => other.next_step === f.next_step) &&
                !questions.some(
                  (q) =>
                    (nl ? q.question_text_nl : q.question_text) === f.next_step,
                ) && (
                  <p>
                    <strong>{ui("Clarify:", "Te verduidelijken:")}</strong>{" "}
                    {f.next_step
                      .replace(
                        /^Clarify with the (seller|agent|syndic):\s*/i,
                        "",
                      )
                      .replace(
                        /^Please provide\b/i,
                        ui(
                          "Verify availability of",
                          "Controleer de beschikbaarheid van",
                        ),
                      )}
                  </p>
                )}
              <Citations sources={f.sources} wid={data.workspace.id} compact />
            </article>
          ))
        ) : (
          <p>
            {ui(
              "No current review findings from the information analyzed so far; this does not certify the property.",
              "Geen actuele aandachtspunten gevonden in de onderzochte informatie. Dit is geen garantie over het pand.",
            )}
          </p>
        )}
      </section>
      <section className="notary-missing">
        <h2>
          {ui(
            "Missing documents / information",
            "Ontbrekende documenten en informatie",
          )}
        </h2>
        {missing.length ? (
          <ul>
            {missing.map((r) => (
              <li key={r.key}>{r.text}</li>
            ))}
          </ul>
        ) : (
          <p>
            {data.completeness.applicable_count
              ? ui(
                  "No confirmed gaps in the current applicable checks.",
                  "Geen bevestigde tekorten in de huidige toepasselijke controles.",
                )
              : ui(
                  "Confirm which document requirements apply with your notary.",
                  "Bevestig met je notaris welke documentvereisten gelden.",
                )}
          </p>
        )}
        {!!conditional.length && (
          <>
            <h3>
              {ui(
                "May apply / unresolved",
                "Mogelijk van toepassing / nog te verduidelijken",
              )}
            </h3>
            <ul>
              {conditional.map((r) => (
                <li key={r.rule.code}>
                  {requirementName(r)}
                  {r.presence === "PRESENT"
                    ? ui(
                        " — document received; applicability unconfirmed",
                        " — document ontvangen, toepasselijkheid onbevestigd",
                      )
                    : ui(
                        " — applicability not established",
                        " — toepasselijkheid niet vastgesteld",
                      )}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      {!!data.context_answers?.length && (
        <section className="notary-context">
          <h2>
            {ui(
              "Unverified buyer context",
              "Onbevestigde informatie van de koper",
            )}
          </h2>
          {data.context_answers.map((a) => (
            <p key={a.evidence_id}>{contextSummary(a)}</p>
          ))}
        </section>
      )}
      <section>
        <h2>
          {ui(
            "Documents to accompany this report",
            "Documenten bij dit verslag",
          )}
        </h2>
        <p>
          {ui(
            "Share the original PDFs separately with your notary.",
            "Deel de oorspronkelijke pdf’s apart met je notaris.",
          )}
        </p>
        {attachments.length ? (
          <ul>
            {attachments.map(({ doc, pages, lines }) => (
              <li key={doc.id} className="notary-attachment">
                <strong>
                  {doc.display_name || ui("Document", "Document")}
                </strong>{" "}
                · {associationLabel(doc.association)}.
                {lines.length > 0 && " " + lines.join(" ")}
                {doc.association_note &&
                  (doc.association !== "MATCHED" ||
                    doc.kind === "FLOOD_REPORT") &&
                  ` ${parcelNote(doc, nl) || doc.association_note}`}
                {pages.length > 0 &&
                  ui(" Relevant pages: ", " Relevante pagina’s: ") +
                    pages.join(", ") +
                    "."}
              </li>
            ))}
          </ul>
        ) : (
          <p>
            {data.documents.length
              ? ui(
                  "No files are available to share yet. Check their processing status.",
                  "Er kunnen nog geen bestanden worden gedeeld. Controleer de verwerkingsstatus.",
                )
              : ui(
                  "No documents have been supplied.",
                  "Er zijn geen documenten aangeleverd.",
                )}
          </p>
        )}
        {!!missing.length && (
          <p>
            {ui(
              "See Missing documents / information above for the remaining items to obtain.",
              "Zie de ontbrekende documenten en informatie hierboven voor wat nog moet worden opgevraagd.",
            )}
          </p>
        )}
      </section>
      {co && (
        <section className="notary-co">
          <h2>
            {ui(
              "Co-ownership / planned works",
              "Mede-eigendom en geplande werken",
            )}
          </h2>
          <p>
            <strong>
              {co.identity?.association_name ??
                ui("Association not confirmed", "Vereniging niet bevestigd")}
            </strong>{" "}
            {ui("· Lot", "· Kavel")}{" "}
            {co.identity?.lot_identifier ??
              ui("not confirmed", "niet bevestigd")}{" "}
            {ui("· Ownership share", "· Eigendomsaandeel")}{" "}
            {co.identity?.ownership_share?.original_representation ??
              ui("not confirmed", "niet bevestigd")}
          </p>
          <p>
            {ui("Working capital:", "Werkkapitaal:")}{" "}
            {money(
              co.current_working_capital?.money.amount,
              co.current_working_capital?.money.currency,
            )}{" "}
            ({date(co.current_working_capital?.effective_date)}
            {ui(") · Reserve capital:", ") · Reservekapitaal:")}{" "}
            {money(
              co.current_reserve_capital?.money.amount,
              co.current_reserve_capital?.money.currency,
            )}{" "}
            ({date(co.current_reserve_capital?.effective_date)})
          </p>
          <h3>{ui("Approved works", "Goedgekeurde werken")}</h3>
          {approved.length ? (
            <ul>
              {approved.map((w) => (
                <li key={w.key}>
                  {label(w.category)}
                  {w.reference ? ` · ${w.reference}` : ""} ·{" "}
                  {money(
                    w.approved_total_cost?.amount,
                    w.approved_total_cost?.currency,
                  )}{" "}
                  {ui("· decision", "· besluit")} {date(w.decision_date)}
                  {w.expected_start
                    ? ui(" · expected ", " · verwacht ") +
                      date(w.expected_start)
                    : ""}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              {ui(
                "No approved works identified in the analyzed information.",
                "Geen goedgekeurde werken gevonden in de onderzochte informatie.",
              )}
            </p>
          )}
          <h3>{ui("Capital calls", "Kapitaaloproepen")}</h3>
          {co.capital_calls.length ? (
            <ul>
              {co.capital_calls.map((c, i) => (
                <li key={i}>
                  {c.reference ??
                    ui("Documented call", "Gedocumenteerde oproep")}{" "}
                  · {label(c.fund_type)} ·{" "}
                  {money(
                    c.lot_specific_amount?.amount ?? c.total?.amount,
                    c.lot_specific_amount?.currency ?? c.total?.currency,
                  )}{" "}
                  {ui("· due", "· vervalt op")} {date(c.due_date)}
                  {ui(
                    "; payment responsibility needs confirmation.",
                    ". De betalingsplicht moet worden bevestigd.",
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              {ui(
                "No structured call identified; confirm the supplied call disclosures.",
                "Geen gestructureerde oproep gevonden. Controleer de aangeleverde verklaringen hierover.",
              )}
            </p>
          )}
          <h3>{ui("Pending litigation", "Lopende geschillen")}</h3>
          {co.pending_litigation.length ? (
            <ul>
              {co.pending_litigation.map((l, i) => (
                <li key={i}>
                  {label(l.subject_category)} ·{" "}
                  {money(
                    l.amount_in_dispute?.amount,
                    l.amount_in_dispute?.currency,
                  )}{" "}
                  {ui(
                    "· status/responsibility need confirmation.",
                    "· status en betalingsplicht te bevestigen.",
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p>
              {litigationState?.status === "EXPLICIT_NONE"
                ? ui(
                    "Explicitly none in the supplied disclosure.",
                    "Uitdrukkelijk als afwezig vermeld in de aangeleverde verklaring.",
                  )
                : ui(
                    "No supported pending-case disclosure identified; absence is not confirmation that none exists.",
                    "Geen onderbouwde vermelding van lopende zaken gevonden. Dit sluit zulke zaken niet uit.",
                  )}
            </p>
          )}
        </section>
      )}
      {!!co?.financial_exposure_estimates.length && (
        <section className="notary-finance">
          <h2>{ui("Financial exposure", "Financiële gevolgen")}</h2>
          {co.financial_exposure_estimates.map((e) => (
            <article className="notary-exposure" key={e.planned_work_key}>
              <h3>
                {ui(
                  "Potential proportional exposure ·",
                  "Mogelijk evenredig aandeel ·",
                )}{" "}
                {label(
                  co.planned_works.find((w) => w.key === e.planned_work_key)
                    ?.category ??
                    ui("Documented work", "Gedocumenteerde werken"),
                )}
              </h3>
              {e.status === "CALCULATED" ? (
                <>
                  <p className="notary-amount">
                    {money(
                      e.estimated_proportional_amount?.amount,
                      e.estimated_proportional_amount?.currency,
                    )}
                  </p>
                  <p>
                    {ui("Project cost", "Projectkosten")}{" "}
                    {money(
                      e.gross_project_cost?.amount,
                      e.gross_project_cost?.currency,
                    )}{" "}
                    {ui(
                      "· Explicit project funding",
                      "· Uitdrukkelijk toegewezen projectmiddelen",
                    )}{" "}
                    {e.explicit_project_funding
                      ? money(
                          e.explicit_project_funding.amount,
                          e.explicit_project_funding.currency,
                        )
                      : ui("Not confirmed", "Onbevestigd")}{" "}
                    {ui("· Applicable share", "· Toepasselijk aandeel")}{" "}
                    {e.share?.original_representation ??
                      ui("Not established", "Niet vastgesteld")}
                  </p>
                  <p>
                    {ui(
                      "Remaining financing basis",
                      "Resterend te financieren bedrag",
                    )}{" "}
                    {money(
                      e.remaining_financing_basis?.amount,
                      e.remaining_financing_basis?.currency,
                    )}{" "}
                    {ui(
                      "· Gross proportional amount",
                      "· Bruto evenredig bedrag",
                    )}{" "}
                    {money(
                      e.gross_proportional_amount?.amount,
                      e.gross_proportional_amount?.currency,
                    )}
                  </p>
                </>
              ) : (
                <p>
                  {label(e.status)}
                  {ui(
                    ". A precise estimate is not available.",
                    ". Een precieze raming is niet beschikbaar.",
                  )}
                </p>
              )}
              <p>
                <strong>
                  {ui(
                    "Legal payment responsibility: Not determined",
                    "Wettelijke betalingsplicht niet bepaald",
                  )}
                </strong>
              </p>
              <ul className="notary-assumptions">
                {e.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
              <Citations
                sources={sourcesForEvidence(data, e.source_evidence_ids)}
                wid={data.workspace.id}
                compact
              />
            </article>
          ))}
        </section>
      )}
      <section className="notary-questions">
        <h2>{ui("Questions for the notary", "Vragen voor de notaris")}</h2>
        {questions.length ? (
          <ol>
            {questions.map((q) => (
              <li key={q.key}>
                <strong>
                  {nl && q.question_text_nl
                    ? q.question_text_nl
                    : q.question_text}
                </strong>
                <p>{q.reason}</p>
                <Citations
                  sources={q.sources}
                  wid={data.workspace.id}
                  compact
                />
              </li>
            ))}
          </ol>
        ) : (
          <p>
            {ui(
              "No notary-targeted question generated from the current information.",
              "Op basis van de huidige informatie is geen vraag voor de notaris opgesteld.",
            )}
          </p>
        )}
      </section>
      <HandoffSelection
        key={data.workspace.id + data.last_updated}
        wid={data.workspace.id}
        nl={nl}
      />
      <SourceAppendix data={data} sources={handoffSources(data)} />
      <PrintDisclaimer />
    </main>
  );
}
