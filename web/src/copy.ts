import { language, say } from "./language";
export const kindLabels: Record<string, string> = {
  UNKNOWN: "Unidentified document",
  EPC: "Energy performance certificate",
  ASBESTOS_CERTIFICATE: "Asbestos certificate",
  ELECTRICAL_INSPECTION: "Electrical inspection",
  SOIL_CERTIFICATE: "Soil certificate",
  FLOOD_REPORT: "Waterinfo flood report",
  PROPERTY_INFORMATION: "Property information extract",
  SYNDIC_INFORMATION: "Syndic information",
  AGM_MINUTES: "General meeting minutes",
  EXTRAORDINARY_AGM_MINUTES: "Extraordinary meeting minutes",
  BASIS_DEED: "Basis deed",
  CO_OWNERSHIP_REGULATIONS: "Co-ownership regulations",
  INTERNAL_RULES: "Internal rules",
  PERIODIC_CHARGE_STATEMENT: "Periodic charge statements",
  BALANCE_SHEET: "Approved balance sheet",
  CAPITAL_CALL: "Capital call",
  RESERVE_FUND_STATEMENT: "Reserve-capital statement",
  OTHER_CO_OWNERSHIP_DOCUMENT: "Other co-ownership document",
};
export const statusLabels: Record<string, string> = {
  UNSUPPORTED_LAYOUT: "Layout not supported",
  UNPARSEABLE: "Could not read supported fields",
  PARTIALLY_PARSED: "Partly analyzed",
  INVALID_SOURCE_RESPONSE: "Official response could not be confirmed",
  NOT_RESOLVED: "Property not yet confirmed",
  ANALYZED: "Analyzed",
  UNKNOWN: "Unknown document",
  OCR_REQUIRED: "Needs OCR review",
  FAILED: "Processing failed",
  PROCESSING_FAILED: "Processing could not be completed",
  QUEUED: "Queued for analysis",
  READING: "Reading document",
  OCR_READING: "Reading scanned pages with OCR",
  RETRY_SCHEDULED: "Processing temporarily interrupted. Retrying.",
  PENDING: "Waiting",
  IN_PROGRESS: "Analyzing",
  NOT_ANALYZED: "Not analyzed",
  SAFETY_REVIEW: "File safety review",
  MATCHED: "Matched",
  POSSIBLE_MATCH: "Review association",
  UNVERIFIED: "Not verified",
  MISMATCH: "Different property",
  PRESENT: "Available",
  EXPLICIT_NONE: "Explicitly none",
  MISSING: "Missing",
  PARTIAL: "Partial",
  UNUSABLE: "Not usable",
  EXPIRED: "Expired",
  MISMATCHED: "Different property",
  CONDITIONAL: "May apply",
  REQUIRED: "Required",
  NOT_REQUIRED: "Not required",
  NOT_YET_EFFECTIVE: "Not yet applicable",
  INFO: "Info",
  REVIEW: "Review",
  WARNING: "Needs attention",
  BLOCKING_DATA_GAP: "Missing information",
  COMPLETE: "Complete",
  INCOMPLETE: "Incomplete",
  BLOCKED_BY_MISSING_DATA: "More information needed",
  NOT_APPLICABLE: "Scope not established",
  RESOLVED: "Official address confirmed",
  PARTIALLY_RESOLVED: "Some official information unavailable",
  UPSTREAM_UNAVAILABLE: "Official source unavailable",
  NOT_FOUND: "Property not found",
  NEEDS_SELECTION: "Choose a property",
  NOT_ESTABLISHED: "No co-ownership information identified",
  DOCUMENTED: "Information available",
  APPROVED: "Approved",
  PROPOSED: "Proposed",
  REJECTED: "Rejected",
  POSTPONED: "Postponed",
  INFORMATION_ONLY: "For information",
  UNKNOWN_ALLOCATION: "Expense allocation not established",
  INSUFFICIENT_BUDGET: "Approved budget not established",
  CONFLICTING_INPUTS: "Conflicting information",
  CALCULATED: "Estimate available",
};
export function label(code: string) {
  return (
    (language() === "nl" ? statusLabelsNL[code] : undefined) ??
    statusLabels[code] ??
    code.toLowerCase().replaceAll("_", " ")
  );
}
export function associationLabel(code: string) {
  const states: Record<string, string> = {
    MATCHED: say("Matched to this property", "Gekoppeld aan dit pand"),
    UNVERIFIED: say(
      "Property association not confirmed",
      "Koppeling met dit pand onbevestigd",
    ),
    POSSIBLE_MATCH: say(
      "Possible property match",
      "Mogelijke koppeling met dit pand",
    ),
    MISMATCH: say(
      "May relate to a different property",
      "Betreft mogelijk een ander pand",
    ),
  };
  return states[code] ?? label(code);
}
export function documentReadingStatus(status: string, quality?: string | null) {
  if (
    [
      "QUEUED",
      "READING",
      "OCR_READING",
      "RETRY_SCHEDULED",
      "FAILED",
      "PROCESSING_FAILED",
    ].includes(status)
  )
    return label(status);
  if (quality === "PARTIAL")
    return say("Partially analyzed", "Gedeeltelijk verwerkt");
  if (quality === "MINIMAL")
    return say("Limited information read", "Beperkte informatie uitgelezen");
  if (quality === "UNSUPPORTED")
    return say("Unsupported document", "Niet-ondersteund document");
  return label(status);
}
export function kind(code: string) {
  return (
    (language() === "nl" ? kindLabelsNL[code] : undefined) ??
    kindLabels[code] ??
    code.toLowerCase().replaceAll("_", " ")
  );
}
export function money(
  amount: string | number | null | undefined,
  currency = "EUR",
) {
  return amount == null
    ? say("Not available", "Niet beschikbaar")
    : new Intl.NumberFormat(say("en-BE", "nl-BE"), {
        style: "currency",
        currency,
        maximumFractionDigits: 2,
      }).format(Number(amount));
}
export function date(value: string | null | undefined) {
  return value
    ? new Intl.DateTimeFormat(say("en-GB", "nl-BE"), {
        day: "numeric",
        month: "short",
        year: "numeric",
      }).format(new Date(value))
    : say("Date not supplied", "Datum niet opgegeven");
}
export function safeUri(uri: string | null) {
  if (!uri) return undefined;
  try {
    const u = new URL(uri);
    return u.protocol === "https:" && !u.username && !u.password
      ? u.href
      : undefined;
  } catch {
    return undefined;
  }
}

