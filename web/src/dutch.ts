import { ruleCopy } from "./rule-copy";
import type { DossierSnapshotResponse as Dossier } from "./contracts";

const names: Record<string, string> = {
  "Energy performance certificate (EPC)": "Energieprestatiecertificaat (EPC)",
  "Asbestos certificate": "Asbestattest",
  "Electrical inspection report": "Verslag elektrische keuring",
  "Soil certificate (bodemattest)": "Bodemattest",
  "Waterinfo flood report": "Overstromingsrapport van Waterinfo",
  "Property information extract": "Vastgoedinlichtingen",
  "Syndic information package": "Informatie van de syndicus",
  "Annual general meeting minutes": "Notulen gewone algemene vergadering",
  "Extraordinary general meeting minutes":
    "Notulen buitengewone algemene vergadering",
  "Unidentified document": "Onbekend document",
  "Basis deed": "Basisakte",
  "Co ownership regulations": "Reglement van mede-eigendom",
  "Internal rules": "Reglement van interne orde",
  "Periodic charge statement": "Periodieke afrekening",
  "Balance sheet": "Balans",
  "Capital call": "Kapitaaloproep",
  "Reserve fund statement": "Overzicht reservekapitaal",
  "Other co ownership document": "Ander document over mede-eigendom",
  "Official Flemish Address Register": "Vlaams Adressenregister",
  "Heritage inventory — Onroerend Erfgoed": "Inventaris — Onroerend Erfgoed",
  "Waterinfo — Flood information": "Waterinfo — Overstromingsinformatie",
  "Vlaanderen / VEKA — Renovation obligation":
    "Vlaanderen / VEKA — Renovatieverplichting",
  "OVAM — Asbestos certificate": "OVAM — Asbestattest",
  "OVAM — Asbestos certificate conclusion": "OVAM — Besluit asbestattest",
  "OVAM — Common-parts certificate": "OVAM — Attest gemeenschappelijke delen",
  "OVAM — Certificate validity": "OVAM — Geldigheid attest",
  "OVAM — Soil certificate": "OVAM — Bodemattest",
  "FOD Economie / AREI — Electrical inspection":
    "FOD Economie / AREI — Elektrische keuring",
  "Belgian Civil Code — Book 3": "Belgisch Burgerlijk Wetboek — Boek 3",
  "Address comparison reference — official address data":
    "Adresvergelijking — officiële adresgegevens",
  "Heritage reuse conditions":
    "Voorwaarden voor hergebruik van erfgoedgegevens",
};
export function dutchName(value: string) {
  const base = value.replace(/ [0-9]+$/, "");
  return Object.hasOwn(names, base)
    ? names[base] + value.slice(base.length)
    : value;
}
const wording: Record<string, string> = {
  ...ruleCopy,
  "The P-score refers to the reported parcel.":
    "De P-score betreft het vermelde perceel.",
  "The G-score refers to the reported building.":
    "De G-score betreft het vermelde gebouw.",
  Energy: "Energie",
  Soil: "Bodem",
  Asbestos: "Asbest",
  Electrical: "Elektriciteit",
  Documents: "Documenten",
  Consistency: "Samenhang",
  "Co-ownership": "Mede-eigendom",
  "Property identity": "Identificatie van het pand",
  "Private part": "Privatief deel",
  "Common parts": "Gemeenschappelijke delen",
  "Are you considering buying this property?":
    "Overweeg je om dit pand te kopen?",
  "This helps identify the EPC and soil checks to review for a purchase.":
    "Dit helpt te bepalen welke EPC- en bodemcontroles je bij een aankoop moet bekijken.",
  "Do you know the date of the signed authentic deed for this transfer?":
    "Ken je de datum van de ondertekende authentieke akte voor deze overdracht?",
  "Only this transaction date is missing for a provisional EPC E/F timeline. Confirm it against the deed or with your notary.":
    "Alleen deze datum ontbreekt voor een voorlopige EPC E/F-termijn. Controleer de akte of vraag je notaris om bevestiging.",
  "Official or matched documentary information takes precedence. A buyer answer remains unverified.":
    "Officiële of gekoppelde documentgegevens gaan voor. Een antwoord van de koper blijft onbevestigd.",
  "Review the cited evidence and confirm any outstanding details.":
    "Bekijk de vermelde bronnen en bevestig de openstaande details.",
  "Review the listed materials and recommended measures in the certificate.":
    "Bekijk de vermelde materialen en aanbevolen maatregelen in het attest.",
  "Mathematical proportional estimate, not the buyer's legally owed debt.":
    "Evenredige rekenkundige raming. Dit is geen wettelijke schuld van de koper.",
  "Notary must verify transfer timing, agreement and Article 3.94 §2 allocation.":
    "De notaris moet het tijdstip, de overeenkomst en de verdeling volgens artikel 3.94 §2 controleren.",
  "Only explicitly allocated project funding is deducted; general fund balances are not used.":
    "Alleen expliciet aan het project toegewezen middelen worden afgetrokken. Algemene fondssaldi blijven buiten beschouwing.",
  "Project funding is unverified: the estimate shows gross exposure without a deduction.":
    "Projectfinanciering is onbevestigd. De raming toont het brutobedrag zonder aftrek.",
  "Potential sensitive information detected. This PDF is isolated and excluded from analysis and the assistant.":
    "Mogelijk gevoelige informatie gevonden. Deze pdf staat apart en wordt niet onderzocht of gebruikt door de assistent.",
  "Safety checks were unavailable. This PDF remains isolated.":
    "Veiligheidscontroles waren niet beschikbaar. Deze pdf blijft apart bewaard.",
  "Some headings or pages could not be read reliably. Check the original.":
    "Sommige koppen of pagina’s waren niet goed leesbaar. Controleer het origineel.",
  "The selected type conflicts with this information extract. It cannot establish certificate or syndic coverage.":
    "Het gekozen type strookt niet met dit uittreksel. Dit bevestigt geen attest of dekking van syndicusinformatie.",
  "Soil Certificate evidence incomplete":
    "Onvolledige bewijsstukken voor het bodemattest",
  "Epc evidence incomplete": "Onvolledige bewijsstukken voor het EPC",
  "Electrical Inspection evidence incomplete":
    "Onvolledige bewijsstukken voor de elektrische keuring",
  "Asbestos Certificate evidence incomplete":
    "Onvolledige bewijsstukken voor het asbestattest",
};
const fields: Record<string, string> = {
  address: "adres",
  canonical: "officiële schrijfwijze",
  "street name": "straatnaam",
  "house number": "huisnummer",
  "postal code": "postcode",
  municipality: "gemeente",
  "municipality code": "gemeentecode",
  "building unit": "gebouweenheid",
  building: "gebouw",
  function: "functie",
  parcel: "perceel",
  heritage: "erfgoed",
  title: "titel",
  category: "categorie",
  "type label": "type",
  classification: "classificatie",
  "certificate id": "attestnummer",
  "issue date": "afgiftedatum",
  "valid until": "geldig tot",
  "printed validity": "vermelde geldigheid",
  "energy score": "energiescore",
  residential: "residentieel",
  electrical: "elektriciteit",
  "inspection body": "keuringsinstantie",
  "inspection type": "type keuring",
  "inspection date": "keuringsdatum",
  conforming: "conform",
  conclusion: "besluit",
  violation: "inbreuk",
  "follow up": "opvolging",
  co: "mede-eigendom",
  "association name": "naam vereniging",
  "enterprise number": "ondernemingsnummer",
  lot: "kavel",
  "reporting context": "verslagcontext",
  "as of": "op datum van",
  "private designation": "privatieve aanduiding",
  share: "aandeel",
  "attached lot": "bijbehorende kavel",
  "meeting date": "vergaderdatum",
  "project reference": "projectreferentie",
  "decision status": "besluitstatus",
  "reserve allocation": "toegewezen reserve",
  "funding source": "financieringsbron",
  "general share applies": "algemeen aandeel van toepassing",
  "vote result": "stemresultaat",
  "expected start": "verwachte start",
  "working capital": "werkkapitaal",
  "reserve capital": "reservekapitaal",
  "seller arrears": "achterstallen verkoper",
  "calls none": "geen oproepen",
  "litigation none": "geen geschillen",
  "minutes coverage start": "begin dekking notulen",
  "minutes coverage end": "einde dekking notulen",
  "charges coverage start": "begin dekking lasten",
  "charges coverage end": "einde dekking lasten",
  "balance reference": "balansreferentie",
  "approved date": "goedkeuringsdatum",
  "request date": "aanvraagdatum",
  "response date": "antwoorddatum",
  transaction: "overdracht",
  "qualifying transfer": "toepasselijke overdracht",
  "epc exemption": "EPC-vrijstelling",
  "ground transfer": "grondoverdracht",
  "renovation exemption": "renovatievrijstelling",
  "existing renovation obligation": "bestaande renovatieverplichting",
  "latest approved balance sheet": "laatst goedgekeurde balans",
  "agm minutes 3y": "notulen van de laatste drie jaar",
  "periodic charges 2y": "periodieke lasten van de laatste twee jaar",
  "reserve capital calls": "oproepen voor reservekapitaal",
  "pending litigation": "lopende geschillen",
  "buyer purchase intent": "aankoopintentie",
  "authentic deed date": "datum authentieke akte",
  "overall conclusion": "algemeen besluit",
  "construction year": "bouwjaar",
  asbestos: "asbest",
  "asbestos safe": "asbestveilig",
  soil: "bodem",
  flood: "overstroming",
  "report date": "rapportdatum",
  "risk ground": "risicogrond",
  "p score": "P-score",
  "g score": "G-score",
  "report type": "rapporttype",
  "certificate number": "attestnummer",
  "box number": "busnummer",
  "inspected scope": "onderzocht deel",
  roof: "dak",
  facade: "gevel",
  lift: "lift",
  heating: "verwarming",
  insulation: "isolatie",
  windows: "ramen",
  structural: "structuur",
  electrical_common: "gemeenschappelijke elektriciteit",
  fire_safety: "brandveiligheid",
  other: "overige",
};
function field(value: string) {
  const key = value.toLowerCase();
  return Object.hasOwn(fields, key) ? fields[key] : value;
}
function fragment(s: string): string | undefined {
  if (Object.hasOwn(wording, s)) return wording[s];
  const date = s.match(
    /^(Indicative deadline|Provisional deadline using an unverified buyer-provided deed date \(confirm with your notary\)): (\d{4}-\d{2}-\d{2})\.$/,
  );
  if (date)
    return (
      (date[1] === "Indicative deadline"
        ? "Indicatieve einddatum"
        : "Voorlopige termijn volgens de onbevestigde aktedatum van de koper (bevestig met je notaris)") +
      " · " +
      date[2] +
      "."
    );
  const scope = s.slice(0, -1);
  if (s.endsWith(".") && Object.hasOwn(wording, scope))
    return wording[scope] + ".";
  const work = s.match(
    /^Approved ([a-z_]+) work needs allocation\/payment review$/,
  );
  if (work && Object.hasOwn(fields, work[1]))
    return (
      "Controleer verdeling en betaling van goedgekeurde werken · " +
      field(work[1])
    );
  const missing = "Missing or incomplete ";
  if (s.startsWith(missing) && Object.hasOwn(fields, s.slice(missing.length)))
    return "Ontbrekend of onvolledig · " + field(s.slice(missing.length));
  for (const [en, nl] of Object.entries({
    "Please provide the missing property-specific co-ownership information: ":
      "Bezorg de ontbrekende gegevens over de mede-eigendom van dit pand",
    "Please clarify this documented inconsistency or provide the missing co-ownership information: ":
      "Verduidelijk de tegenstrijdigheid of bezorg de ontbrekende gegevens over de mede-eigendom",
    "Clarify with the seller: ": "Bespreek dit met de verkoper",
  }))
    if (s.startsWith(en)) return nl + " · " + dutchText(s.slice(en.length));
  for (const [en, nl] of Object.entries({
    " may relate to a different property": " betreft mogelijk een ander pand",
    " needs a property or unit check":
      " vraagt controle van het pand of de eenheid",
    " could not be matched to the property":
      " kon niet aan het pand worden gekoppeld",
  }))
    if (s.endsWith(en)) return dutchName(s.slice(0, -en.length)) + nl;
  return undefined;
}
// A change to server wording must never silently discard a new qualification.
export function dutchText(value: string): string {
  const s = value.trim();
  const whole = fragment(s);
  if (whole) return whole;
  const parts = s.split(/(?<=\.) (?=[A-Z])/).map(fragment);
  return parts.every(Boolean)
    ? parts.join(" ")
    : "Oorspronkelijke toelichting (EN) · " + value;
}
function summary(value: string) {
  const separator = value.indexOf(": ");
  if (separator > 0) {
    const key = value.slice(0, separator);
    return key.split(" · ").map(field).join(" · ") + value.slice(separator);
  }
  return dutchText(value);
}

