import { say as ui } from "../language";
import { Badge, Citations, Empty, PageIntro } from "../components";
import type {
  CoOwnershipSummaryResponse as CoSnapshot,
  DossierSnapshotResponse as Dossier,
} from "../contracts";
import { label, date, money, componentLabel } from "../copy";
export function Exposure({ co, data }: { co: CoSnapshot; data: Dossier }) {
  return (
    <div className="exposure-grid">
      {co.financial_exposure_estimates.map((e) => {
        const work = co.planned_works.find((w) => w.key === e.planned_work_key);
        return (
          <article className="panel exposure" key={e.planned_work_key}>
            <div className="eyebrow">
              {ui(
                "Potential proportional exposure",
                "Mogelijk evenredig aandeel",
              )}
            </div>
            <h3>
              {work
                ? label(work.category)
                : ui("Documented work", "Gedocumenteerde werken")}
            </h3>
            {e.status === "CALCULATED" ? (
              <>
                <div className="exposure-amount">
                  {money(
                    e.estimated_proportional_amount?.amount,
                    e.estimated_proportional_amount?.currency,
                  )}
                </div>
                <dl className="calculation">
                  <div>
                    <dt>
                      {ui(
                        "Approved project cost",
                        "Goedgekeurde projectkosten",
                      )}
                    </dt>
                    <dd>
                      {money(
                        e.gross_project_cost?.amount,
                        e.gross_project_cost?.currency,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>
                      {ui(
                        "Explicit project funding",
                        "Uitdrukkelijk toegewezen projectmiddelen",
                      )}
                    </dt>
                    <dd>
                      {e.explicit_project_funding
                        ? money(
                            e.explicit_project_funding.amount,
                            e.explicit_project_funding.currency,
                          )
                        : ui("Not confirmed", "Onbevestigd")}
                    </dd>
                  </div>
                  <div>
                    <dt>
                      {ui(
                        "Remaining financing basis",
                        "Resterend te financieren bedrag",
                      )}
                    </dt>
                    <dd>
                      {money(
                        e.remaining_financing_basis?.amount,
                        e.remaining_financing_basis?.currency,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>
                      {ui(
                        "Documented applicable share",
                        "Gedocumenteerd toepasselijk aandeel",
                      )}
                    </dt>
                    <dd>
                      {e.share?.original_representation ??
                        ui("Not established", "Niet vastgesteld")}
                    </dd>
                  </div>
                  <div>
                    <dt>
                      {ui(
                        "Gross proportional amount",
                        "Bruto evenredig bedrag",
                      )}
                    </dt>
                    <dd>
                      {money(
                        e.gross_proportional_amount?.amount,
                        e.gross_proportional_amount?.currency,
                      )}
                    </dd>
                  </div>
                </dl>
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
            <p className="responsibility">
              {ui(
                "Legal payment responsibility:",
                "Wettelijke betalingsplicht:",
              )}{" "}
              <strong>{ui("Not determined", "Niet bepaald")}</strong>
            </p>
            <details open>
              <summary>
                {ui("Assumptions & sources", "Uitgangspunten en bronnen")}
              </summary>
              <ul>
                {e.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
              <Citations
                wid={data.workspace.id}
                sources={data.evidence
                  .filter((f) => e.source_evidence_ids.includes(f.id))
                  .flatMap((f) => f.sources)}
              />
            </details>
          </article>
        );
      })}
    </div>
  );
}

export function CoOwnership({
  co,
  data,
}: {
  co: CoSnapshot | null;
  data: Dossier;
}) {
  if (!co || co.co_ownership_status === "NOT_ESTABLISHED")
    return (
      <Empty
        title={ui(
          "No co-ownership information identified",
          "Geen informatie over mede-eigendom gevonden",
        )}
        text={ui(
          "Add the syndic information and co-ownership documents if this property forms part of a co-ownership.",
          "Voeg de informatie van de syndicus en de documenten over mede-eigendom toe als dit pand tot een mede-eigendom behoort.",
        )}
      />
    );
  return (
    <>
      <PageIntro
        title={ui(
          "The building beyond your front door",
          "Het gebouw achter je voordeur",
        )}
        description={ui(
          "Co-ownership information, shared costs and decisions to understand before you buy.",
          "Informatie over mede-eigendom, gezamenlijke kosten en beslissingen om vóór de aankoop te begrijpen.",
        )}
      />
      <section className="panel">
        <div className="section-heading">
          <h2>
            {co.identity?.association_name ??
              ui("Co-ownership association", "Vereniging van mede-eigenaars")}
          </h2>
          <Badge status={co.co_ownership_status} />
        </div>
        <dl className="facts">
          <div>
            <dt>{ui("Enterprise number", "Ondernemingsnummer")}</dt>
            <dd>
              {co.identity?.enterprise_number ??
                ui("Not available", "Niet beschikbaar")}
            </dd>
          </div>
          <div>
            <dt>{ui("Documented lot", "Gedocumenteerde kavel")}</dt>
            <dd>
              {co.identity?.lot_identifier ??
                ui("Not confirmed", "Onbevestigd")}
            </dd>
          </div>
          <div>
            <dt>{ui("Ownership share", "Eigendomsaandeel")}</dt>
            <dd>
              {co.identity?.ownership_share?.original_representation ??
                ui("Not confirmed", "Onbevestigd")}
            </dd>
          </div>
          <div>
            <dt>{ui("Syndic", "Syndicus")}</dt>
            <dd>
              {co.identity?.syndic_name ?? ui("Not supplied", "Niet opgegeven")}
            </dd>
          </div>
        </dl>
        <CoSources ids={co.identity?.evidence_ids ?? []} data={data} />
      </section>
      <section className="panel co-package">
        <h2>
          {ui("Article 3.94 information", "Informatie volgens artikel 3.94")}
        </h2>
        {co.article_3_94_completeness.map((c) => (
          <div className="checklist-row" key={c.code}>
            <div>
              <strong>{componentLabel(c.code)}</strong>
              <details>
                <summary>
                  {ui("Context & sources", "Context en bronnen")}
                </summary>
                <p>{c.reason}</p>
                <CoSources ids={c.evidence_ids} data={data} />
              </details>
              {c.coverage && (
                <p>
                  {ui("Coverage:", "Dekking:")}{" "}
                  {date(c.coverage.coverage_start)}–
                  {date(c.coverage.coverage_end)}
                  {c.coverage.gaps.length
                    ? ` · ${c.coverage.gaps.length}` +
                      ui(
                        " gap(s) in supplied coverage",
                        " hiaat/hiaten in de aangeleverde dekking",
                      )
                    : ui(
                        " · documented coverage available",
                        " · gedocumenteerde dekking beschikbaar",
                      )}
                </p>
              )}
            </div>
            <Badge status={c.status} />
          </div>
        ))}
      </section>
      <div className="fund-grid">
        {[
          [ui("Working capital", "Werkkapitaal"), co.current_working_capital],
          [
            ui("Reserve capital", "Reservekapitaal"),
            co.current_reserve_capital,
          ],
        ].map(([title, raw]) => {
          const value = raw as CoSnapshot["current_working_capital"];
          return (
            <section className="panel" key={String(title)}>
              <div className="eyebrow">{String(title)}</div>
              <h2>{money(value?.money.amount, value?.money.currency)}</h2>
              <p className="muted">
                {date(value?.effective_date)} ·{" "}
                {value
                  ? ui("Building amount", "Bedrag voor het gebouw")
                  : ui(
                      "Current building amount not established",
                      "Actueel bedrag voor het gebouw niet vastgesteld",
                    )}
              </p>
              <CoSources ids={value?.evidence_ids ?? []} data={data} />
            </section>
          );
        })}
      </div>
      <section className="panel">
        <h2>{ui("Planned works", "Geplande werken")}</h2>
        {co.planned_works.length ? (
          co.planned_works.map((w) => (
            <div className="checklist-row" key={w.key}>
              <div>
                <strong>{label(w.category)}</strong>
                <p>
                  {date(w.decision_date)} ·{" "}
                  {money(
                    w.approved_total_cost?.amount ??
                      w.estimated_total_cost?.amount,
                    w.approved_total_cost?.currency ??
                      w.estimated_total_cost?.currency,
                  )}
                </p>
              </div>
              <Badge status={w.decision_status} />
            </div>
          ))
        ) : (
          <p>
            {ui(
              "No supported work decision has been identified.",
              "Geen onderbouwd besluit over werken gevonden.",
            )}
          </p>
        )}
      </section>
      <Exposure co={co} data={data} />
      <section className="panel">
        <h2>{ui("Capital calls", "Kapitaaloproepen")}</h2>
        {co.capital_calls.length ? (
          co.capital_calls.map((c, i) => (
            <div className="checklist-row" key={i}>
              <div>
                <strong>
                  {c.reference ??
                    ui(
                      "Documented capital call",
                      "Gedocumenteerde kapitaaloproep",
                    )}
                </strong>
                <p>
                  {label(c.fund_type)} {ui("· due", "· vervalt op")}{" "}
                  {date(c.due_date)}{" "}
                  {ui(
                    "· responsibility needs confirmation",
                    "· betalingsplicht te bevestigen",
                  )}
                </p>
                <CoSources ids={c.evidence_ids} data={data} />
              </div>
              <strong>
                {money(
                  c.lot_specific_amount?.amount ?? c.total?.amount,
                  c.lot_specific_amount?.currency ?? c.total?.currency,
                )}
              </strong>
            </div>
          ))
        ) : (
          <p>
            {ui(
              "No structured capital call has been identified. Check the package's explicit call status above.",
              "Geen gestructureerde kapitaaloproep gevonden. Controleer hierboven de uitdrukkelijke vermelding over oproepen.",
            )}
          </p>
        )}
        <h2>{ui("Pending litigation", "Lopende geschillen")}</h2>
        {co.pending_litigation.length ? (
          co.pending_litigation.map((l, i) => (
            <p key={i}>
              {label(l.subject_category)} ·{" "}
              {money(
                l.amount_in_dispute?.amount,
                l.amount_in_dispute?.currency,
              )}{" "}
              {ui(
                "· Confirm status with the syndic/notary.",
                "· Bevestig de status met de syndicus of notaris.",
              )}
            </p>
          ))
        ) : (
          <p>
            {ui(
              "No supported pending-case disclosure has been identified. Absence here is not confirmation that none exists.",
              "Geen onderbouwde vermelding van lopende geschillen gevonden. Dit sluit lopende zaken niet uit.",
            )}
          </p>
        )}
      </section>
    </>
  );
}

function CoSources({ ids, data }: { ids: string[]; data: Dossier }) {
  return (
    <Citations
      wid={data.workspace.id}
      sources={data.evidence
        .filter((e) => ids.includes(e.id))
        .flatMap((e) => e.sources)}
    />
  );
}
