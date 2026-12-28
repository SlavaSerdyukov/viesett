import type {
  DocumentSummaryResponse as Document,
  Requirement,
  DossierSnapshotResponse,
} from "../contracts";
import { observations, parcelNote } from "../document-review";
import { activeDocumentJob } from "../polling";

const fields: Record<string, string> = {
  "Installation address": "Installatieadres",
  "Property address": "Adres",
  "Inspection date": "Controledatum",
  "Inspection type": "Type controle",
  "Inspection conclusion": "Besluit van de controle",
  "Certificate number": "Attestnummer",
  "Certificate scope": "Toepassingsgebied attest",
  "Certificate reference": "Attestreferentie",
  "Issue date": "Uitgiftedatum",
  "Validity date": "Geldigheidsdatum",
  "Overall conclusion": "Eindconclusie",
  "Energy label": "Energielabel",
  "Energy score": "Energiescore",
  "Parcel identifier": "Perceelnummer",
  "Full parcel identifier": "Volledige perceelsleutel",
  "Soil information statement": "Vermelding in het grondeninformatieregister",
  "Risk-ground statement": "Risicogrond",
  "Building address": "Gebouwadres",
  "Reporting date": "Peildatum",
  "Working capital": "Werkkapitaal",
  "Reserve capital": "Reservekapitaal",
  "Seller arrears": "Achterstallen verkoper",
  "Pending litigation declaration": "Hangende rechtszaken",
  "Reserve calls declaration": "Oproepen reservekapitaal",
  "Minutes coverage": "Periode van de notulen",
  "Charges coverage": "Periode van de afrekeningen",
  "Approved balance reference": "Referentie goedgekeurde balans",
  "Report date": "Rapportdatum",
  "Request date": "Aanvraagdatum",
  "Request type": "Type aanvraag",
};

export function readingNL(d: Document) {
  const stages: Record<string, string> = {
    QUEUED: "In de wachtrij",
    READING: "Document wordt gelezen",
    OCR_READING: "Scan wordt gelezen met OCR",
    RETRY_SCHEDULED: "Nieuwe poging gepland",
    SAFETY_REVIEW: "Veiligheidscontrole",
    FAILED: "Lezen mislukt",
    PROCESSING_FAILED: "Verwerking onderbroken",
    OCR_REQUIRED: "Duidelijkere scan nodig",
    UNKNOWN: "Document niet herkend",
    NOT_ANALYZED: "Nog niet geanalyseerd",
    EXTRACTING: "Wordt verwerkt",
  };
  return (
    stages[d.status] ??
    (d.extraction_quality === "COMPLETE"
      ? "Document herkend"
      : "Gedeeltelijk gelezen")
  );
}

export function matchNL(d: Document) {
  return (
    (
      {
        MATCHED: "Pand komt overeen",
        MISMATCH: "Mogelijk ander pand",
        POSSIBLE_MATCH: "Controleer de eenheid",
      } as Record<string, string>
    )[d.association] ?? "Pand niet bevestigd"
  );
}

