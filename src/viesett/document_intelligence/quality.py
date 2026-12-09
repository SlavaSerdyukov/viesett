"""Extraction coverage profiles. These do not change document or rule authority."""

from collections.abc import Set

from viesett.domain.intelligence import (
    AnalysisKind,
    AssociationStatus,
    ExtractionQuality,
    ExtractionStatus,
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
    ),
    AnalysisKind.EPC: (
        ("document.epc.address", "Property address"),
        ("document.epc.issue_date", "Issue date"),
        ("document.epc.label", "Energy label"),
    ),
    AnalysisKind.SOIL_CERTIFICATE: (
        ("document.soil.parcel.capakey", "Parcel identifier"),
        ("document.soil.issue_date", "Issue date"),
        ("document.soil.gir_recorded", "Soil information statement"),
    ),
    AnalysisKind.FLOOD_REPORT: (
        ("document.flood.parcel.capakey", "Full parcel identifier"),
        ("document.flood.issue_date", "Report date"),
        ("document.flood.p_score", "P-score"),
        ("document.flood.g_score", "G-score"),
    ),
}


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
    count = len(profile) - len(missing)
    if kind == AnalysisKind.EPC and "document.epc.label" not in keys:
        if "document.epc.energy_score" in keys:
            count += 1
        else:
            missing.append("Energy score")
    if (profile and count < 2) or not keys or co_status == "UNPARSEABLE":
        return ExtractionQuality.MINIMAL, missing
    if (
        missing
        or association != AssociationStatus.MATCHED
        or co_status == "PARTIALLY_PARSED"
        or unreadable_pages
    ):
        return ExtractionQuality.PARTIAL, missing
    return ExtractionQuality.COMPLETE, []
