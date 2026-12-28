"""Buyer-facing wording for normalized document and finding states."""

from typing import Literal

from viesett.domain.intelligence import Association
from viesett.domain.product import DocumentSummaryResponse
from viesett.domain.schemas import FindingOut

NAMES = {
    "EPC": "Energy performance certificate (EPC)",
    "ASBESTOS_CERTIFICATE": "Asbestos certificate",
    "ELECTRICAL_INSPECTION": "Electrical inspection report",
    "SOIL_CERTIFICATE": "Soil certificate (bodemattest)",
    "FLOOD_REPORT": "Waterinfo flood report",
    "PROPERTY_INFORMATION": "Property information extract",
    "SYNDIC_INFORMATION": "Syndic information package",
    "AGM_MINUTES": "Annual general meeting minutes",
    "EXTRAORDINARY_AGM_MINUTES": "Extraordinary general meeting minutes",
    "UNKNOWN": "Unidentified document",
    "OTHER": "Unidentified document",
}


def document_name(kind: str) -> str:
    return NAMES.get(kind, kind.replace("_", " ").capitalize())


def association_note(kind: str, association: Association) -> str:
    if association.status == "MISMATCH":
        return "The address, unit or parcel in the report differs from the selected property."
    if "ambiguous_cadastral_reference" in association.signals:
        return "The report contains ambiguous cadastral references. Confirm the full parcel key."
    if "section_number_only" in association.signals:
        return (
            "The section and parcel number agree. The cadastral division code is unconfirmed. "
            "Check the full parcel key for the P-score and the building for the G-score."
        )
    if association.status == "POSSIBLE_MATCH":
        return "Some details match. The exact address or private unit still needs confirmation."
    if kind == "FLOOD_REPORT":
        scores = (
            "The P-score refers to the reported parcel. "
            "The G-score refers to the reported building."
        )
        if association.matched_parcels:
            if "partial_parcel_coverage" in association.signals:
                return (
                    "Only part of the parcel list is covered. Confirm the building separately. "
                    + scores
                )
            return f"The parcel is matched. Confirm which building the report covers. {scores}"
        if association.status == "MATCHED":
            return f"The address matches. Confirm the report’s parcel and building scope. {scores}"
        return f"Parcel association could not be confirmed from the identifiers supplied. {scores}"
    if association.status == "MATCHED":
        return "The explicit address or parcel identifiers match the selected property."
    return "The supplied details could not confirm the selected address, unit or parcel."


def document_action(kind: str, status: str, missing: list[str], association: str) -> str | None:
    if status == "PROCESSING_FAILED":
        return "Try reading the document again."
    if status in {
        "QUEUED",
        "READING",
        "OCR_READING",
        "RETRY_SCHEDULED",
        "PENDING",
        "SAFETY_REVIEW",
    }:
        return None
    if status == "NOT_ANALYZED":
        return "Run document analysis to check what the PDF contains."
    if status in {"FAILED", "OCR_REQUIRED"}:
        return "Supply a readable copy if the current file cannot be read."
    if kind == "FLOOD_REPORT" and association != "MATCHED":
        return "Ask for a report that identifies the full parcel key and the relevant building."
    if missing:
        return (
            f"Check these fields in the original or ask for a clearer copy: {', '.join(missing)}."
        )
    if association != "MATCHED":
        return "Check which property or unit the document covers."
    return None


def finding_category(
    finding: FindingOut,
) -> Literal[
    "DOCUMENTED_ISSUE", "MISSING_INFORMATION", "NEEDS_CONFIRMATION", "CONFLICTING_INFORMATION"
]:
    observation = finding.provenance.observation
    if finding.provenance.conflicting_sources or "CONSISTENCY" in finding.code:
        return "CONFLICTING_INFORMATION"
    if observation and observation.currentness in {"CURRENT_AS_PRINTED", "VALIDITY_UNVERIFIED"}:
        return "DOCUMENTED_ISSUE"
    if finding.severity == "BLOCKING_DATA_GAP" or finding.code == "FL_SOIL_PARCEL_COVERAGE":
        return "MISSING_INFORMATION"
    if finding.code in {"FL_SOIL_RISK_GROUND", "CO_PENDING_LITIGATION"}:
        return "DOCUMENTED_ISSUE"
    return "NEEDS_CONFIRMATION"


def finding_text(finding: FindingOut, document: DocumentSummaryResponse | None) -> tuple[str, str]:
    if finding.code == "DOCUMENT_PROPERTY_ASSOCIATION" and document:
        wording = {
            "MISMATCH": "may relate to a different property",
            "POSSIBLE_MATCH": "needs a property or unit check",
        }.get(document.association, "could not be matched to the property")
        return f"{document.display_name} {wording}", document.association_note or finding.summary
    return finding.summary, finding.details or "Review the available source information."