export function DocumentQuality({
  doc: d,
  requirements,
  nl,
  data,
}: {
  doc: Document;
  requirements: Requirement[];
  nl: boolean;
  data?: DossierSnapshotResponse;
}) {
  const say = (en: string, dutch: string) => (nl ? dutch : en);
  if (!d.can_view) return null;
  if (activeDocumentJob(d.job_status))
    return (
      <p>
        {say(
          "Upload received. You can leave this page once all uploads finish. Analysis continues in the background.",
          "Upload ontvangen. Wacht tot alle uploads klaar zijn. Het lezen gaat op de achtergrond verder.",
        )}
      </p>
    );
  const checks = requirements.filter(
    (r) => r.kind === d.kind && r.document_ids.includes(d.id),
  );
  const usable = checks.some(
    (r) =>
      r.presence === "PRESENT" &&
      r.validity_status !== "EXPIRED" &&
      r.document_ids.length === 1,
  );
  function advice() {
    if (["FAILED", "OCR_REQUIRED", "PROCESSING_FAILED"].includes(d.status))
      return say(
        "Check the original and upload a clearer copy if needed.",
        "Controleer het origineel en upload zo nodig een duidelijkere kopie.",
      );
    if (d.status === "NOT_ANALYZED")
      return say(
        "Read this document again before relying on it.",
        "Laat dit document opnieuw lezen voordat je erop vertrouwt.",
      );
    if (d.status === "UNKNOWN" || d.extraction_quality === "UNSUPPORTED")
      return say(
        "Check the original document type or request a supported copy.",
        "Controleer het documenttype of vraag een ondersteunde kopie.",
      );
    if (d.association === "MISMATCH")
      return say(
        "The identifiers differ. Request the document for this address and unit.",
        "De gegevens verschillen. Vraag het document voor dit adres en deze eenheid.",
      );
    if (d.kind === "PROPERTY_INFORMATION")
      return say(
        "This information extract cannot replace a soil certificate. Request the bodemattest separately.",
        "Dit uittreksel vervangt het bodemattest niet. Vraag het bodemattest afzonderlijk aan.",
      );
    if (d.association !== "MATCHED")
      return say(
        "Confirm the property, parcel or unit in the original.",
        "Controleer het pand, perceel of de eenheid in het origineel.",
      );
    if (
      checks.some(
        (r) => r.presence === "EXPIRED" || r.validity_status === "EXPIRED",
      )
    )
      return say(
        "Check the expiry date and request a current copy.",
        "Controleer de vervaldatum en vraag een geldig exemplaar.",
      );
    if (d.status === "ANALYZED" && usable && !d.unreadable_pages)
      return say(
        "Usable for a document check. Review the findings and whether the check applies.",
        "Bruikbaar voor een documentcontrole. Bekijk de bevindingen en ga na of de controle van toepassing is.",
      );
    if (checks.some((r) => r.presence === "PRESENT"))
      return say(
        "The checklist uses the available documents together. Check the scope of each one.",
        "De checklist beoordeelt de documenten samen. Controleer het toepassingsgebied van elk document.",
      );
    if (checks.length)
      return say(
        "Received, but the check remains open. Verify the dates, scope and missing details in the original.",
        "Ontvangen, maar de controle blijft open. Controleer de datums, het toepassingsgebied en de ontbrekende gegevens.",
      );
    if (d.extraction_quality !== "COMPLETE")
      return say(
        "Review the original before using these details.",
        "Controleer het origineel voordat je deze gegevens gebruikt.",
      );
    return null;
  }
  const action = advice();
  const inspected = data && observations(data, d, nl);
  const scope =
    d.kind === "ASBESTOS_CERTIFICATE" &&
    d.missing_fields.includes("Certificate scope");
  return (
    <>
      {d.status === "ANALYZED" && (
        <p className="reading-stages">
          {say(
            "Received · Processing complete · Type recognized",
            "Ontvangen · Verwerking voltooid · Type herkend",
          )}
          {" · "}
          {d.extraction_quality === "COMPLETE"
            ? say("Profile fields read", "Profielvelden gelezen")
            : say(
                "Check extracted details",
                "Controleer de uitgelezen gegevens",
              )}
        </p>
      )}
      {nl && inspected?.lines.map((line) => <p key={line}>{line}</p>)}
      {nl && d.kind === "FLOOD_REPORT" && <p>{parcelNote(d, nl)}</p>}
      {!nl && scope && (
        <p>
          The certificate conclusion applies to the inspected area. Confirm
          whether it covers private or shared parts.
        </p>
      )}
      {!!d.missing_fields?.length && (
        <p>
          {say("Could not read", "Niet vastgesteld")}:{" "}
          {d.missing_fields.map((f) => (nl ? (fields[f] ?? f) : f)).join(", ")}.
        </p>
      )}
      {action && <p className="document-guidance">{action}</p>}
    </>
  );
}
