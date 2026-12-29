import { say as ui } from "./language";
import { Badge } from "./components";
import type { Requirement, DocumentSummaryResponse as Doc } from "./contracts";
import { kind, label } from "./copy";

export function conditionalExplanation(item: Requirement) {
  if (item.kind === "ASBESTOS_CERTIFICATE")
    return ui(
      "The relevant construction date, accessible area and transfer conditions are not yet established.",
      "De relevante bouwdatum, toegankelijke oppervlakte en overdrachtsvoorwaarden staan nog niet vast.",
    );
  if (item.kind === "EPC")
    return ui(
      "The type of transfer and any applicable exceptions need reliable confirmation.",
      "Het soort overdracht en eventuele uitzonderingen moeten betrouwbaar worden bevestigd.",
    );
  if (item.kind === "ELECTRICAL_INSPECTION")
    return ui(
      "Installation history, previous inspections and the transfer situation can change which report is needed.",
      "De installatiegeschiedenis, eerdere keuringen en de overdrachtssituatie bepalen mee welk verslag nodig is.",
    );
  if (item.kind === "SOIL_CERTIFICATE")
    return ui(
      "The transfer type and coverage of the official parcels still need confirmation.",
      "De aard van de overdracht en de dekking van de officiële percelen moeten nog worden bevestigd.",
    );
  return ui(
    "We need reliable information to establish whether this check applies.",
    "We hebben betrouwbare informatie nodig om te bepalen of deze controle van toepassing is.",
  );
}

export function Requirements({
  items,
  interactive = true,
  documents = [],
  nl = false,
}: {
  items: Requirement[];
  interactive?: boolean;
  documents?: Doc[];
  nl?: boolean;
}) {
  const say = (en: string, dutch: string) => (nl ? dutch : en);
  const supplied = documents.filter((d) => d.can_view);
  const completed = supplied.filter((d) => d.status === "ANALYZED");
  const received = items.filter((r) => r.presence === "PRESENT");
  const required = items.filter(
    (r) => r.applicability === "REQUIRED" && r.presence !== "PRESENT",
  );
  const may = items.filter(
    (r) =>
      ["CONDITIONAL", "UNKNOWN"].includes(r.applicability) &&
      r.presence !== "PRESENT",
  );
  const other = items.filter(
    (r) =>
      ["NOT_REQUIRED", "NOT_YET_EFFECTIVE"].includes(r.applicability) &&
      r.presence !== "PRESENT",
  );
  function rows(values: Requirement[], conditional = false) {
    return values.map((r, i) => (
      <div className="checklist-row" key={r.rule.code + ":" + i}>
        <div>
          <strong>
            {kind(r.kind)}
            {r.variant && r.variant !== "UNSPECIFIED"
              ? ` · ${label(r.variant)}`
              : ""}
          </strong>
          <p>
            {r.applicability_basis === "BUYER_CONTEXT"
              ? ui(
                  "Based on your planned purchase. Confirm whether this check applies.",
                  "Op basis van je voorgenomen aankoop. Bevestig of deze controle van toepassing is.",
                )
              : conditional
                ? conditionalExplanation(r)
                : r.reason}
          </p>
          {conditional && (
            <p className="small">
              {ui(
                "Not counted as a confirmed missing requirement.",
                "Telt niet mee als een bevestigd ontbrekend vereiste.",
              )}
              {interactive &&
                ui(
                  " No answer is needed unless a specific transaction question is shown.",
                  " Je hoeft alleen te antwoorden als je een specifieke vraag over de overdracht krijgt.",
                )}
            </p>
          )}
          {r.presence === "PRESENT" && r.applicability === "CONDITIONAL" && (
            <p className="small">
              {ui(
                "Available document; applicability still needs confirmation.",
                "Document beschikbaar. De toepasselijkheid moet nog worden bevestigd.",
              )}
            </p>
          )}
          {conditional && (
            <details>
              <summary>{ui("Check details", "Details bekijken")}</summary>
              <p>{r.reason}</p>
            </details>
          )}
        </div>
        <Badge
          status={
            conditional
              ? "CONDITIONAL"
              : r.presence === "MISSING" &&
                  ["NOT_REQUIRED", "NOT_YET_EFFECTIVE"].includes(
                    r.applicability,
                  )
                ? r.applicability
                : r.presence
          }
        />
      </div>
    ));
  }
  return (
    <>
      <h3>{ui("Required now", "Nu vereist")}</h3>
      {required.length ? (
        <>
          <p className="small">
            {ui("Missing information for", "Informatie ontbreekt voor")}{" "}
            {required.length}{" "}
            {ui("confirmed applicable check", "toepasselijke controle")}
            {required.length === 1 ? "" : "s"}
            {ui(
              ". A data gap does not by itself establish a legally blocked sale.",
              ". Ontbrekende gegevens op zich betekenen niet dat de verkoop wettelijk geblokkeerd is.",
            )}
          </p>
          {rows(required)}
        </>
      ) : items.some((r) => r.applicability === "REQUIRED") ? (
        <p>
          {ui(
            "No confirmed required documents are missing from the checks established so far.",
            "Voor de vastgestelde controles ontbreken geen bevestigde verplichte documenten.",
          )}
        </p>
      ) : (
        <p>
          {ui(
            "Document requirements are still being established.",
            "Welke documenten vereist zijn wordt nog onderzocht.",
          )}
        </p>
      )}
      <h3>{ui("May apply", "Mogelijk van toepassing")}</h3>
      {may.length ? (
        rows(may, true)
      ) : (
        <p>
          {ui(
            "No additional conditional checks await applicability information.",
            "Er zijn geen andere voorwaardelijke controles waarvoor informatie over de toepasselijkheid ontbreekt.",
          )}
        </p>
      )}
      <h3>{say("Received", "Ontvangen")}</h3>
      {!!supplied.length && (
        <p>
          {nl
            ? `${supplied.length} ${supplied.length === 1 ? "bestand" : "bestanden"} ontvangen. ${completed.length} herkend en verwerkt. Alleen bruikbare documenten tellen mee voor de controles.`
            : `${supplied.length} file${supplied.length === 1 ? "" : "s"} received. ${completed.length} recognized and processed. Only usable documents count toward checks.`}
        </p>
      )}
      {received.length ? (
        rows(received)
      ) : (
        <p>
          {supplied.length || items.some((r) => r.document_ids.length)
            ? say(
                "Checks remain open. See each file for missing details, dates and scope.",
                "De controles staan nog open. Bekijk per bestand de ontbrekende gegevens, datums en reikwijdte.",
              )
            : say(
                "No documents received for these checks yet.",
                "Nog geen documenten ontvangen voor deze controles.",
              )}
        </p>
      )}
      {!!other.length && (
        <details className="requirements-deferred">
          <summary>
            {ui(
              "Not required now / not yet applicable",
              "Nu niet vereist / nog niet van toepassing",
            )}
          </summary>
          {rows(other)}
        </details>
      )}
    </>
  );
}
