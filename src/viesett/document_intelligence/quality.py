"""Extraction coverage profiles. These do not change document or rule authority."""

import re
from collections.abc import Set

from viesett.domain.intelligence import (
    UNREADABLE_PAGE_STATES,
    AnalysisKind,
    AssociationStatus,
    ExtractionQuality,
    ExtractionStatus,
    PageText,
)

# Identity may be demonstrated by a complete parcel key where that family supports it.
PROFILES: dict[AnalysisKind, tuple[tuple[str, str], ...]] = {
    AnalysisKind.ELECTRICAL_INSPECTION: (
        ("document.electrical.address", "Installation address"),
        ("document.electrical.inspection_date", "Inspection date"),
        ("document.electrical.inspection_type", "Inspection type"),
        ("document.electrical.conforming", "Inspection conclusion"),
    ),
    AnalysisKind.ASBESTOS_CERTIFICATE: (
        ("document.asbestos.address", "Property address"),
        ("document.asbestos.certificate_id", "Certificate number"),
        ("document.asbestos.issue_date", "Issue date"),
        ("document.asbestos.valid_until", "Validity date"),
        ("document.asbestos.conclusion", "Overall conclusion"),
        ("document.asbestos.variant", "Certificate scope"),
    ),
    AnalysisKind.EPC: (
        ("document.epc.address", "Property address"),
        ("document.epc.certificate_id", "Certificate number"),
        ("document.epc.residential", "Certificate scope"),
        ("document.epc.issue_date", "Issue date"),
        ("document.epc.label", "Energy label"),
    ),
    AnalysisKind.SOIL_CERTIFICATE: (
        ("document.soil.parcel.capakey", "Parcel identifier"),
        ("document.soil.certificate_id", "Certificate reference"),
        ("document.soil.issue_date", "Issue date"),
        ("document.soil.gir_recorded", "Soil information statement"),
        ("document.soil.risk_ground", "Risk-ground statement"),
    ),
    AnalysisKind.PROPERTY_INFORMATION: (
        ("document.information.report_type", "Request type"),
        ("document.information.parcel.capakey", "Parcel identifier"),
        ("document.information.request_date", "Request date"),
    ),
    AnalysisKind.SYNDIC_INFORMATION: (
        ("document.co.address", "Building address"),
        ("document.co.as_of", "Reporting date"),
        ("document.co.working_capital", "Working capital"),
        ("document.co.reserve_capital", "Reserve capital"),
        ("document.co.seller_arrears", "Seller arrears"),
        ("document.co.litigation_none", "Pending litigation declaration"),
        ("document.co.calls_none", "Reserve calls declaration"),
        ("document.co.minutes_coverage_start", "Minutes coverage"),
        ("document.co.charges_coverage_start", "Charges coverage"),
        ("document.co.balance_reference", "Approved balance reference"),
    ),
    AnalysisKind.FLOOD_REPORT: (
        ("document.flood.parcel.capakey", "Full parcel identifier"),
        ("document.flood.issue_date", "Report date"),
        ("document.flood.p_score", "P-score"),
        ("document.flood.g_score", "G-score"),
    ),
}

HINTS = {
    "residential": r"residenti|bestemming|certificaattype",
    "label": r"energielabel|EPC.label",
    "energy_score": r"energiescore|kwh/",
    "conclusion": r"conclusie|asbestveilig",
    "conforming": r"conform|conclusion|besluit|resultaat",
    "inspection_type": r"type|aard van",
    "inspection_date": r"datum|date du contrôle",
    "valid_until": r"geldig tot",
    "p_score": r"perceelscore|p-score",
    "g_score": r"gebouwenscore|g-score",
    "certificate_id": r"attestnummer|referentie|kenmerk|bodemattestnummer",
    "issue_date": r"datum|afgeleverd|afgifte|uitgereikt",
    "parcel.capakey": r"capakey|perceelnummer",
    "gir_recorded": r"gronden[\s-]*informatie",
    "risk_ground": r"risicogrond",
    "address": r"adres|ligging",
    "as_of": r"toestand|stand op|situatie op",
    "working_capital": r"werk[\s-]*(?:kapitaal|fonds)|fonds de roulement",
    "reserve_capital": r"reserve[\s-]*(?:kapitaal|fonds)|fonds de réserve",
    "seller_arrears": r"achterstal|arriérés|schulden verkoper",
    "calls_none": r"oproepen|appels de fonds",
    "litigation_none": r"rechtszaken|procedures|geschil|litige",
    "minutes_coverage_start": r"notulen|dekking gewone",
    "charges_coverage_start": r"afrekeningen|décomptes",
    "balance_reference": r"balans|bilan",
    "request_date": r"datum (?:opzoeking|opvraging|aanvraag|bevraging)",
}