// Display projection only. Keep the query cache, identities, quotes and raw values intact.
export function dutchDossier(d: Dossier): Dossier {
  const co = d.co_ownership;
  const citations = (sources: Dossier["findings"][number]["sources"]) =>
    sources.map((s) => ({ ...s, label: dutchName(s.label) }));
  const questions = d.questions.map((q) => ({
    ...q,
    question_text_nl: q.question_text_nl || dutchText(q.question_text),
    reason: dutchText(q.reason),
    sources: citations(q.sources),
  }));
  return {
    ...d,
    questions,
    context_questions: d.context_questions?.map((q) => ({
      ...q,
      question: dutchText(q.question),
      why_needed: dutchText(q.why_needed),
      source_preference: dutchText(q.source_preference),
    })),
    documents: d.documents.map((v) => ({
      ...v,
      display_name: dutchName(v.display_name),
      summary: v.summary.map(summary),
      association_note: v.association_note
        ? dutchText(v.association_note)
        : null,
    })),
    requirements: d.requirements.map((r) => ({
      ...r,
      reason: dutchText(r.reason),
    })),
    findings: d.findings.map((f) => ({
      ...f,
      group: dutchText(f.group),
      title: dutchText(f.title),
      explanation: dutchText(f.explanation),
      next_step:
        questions.find((q) => q.question_text === f.next_step)
          ?.question_text_nl ?? dutchText(f.next_step),
      sources: citations(f.sources),
      observation: f.observation
        ? { ...f.observation, scope: dutchText(f.observation.scope) }
        : null,
    })),
    evidence: d.evidence.map((e) => ({
      ...e,
      label: e.label.split(" · ").map(field).join(" · "),
      sources: citations(e.sources),
    })),
    co_ownership: co
      ? {
          ...co,
          article_3_94_completeness: co.article_3_94_completeness.map((c) => ({
            ...c,
            reason: dutchText(c.reason),
          })),
          financial_exposure_estimates: co.financial_exposure_estimates.map(
            (e) => ({ ...e, assumptions: e.assumptions.map(dutchText) }),
          ),
        }
      : null,
  };
}
