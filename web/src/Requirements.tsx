import { Badge } from "./components";
import type { Requirement, DocumentSummaryResponse as Doc } from "./contracts";
import { kind, label } from "./copy";

export function conditionalExplanation(item: Requirement) {
  if (item.kind === "ASBESTOS_CERTIFICATE")
    return "The relevant construction date, accessible area and transfer conditions are not yet established.";
  if (item.kind === "EPC")
    return "The type of transfer and any applicable exceptions need reliable confirmation.";
  if (item.kind === "ELECTRICAL_INSPECTION")
    return "Installation history, previous inspections and the transfer situation can change which report is needed.";
  if (item.kind === "SOIL_CERTIFICATE")
    return "The transfer type and coverage of the official parcels still need confirmation.";
  return "We need reliable information to establish whether this check applies.";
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
              ? "Based on your planned purchase. Confirm whether this check applies."
              : conditional
                ? conditionalExplanation(r)
                : r.reason}
          </p>
          {conditional && (
            <p className="small">
              Not counted as a confirmed missing requirement.
              {interactive &&
                " No answer is needed unless a specific transaction question is shown."}
            </p>
          )}
          {r.presence === "PRESENT" && r.applicability === "CONDITIONAL" && (
            <p className="small">
              Available document; applicability still needs confirmation.
            </p>
          )}
          {conditional && (
            <details>
              <summary>Check details</summary>
              <p>{r.reason}</p>
            </details>
          )}
        </div>
        <Badge status={conditional ? "CONDITIONAL" : r.presence} />
      </div>
    ));
  }
  return (
    <>
      <h3>Required now</h3>
      {required.length ? (
        <>
          <p className="small">
            Missing information for {required.length} confirmed applicable check
            {required.length === 1 ? "" : "s"}. A data gap does not by itself
            establish a legally blocked sale.
          </p>
          {rows(required)}
        </>
      ) : items.some((r) => r.applicability === "REQUIRED") ? (
        <p>
          No confirmed required documents are missing from the checks
          established so far.
        </p>
      ) : (
        <p>Document requirements are still being established.</p>
      )}
      <h3>May apply</h3>
      {may.length ? (
        rows(may, true)
      ) : (
        <p>No additional conditional checks await applicability information.</p>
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
                "Checks remain open. See each file below for missing details, dates and scope.",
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
          <summary>Not required now / not yet applicable</summary>
          {rows(other)}
        </details>
      )}
    </>
  );
}