def field_coverage(pages: PageText, kind: AnalysisKind, keys: Set[str]) -> dict[str, str] | None:
    if kind not in PROFILES:
        return None
    result = {key: "EXTRACTED" for key in keys}
    text = "\n".join(p.text for p in pages.pages)
    incomplete = any(p.state in UNREADABLE_PAGE_STATES for p in pages.pages)
    for key, _ in PROFILES[kind]:
        marker = HINTS.get(key.split(".", 2)[2])
        if key not in result:
            result[key] = (
                "UNRELIABLE"
                if incomplete or (marker and re.search(marker, text, re.I))
                else "NOT_OBSERVED"
            )
    if kind == AnalysisKind.PROPERTY_INFORMATION:
        result["document.information.map_verdict"] = "UNSUPPORTED"
    if kind == AnalysisKind.SYNDIC_INFORMATION and "document.co.arrears_none" in keys:
        # A labelled negative declaration is usable without a printed euro amount.
        if "document.co.seller_arrears" not in keys:
            result["document.co.seller_arrears"] = "NOT_OBSERVED"
    if kind == AnalysisKind.SYNDIC_INFORMATION and re.search(r"(?i)\bgrootboek\b", text):
        result["document.co.ledger_reconciliation"] = "UNSUPPORTED"
    return result


def assess_quality(
    kind: AnalysisKind,
    status: ExtractionStatus,
    keys: Set[str],
    association: AssociationStatus,
    co_status: str | None = None,
    *,
    unreadable_pages: int = 0,
) -> tuple[ExtractionQuality | None, list[str]]:
    if status == ExtractionStatus.OCR_REQUIRED:
        return ExtractionQuality.OCR_REQUIRED, []
    if status == ExtractionStatus.FAILED:
        return ExtractionQuality.FAILED, []
    if status != ExtractionStatus.READY:
        return None, []
    if kind == AnalysisKind.UNKNOWN or co_status == "UNSUPPORTED_LAYOUT":
        return ExtractionQuality.UNSUPPORTED, []
    profile = PROFILES.get(kind, ())
    missing = [label for key, label in profile if key not in keys]
    if (
        kind == AnalysisKind.SYNDIC_INFORMATION
        and "document.co.arrears_none" in keys
        and "Seller arrears" in missing
    ):
        missing.remove("Seller arrears")
    count = len(profile) - len(missing)
    if kind == AnalysisKind.EPC and "document.epc.label" not in keys:
        if "document.epc.energy_score" in keys:
            count += 1
        else:
            missing.append("Energy score")
    if kind == AnalysisKind.SOIL_CERTIFICATE and keys.isdisjoint(
        {
            "document.soil.gir_recorded",
            "document.soil.risk_ground",
            "document.soil.conclusion_status",
            "document.soil.investigation_status",
            "document.soil.follow_up",
        }
    ):
        return ExtractionQuality.MINIMAL, missing
    if (
        (profile and count < 2 and kind != AnalysisKind.SYNDIC_INFORMATION)
        or not keys
        or co_status == "UNPARSEABLE"
    ):
        return ExtractionQuality.MINIMAL, missing
    if (
        missing
        or association != AssociationStatus.MATCHED
        or co_status == "PARTIALLY_PARSED"
        or unreadable_pages
        or kind == AnalysisKind.PROPERTY_INFORMATION
        or any(key.endswith(".conflict") for key in keys)
    ):
        return ExtractionQuality.PARTIAL, missing
    return ExtractionQuality.COMPLETE, []