const componentLabels: Record<string, string> = {
  WORKING_CAPITAL: "Working capital amount",
  RESERVE_CAPITAL: "Reserve capital amount",
  SELLER_ARREARS: "Seller's outstanding arrears",
  RESERVE_CAPITAL_CALLS: "Reserve-capital calls",
  PENDING_LITIGATION: "Pending co-ownership litigation",
  AGM_MINUTES_3Y: "General meeting minutes · previous 3 years",
  PERIODIC_CHARGES_2Y: "Periodic charges · previous 2 years",
  LATEST_APPROVED_BALANCE_SHEET: "Latest approved balance copy",
};
export function componentLabel(code: string) {
  return (
    (language() === "nl" ? componentLabelsNL[code] : undefined) ??
    componentLabels[code] ??
    label(code)
  );
}

const kindLabelsNL: Record<string, string> = {
  UNKNOWN: "Onbekend document",
  EPC: "Energieprestatiecertificaat",
  ASBESTOS_CERTIFICATE: "Asbestattest",
  ELECTRICAL_INSPECTION: "Elektrische keuring",
  SOIL_CERTIFICATE: "Bodemattest",
  FLOOD_REPORT: "Overstromingsrapport van Waterinfo",
  PROPERTY_INFORMATION: "Vastgoedinlichtingen",
  SYNDIC_INFORMATION: "Informatie van de syndicus",
  AGM_MINUTES: "Notulen algemene vergadering",
  EXTRAORDINARY_AGM_MINUTES: "Notulen buitengewone algemene vergadering",
  BASIS_DEED: "Basisakte",
  CO_OWNERSHIP_REGULATIONS: "Reglement van mede-eigendom",
  INTERNAL_RULES: "Reglement van interne orde",
  PERIODIC_CHARGE_STATEMENT: "Periodieke afrekeningen",
  BALANCE_SHEET: "Goedgekeurde balans",
  CAPITAL_CALL: "Kapitaaloproep",
  RESERVE_FUND_STATEMENT: "Overzicht reservekapitaal",
  OTHER_CO_OWNERSHIP_DOCUMENT: "Ander document over mede-eigendom",
};

