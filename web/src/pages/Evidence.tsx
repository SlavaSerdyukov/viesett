import { say as ui } from "../language";
import { Citations, Empty, PageIntro } from "../components";
import { Exposure } from "./CoOwnership";
import type { DossierSnapshotResponse as Dossier } from "../contracts";
import { associationLabel, date } from "../copy";
import { EvidenceSourceDetails, referenceFact } from "../EvidenceSourceDetails";
export function Evidence({ data }: { data: Dossier }) {
  return (
    <>
      <PageIntro
        title={ui(
          "Follow the facts to their source",
          "Volg de feiten tot aan de bron",
        )}
        description={ui(
          "Source observations from official records, uploaded documents and explicit derivations. Printed values alone do not confirm a fact about this property. Historical details remain in your private export.",
          "Gegevens uit officiële registers en geüploade documenten, met expliciete afleidingen. Afgedrukte waarden alleen bevestigen geen feit over dit pand. Historische gegevens blijven beschikbaar in je privé-export.",
        )}
      />
      {(["OFFICIAL", "DOCUMENTED", "INFERRED", "UNVERIFIED"] as const).map(
        (authority) => {
          const rows = data.evidence.filter((e) => e.authority === authority);
          return rows.length ? (
            <section className="panel" key={authority}>
              <h2>
                {authority === "OFFICIAL"
                  ? ui("Official records", "Officiële registers")
                  : authority === "DOCUMENTED"
                    ? ui("From documents", "Uit documenten")
                    : authority === "INFERRED"
                      ? ui("Derived / inferred", "Afgeleid")
                      : ui("Unverified information", "Onbevestigde informatie")}
              </h2>
              {rows.map((e) => (
                <div className="evidence-row" key={e.id}>
                  <div>
                    <strong>{referenceFact(e)?.title ?? e.label}</strong>
                    {e.sources.map((s) => {
                      if (!s.document_id) return null;
                      const doc = data.documents.find(
                        (d) => d.id === s.document_id,
                      );
                      const association = data.property.stale
                        ? "UNVERIFIED"
                        : (doc?.association ?? "UNVERIFIED");
                      return (
                        <p className="small" key={s.document_id}>
                          {association === "MATCHED"
                            ? ui(
                                "Printed in a matching document",
                                "Afgedrukt in een gekoppeld document",
                              )
                            : ui(
                                "Document only · ",
                                "Alleen in het document · ",
                              ) +
                              associationLabel(association) +
                              ui(
                                " · Not confirmed for this property",
                                " · Niet bevestigd voor dit pand",
                              )}
                        </p>
                      );
                    })}
                    {!referenceFact(e) && <p>{e.value}</p>}
                    <Citations sources={e.sources} wid={data.workspace.id} />
                    <EvidenceSourceDetails evidence={e} />
                  </div>
                  <span className="small muted">
                    {e.effective_date
                      ? ui("Source date", "Brondatum")
                      : ui("Recorded", "Vastgelegd")}{" "}
                    {date(e.effective_date ?? e.date)}
                  </span>
                </div>
              ))}
            </section>
          ) : null;
        },
      )}
      {data.co_ownership?.financial_exposure_estimates.length ? (
        <section>
          <h2>
            {ui("Derived / inferred calculations", "Afgeleide berekeningen")}
          </h2>
          <Exposure co={data.co_ownership} data={data} />
        </section>
      ) : null}
      {!data.evidence.length && (
        <Empty
          title={ui("No source facts yet", "Nog geen brongegevens")}
          text={ui(
            "Resolve a property or add readable documents to begin building the evidence trail.",
            "Bevestig een pand of voeg leesbare documenten toe om de bronnen te verzamelen.",
          )}
        />
      )}
    </>
  );
}
