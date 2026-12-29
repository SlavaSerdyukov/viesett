import { say as ui } from "./language";
import type { EvidenceResponse } from "./contracts";
import { date } from "./copy";

// These are provider record references, rather than buyer-facing property facts.
// Use the explicit fact key, never labels or guessed URI shapes, to select them.
function referenceFactCatalog() {
  const referenceFacts: Record<string, { title: string; valueLabel?: string }> =
    {
      "property.address.object_id": {
        title: ui(
          "Address registry reference",
          "Verwijzing naar het Adressenregister",
        ),
        valueLabel: ui("Provider object ID", "Objectnummer bij de bron"),
      },
      "property.address.municipality_code": {
        title: ui(
          "Municipality registry reference",
          "Verwijzing naar het gemeentenregister",
        ),
        valueLabel: ui("Municipality code", "Gemeentecode"),
      },
      "property.building_unit.object_id": {
        title: ui(
          "Building unit registry reference",
          "Verwijzing naar de gebouweenheid",
        ),
        valueLabel: ui("Provider object ID", "Objectnummer bij de bron"),
      },
      "property.building.object_id": {
        title: ui("Building registry reference", "Verwijzing naar het gebouw"),
        valueLabel: ui("Provider object ID", "Objectnummer bij de bron"),
      },
      "property.parcel.object_id": {
        title: ui("Parcel registry reference", "Perceelverwijzing"),
        valueLabel: ui("Provider object ID", "Objectnummer bij de bron"),
      },
      "property.heritage.object_id": {
        title: ui("Heritage registry reference", "Erfgoedverwijzing"),
        valueLabel: ui("Provider object ID", "Objectnummer bij de bron"),
      },
      "property.heritage.type_uri": {
        title: ui("Heritage type reference", "Verwijzing naar het erfgoedtype"),
      },
      "property.heritage.match_basis": {
        title: ui(
          "Heritage matching reference",
          "Verwijzing naar de erfgoedkoppeling",
        ),
      },
    };
  return referenceFacts;
}
const providers: Record<string, string> = {
  GRAR: "Digitaal Vlaanderen",
  HERITAGE: "Onroerend Erfgoed",
  FLOOD: "Waterinfo",
};

export function referenceFact(evidence: EvidenceResponse) {
  const referenceFacts = referenceFactCatalog();
  return evidence.authority === "OFFICIAL" &&
    Object.hasOwn(referenceFacts, evidence.key)
    ? referenceFacts[evidence.key]
    : undefined;
}

// An Evidence-page-only disclosure. Raw URIs, fact identifiers, arbitrary
// metadata and internal IDs are deliberately not rendered, even when opened.
export function EvidenceSourceDetails({
  evidence,
}: {
  evidence: EvidenceResponse;
}) {
  const reference = referenceFact(evidence);
  const rows = [
    ...new Map(
      evidence.sources
        .map((s) => ({
          provider:
            s.provider && Object.hasOwn(providers, s.provider)
              ? providers[s.provider]
              : undefined,
          retrieved: s.retrieved_at,
        }))
        .filter((s) => s.provider || s.retrieved)
        .map((s) => [JSON.stringify([s.provider, s.retrieved]), s]),
    ).values(),
  ];
  if (!rows.length && !reference?.valueLabel) return null;
  return (
    <details className="source-details">
      <summary>{ui("Source details", "Brongegevens")}</summary>
      {reference?.valueLabel && (
        <p>
          {reference.valueLabel}: {evidence.value}
        </p>
      )}
      {rows.map((row, i) => (
        <p key={i}>
          {row.provider && (
            <span>
              {ui("Provider:", "Aanbieder:")} {row.provider}
            </span>
          )}
          {row.provider && row.retrieved && " · "}
          {row.retrieved && (
            <span>
              {ui("Retrieved:", "Opgehaald op:")} {date(row.retrieved)}
            </span>
          )}
        </p>
      ))}
    </details>
  );
}