const statusLabelsNL: Record<string, string> = {
  UNSUPPORTED_LAYOUT: "Indeling niet ondersteund",
  UNPARSEABLE: "Ondersteunde velden niet leesbaar",
  PARTIALLY_PARSED: "Deels verwerkt",
  INVALID_SOURCE_RESPONSE: "Officieel antwoord niet bevestigd",
  NOT_RESOLVED: "Pand nog niet bevestigd",
  ANALYZED: "Verwerkt",
  UNKNOWN: "Onbekend document",
  OCR_REQUIRED: "Tekstherkenning te controleren",
  FAILED: "Verwerking mislukt",
  PROCESSING_FAILED: "Verwerking niet voltooid",
  QUEUED: "In wachtrij voor verwerking",
  READING: "Document wordt gelezen",
  OCR_READING: "Gescande pagina’s worden gelezen",
  RETRY_SCHEDULED: "Verwerking onderbroken. Nieuwe poging volgt.",
  PENDING: "In afwachting",
  IN_PROGRESS: "Wordt onderzocht",
  NOT_ANALYZED: "Niet verwerkt",
  SAFETY_REVIEW: "Veiligheidscontrole",
  MATCHED: "Gekoppeld",
  POSSIBLE_MATCH: "Koppeling controleren",
  UNVERIFIED: "Niet geverifieerd",
  MISMATCH: "Ander pand",
  PRESENT: "Beschikbaar",
  EXPLICIT_NONE: "Uitdrukkelijk geen",
  MISSING: "Ontbreekt",
  PARTIAL: "Gedeeltelijk",
  UNUSABLE: "Onbruikbaar",
  EXPIRED: "Vervallen",
  MISMATCHED: "Ander pand",
  CONDITIONAL: "Mogelijk van toepassing",
  REQUIRED: "Vereist",
  NOT_REQUIRED: "Niet vereist",
  NOT_YET_EFFECTIVE: "Nog niet van toepassing",
  INFO: "Informatie",
  REVIEW: "Controleren",
  WARNING: "Aandacht nodig",
  BLOCKING_DATA_GAP: "Ontbrekende informatie",
  COMPLETE: "Volledig",
  INCOMPLETE: "Onvolledig",
  BLOCKED_BY_MISSING_DATA: "Meer informatie nodig",
  NOT_APPLICABLE: "Toepassingsgebied niet vastgesteld",
  RESOLVED: "Officieel adres bevestigd",
  PARTIALLY_RESOLVED: "Sommige officiële gegevens ontbreken",
  UPSTREAM_UNAVAILABLE: "Officiële bron niet beschikbaar",
  NOT_FOUND: "Pand niet gevonden",
  NEEDS_SELECTION: "Kies een pand",
  NOT_ESTABLISHED: "Geen informatie over mede-eigendom gevonden",
  DOCUMENTED: "Informatie beschikbaar",
  APPROVED: "Goedgekeurd",
  PROPOSED: "Voorgesteld",
  REJECTED: "Afgewezen",
  POSTPONED: "Uitgesteld",
  INFORMATION_ONLY: "Ter informatie",
  UNKNOWN_ALLOCATION: "Kostenverdeling niet vastgesteld",
  INSUFFICIENT_BUDGET: "Goedgekeurd budget niet vastgesteld",
  CONFLICTING_INPUTS: "Tegenstrijdige informatie",
  CALCULATED: "Raming beschikbaar",
  ROOF: "Dak",
  FACADE: "Gevel",
  LIFT: "Lift",
  HEATING: "Verwarming",
  INSULATION: "Isolatie",
  WINDOWS: "Ramen",
  STRUCTURAL: "Structuur",
  ELECTRICAL_COMMON: "Gemeenschappelijke elektriciteit",
  FIRE_SAFETY: "Brandveiligheid",
  OTHER: "Overige",
  COMMON_PARTS: "Gemeenschappelijke delen",
  PRIVATE_UNIT: "Privatief deel",
  COMMONLY_USED_PARTS: "Gemeenschappelijk gebruikte delen",
  COMMONLY_USED: "Gemeenschappelijk gebruikte delen",
  PRIVATE: "Privatief",
  PRIVATE_PARTS: "Privatieve delen",
  EXTRAORDINARY: "Buitengewoon",
  RESERVE: "Reservekapitaal",
  WORKING: "Werkkapitaal",
};

const componentLabelsNL: Record<string, string> = {
  WORKING_CAPITAL: "Bedrag werkkapitaal",
  RESERVE_CAPITAL: "Bedrag reservekapitaal",
  SELLER_ARREARS: "Achterstallen verkoper",
  RESERVE_CAPITAL_CALLS: "Oproepen reservekapitaal",
  PENDING_LITIGATION: "Lopende geschillen mede-eigendom",
  AGM_MINUTES_3Y: "Notulen algemene vergadering · vorige 3 jaar",
  PERIODIC_CHARGES_2Y: "Periodieke lasten · vorige 2 jaar",
  LATEST_APPROVED_BALANCE_SHEET: "Kopie van de laatst goedgekeurde balans",
};
