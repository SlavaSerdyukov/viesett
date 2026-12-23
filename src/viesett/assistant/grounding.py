"""Closed local labels. Exact amounts, parcel keys and dates stay on the server."""

import re
from datetime import date

from viesett.document_intelligence.information import LABELS
from viesett.domain.intelligence import ExtractedField

Copy = tuple[str, str]
MONEY: dict[str, Copy] = {
    "co.working_capital": ("Working capital", "Werkkapitaal"),
    "co.reserve_capital": ("Reserve capital", "Reservekapitaal"),
    "co.seller_arrears": ("Seller arrears", "Achterstallen verkoper"),
    "co.budget": ("Approved budget", "Goedgekeurd budget"),
    "co.estimated_budget": ("Estimate", "Raming"),
    "co.ordinary_charges": ("Reported ordinary charges", "Vermelde gewone lasten"),
    "co.extraordinary_charges": ("Reported extraordinary charges", "Vermelde buitengewone lasten"),
}
SCOPES: dict[str, Copy] = {
    "BUILDING": ("building", "gebouw"),
    "LOT": ("lot", "kavel"),
    "UNSPECIFIED": ("scope unspecified", "bereik onbekend"),
}
DATES: dict[str, Copy] = {
    "information.request_date": ("Request date", "Datum opvraging"),
    "soil.issue_date": ("Certificate date", "Datum attest"),
    "co.document_date": ("Document date", "Documentdatum"),
    "co.as_of": ("Reporting date", "Rapportdatum"),
    "co.meeting_date": ("Meeting date", "Vergaderdatum"),
}
STATEMENTS: dict[str, dict[str, Copy]] = {
    "information.report_type": LABELS,
    "soil.gir_recorded": {
        "True": (
            "Recorded in the Grondeninformatieregister (GIR).",
            "Opgenomen in het Grondeninformatieregister (GIR).",
        ),
        "False": (
            "No GIR entry reported. This does not establish clean soil.",
            "Geen GIR-vermelding. Dit bewijst geen schone bodem.",
        ),
    },
    "soil.conclusion_status": {
        "NO_INFORMATION": (
            "No soil quality information available.",
            "Geen informatie over de bodemkwaliteit beschikbaar.",
        ),
        "CONTAMINATION_REPORTED": (
            "The document reports soil contamination.",
            "Het attest meldt bodemverontreiniging.",
        ),
        "NO_ADVERSE_REPORTED": (
            "No indication of contamination reported for the stated scope.",
            "Geen aanwijzingen voor verontreiniging gemeld voor dit bereik.",
        ),
        "QUALIFIED": (
            "The document gives no conclusive clearance.",
            "Het attest biedt geen uitsluitsel over verontreiniging.",
        ),
    },
    "soil.investigation_status": {
        "INVESTIGATED": ("A soil investigation is documented.", "Een bodemonderzoek is vermeld."),
        "NO_REPORT_AVAILABLE": (
            "No investigation report available according to this copy.",
            "Volgens dit document is geen onderzoeksverslag beschikbaar.",
        ),
    },
    "soil.restriction": {
        "RESTRICTIONS_REPORTED": (
            "The report mentions use restrictions.",
            "Het verslag vermeldt gebruiksbeperkingen.",
        )
    },
    "soil.inventory_information": {
        "NO_DATA": (
            "No municipal inventory data reported.",
            "Geen gegevens uit de gemeentelijke inventaris gemeld.",
        )
    },
    "soil.follow_up": {
        "FURTHER_MEASURES": (
            "The document states that further measures are needed.",
            "Het document vermeldt dat verdere maatregelen nodig zijn.",
        ),
        "NO_FURTHER_MEASURES_STATED": (
            "The document states no further measures are needed for its scope.",
            "Voor het aangegeven bereik vermeldt het document geen verdere maatregelen.",
        ),
    },
    "soil.scope": {
        "PARTIAL_PARCEL": (
            "Only part of a parcel is covered.",
            "Enkel een deel van het perceel is gedekt.",
        ),
        "WHOLE_PARCEL": (
            "The stated scope is the full parcel.",
            "Het vermelde bereik is het volledige perceel.",
        ),
    },
    "co.litigation_none": {
        "True": ("No pending proceedings declared.", "Geen lopende procedures gemeld.")
    },
    "co.litigation_status": {
        "PENDING": ("A pending dispute is reported.", "Een hangend geschil is gemeld."),
        "CLOSED": ("A closed dispute is reported.", "Een afgesloten geschil is gemeld."),
    },
    "co.arrears_none": {
        "True": ("No seller arrears declared.", "Geen achterstallen van de verkoper gemeld.")
    },
    "co.approved_works_none": {
        "True": (
            "The statement lists no approved works.",
            "De verklaring vermeldt geen goedgekeurde werken.",
        )
    },
}
WORKS = {
    "co.category",
    "co.budget",
    "co.estimated_budget",
    "co.decision_status",
    "co.approved_works_none",
    "co.meeting_date",
}


def local_claim(key: str, field: ExtractedField) -> Copy | None:
    copy = _observation(key, field)
    if not (item := re.fullmatch(r"work_(\d{1,3})", field.group)):
        return copy
    if key == "co.decision_status":
        copy = {
            "APPROVED": ("approved", "goedgekeurd"),
            "PROPOSED": ("proposed", "voorgesteld"),
            "REJECTED": ("rejected", "verworpen"),
            "POSTPONED": ("postponed", "uitgesteld"),
            "INFORMATION_ONLY": ("information only", "enkel informatie"),
        }.get(str(field.value))
    if not copy:
        return None
    return f"Agenda item {item[1]} · {copy[0]}", f"Agendapunt {item[1]} · {copy[1]}"


def _observation(key: str, field: ExtractedField) -> Copy | None:
    value = str(field.value)
    if (
        key in MONEY
        and field.value_kind == "money"
        and field.currency
        and re.fullmatch(r"-?\d{1,12}\.\d{2}", value)
    ):
        scope = SCOPES.get(field.context or "UNSPECIFIED", SCOPES["UNSPECIFIED"])
        amount = f"{field.currency} {value}"
        when = f" · {field.effective_date}" if field.effective_date else ""
        en, nl = MONEY[key]
        return f"{en} ({scope[0]}{when}): {amount}", f"{nl} ({scope[1]}{when}): {amount}"
    if key in DATES and field.value_kind == "date":
        try:
            date.fromisoformat(value)
        except ValueError:
            return None
        return DATES[key][0] + ": " + value, DATES[key][1] + ": " + value
    if key in {"soil.parcel.capakey", "information.parcel.capakey"} and re.fullmatch(
        r"[0-9]{5}[A-Z][0-9]{4}/[0-9]{2}[A-Z_0][0-9]{3}", value
    ):
        return "Printed parcel key: " + value, "Vermelde perceelsleutel: " + value
    if key == "co.category" and value in {
        "ROOF",
        "FACADE",
        "LIFT",
        "HEATING",
        "INSULATION",
        "WINDOWS",
        "STRUCTURAL",
        "ELECTRICAL_COMMON",
        "FIRE_SAFETY",
    }:
        return "Work mentioned: " + value, "Vermelde werken: " + value
    return STATEMENTS.get(key, {}).get(value)
