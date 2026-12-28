import type {
  DocumentSummaryResponse as Doc,
  DossierSnapshotResponse as Dossier,
  Requirement,
} from "./contracts";

export function fulfilment(doc: Doc, items: Requirement[], nl: boolean) {
  const checks = items.filter(
    (r) => r.kind === doc.kind && r.document_ids.includes(doc.id),
  );
  if (!checks.length || doc.status !== "ANALYZED") return "";
  const present = checks.filter(
    (r) => r.presence === "PRESENT" && r.validity_status !== "EXPIRED",
  );
  if (
    present.some((r) => r.document_ids.length === 1) &&
    doc.association === "MATCHED" &&
    !doc.unreadable_pages
  )
    return nl
      ? "Bruikbaar voor een documentcontrole. Controleer of die van toepassing is."
      : "Usable for a document check. Confirm whether it applies.";
  if (present.length)
    return nl
      ? "De controle is gedekt door de beschikbare stukken. Controleer de bijdrage van dit bestand."
      : "The available documents cover a check. Verify which copy applies.";
  if (
    checks.some(
      (r) => r.presence === "EXPIRED" || r.validity_status === "EXPIRED",
    )
  )
    return nl
      ? "De geldigheidsdatum is verstreken. Vraag een geldig exemplaar."
      : "The printed validity period has ended. Request a current copy.";
  return nl
    ? "Deze kopie volstaat nog niet voor de controle."
    : "This copy has not satisfied the check yet.";
}

export function parcelNote(doc: Doc, nl: boolean) {
  if (doc.kind !== "FLOOD_REPORT") return "";
  if (!nl) return doc.association_note ?? "";
  const signals = doc.association_signals ?? [];
  if (doc.association === "MISMATCH")
    return "De identificatie verschilt van die van het gekozen pand.";
  if (signals.includes("ambiguous_cadastral_reference"))
    return "Meerdere kadastrale verwijzingen zijn mogelijk. Controleer de volledige perceelsleutel.";
  if (signals.includes("section_number_only"))
    return "Sectie en perceelnummer komen overeen. De afdelingscode is niet bevestigd. Controleer de perceelsleutel voor de P-score en het gebouw voor de G-score.";
  if (signals.includes("partial_parcel_coverage"))
    return "Slechts een deel van de percelen is gedekt. Controleer het gebouw afzonderlijk.";
  return "Controleer het perceel voor de P-score en het gebouw voor de G-score afzonderlijk.";
}

// Only current, document-scoped observations with an actual page can be quoted.
// The display summary can also contain historical warnings and is never a source.
export function observations(data: Dossier, doc: Doc, nl: boolean) {
  const lines: string[] = [];
  const pages = new Set<number>();
  const facts = data.evidence.filter(
    (e) =>
      e.authority === "DOCUMENTED" &&
      e.sources.some(
        (s) =>
          s.document_id === doc.id &&
          s.kind === "DOCUMENT" &&
          s.page &&
          s.page > 0,
      ),
  );
  if (!doc.can_view || !doc.analysis_id || doc.status !== "ANALYZED")
    return { lines, pages };
  const say = (en: string, dutch: string) => (nl ? dutch : en);
  if (doc.association !== "MATCHED" || data.property.stale) {
    lines.push(
      say(
        "Document only. Property details need confirmation.",
        "Alleen documentgegevens. De koppeling met het pand is niet bevestigd.",
      ),
    );
    return { lines, pages };
  }
  if (data.truncated && !facts.length) {
    lines.push(
      say(
        "Check the original. This view has limited source details.",
        "Controleer het origineel. Dit overzicht bevat beperkte brongegevens.",
      ),
    );
    return { lines, pages };
  }
  if (doc.unreadable_pages || facts.some((e) => e.key.endsWith(".conflict"))) {
    lines.push(
      say(
        "Incomplete or conflicting evidence. Check the original.",
        "Onvolledige of tegenstrijdige gegevens. Controleer het origineel.",
      ),
    );
    return { lines, pages };
  }
  function value(key: string, allowed: RegExp) {
    const matches = facts.filter((e) => e.key === "document." + key);
    if (matches.length !== 1 || !allowed.test(matches[0].value)) return;
    for (const source of matches[0].sources) {
      if (source.document_id === doc.id && source.page) pages.add(source.page);
    }
    return matches[0].value;
  }
  if (doc.kind === "EPC") {
    const score = value("epc.energy_score", /^-?\d{1,4}(?:\.\d{1,2})?$/);
    if (score) {
      const unit = value("epc.energy_score_unit", /^kWh\/\(m² year\)$/);
      lines.push(
        say("Printed energy score", "Energiescore op het attest") +
          " " +
          score +
          (unit ? say(" kWh/(m² year)", " kWh/(m² jaar)") : ""),
      );
    }
    const label = value("epc.label", /^(?:A\+|[A-F])$/);
    lines.push(
      label
        ? say("Printed label ", "Energielabel op het attest ") + label
        : say(
            "Printed energy label not established. Check the complete EPC.",
            "Energielabel niet vastgesteld. Controleer het volledige EPC.",
          ),
    );
  }
  if (doc.kind === "ELECTRICAL_INSPECTION") {
    const result = value(
      "electrical.conforming",
      /^(?:True|False)$/i,
    )?.toLowerCase();
    lines.push(
      result === "false"
        ? say(
            "Inspection result recorded as non-conforming.",
            "Keuringsbesluit volgens het verslag is niet-conform.",
          )
        : result === "true"
          ? say(
              "Inspection result recorded as conforming.",
              "Keuringsbesluit volgens het verslag is conform.",
            )
          : say(
              "Inspection conclusion not established. Request the signed result.",
              "Keuringsbesluit niet vastgesteld. Vraag het ondertekende resultaat.",
            ),
    );
  }
  if (doc.kind === "ASBESTOS_CERTIFICATE") {
    const safe = value("asbestos.asbestos_safe", /^(?:True|False)$/i);
    if (safe?.toLowerCase() === "false")
      lines.push(
        say(
          "The certificate reports that the inspected area is not asbestos-safe.",
          "Het attest vermeldt een niet-asbestveilige toestand binnen het onderzochte gebied.",
        ),
      );
    if (
      !value(
        "asbestos.variant",
        /^(?:PRIVATE_UNIT|COMMON_PARTS|COMMONLY_USED_PARTS)$/,
      )
    )
      lines.push(
        say(
          "Confirm which parts the inspection covered.",
          "Bevestig welke delen onderzocht zijn.",
        ),
      );
  }
  return { lines, pages };
}
