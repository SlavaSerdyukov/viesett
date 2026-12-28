"""Conservative labeled fields and explicit statements, never a general PDF interpreter."""

import re
import unicodedata
from datetime import datetime

from viesett.document_intelligence import information
from viesett.document_intelligence.epc_layout import MONTHS, residential_layout
from viesett.document_intelligence.layouts import (
    asbestos_cover,
    electrical_layout,
    is_waterinfo_report,
    qualified_result,
    report_fields,
    report_source,
)
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.soil import soil_layout
from viesett.domain.coownership import CO_KINDS
from viesett.domain.intelligence import (
    AnalysisKind,
    AsbestosVariant,
    ExtractedField,
    PageText,
    PageTextState,
)
from viesett.domain.types import EpcLabel

VERSIONS = {
    AnalysisKind.EPC: "epc:2.2.0",
    AnalysisKind.ASBESTOS_CERTIFICATE: "asbestos:2.1.0",
    AnalysisKind.ELECTRICAL_INSPECTION: "electrical:2.2.0",
    AnalysisKind.SOIL_CERTIFICATE: "soil:2.1.0",
    AnalysisKind.PROPERTY_INFORMATION: information.VERSION,
    AnalysisKind.FLOOD_REPORT: "waterinfo-report:1.2.0",
    AnalysisKind.UNKNOWN: "unknown:1.0.0",
}

VERSIONS.update({kind: "co-ownership:1.1.0" for kind in CO_KINDS})
VERSIONS[AnalysisKind.SYNDIC_INFORMATION] = "syndic:2.1.0"
CAPAKEY = r"\b[0-9]{5}[A-Z][0-9]{4}[/\-][0-9]{2}[A-Z_0][0-9]{3}\b"
DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{1,2}[ \t]+[a-zéû]{3,10}[ \t]+\d{4})"
FR_MONTHS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
)
MONTH_NUMBER = {m: n for names in (MONTHS, FR_MONTHS) for n, m in enumerate(names, 1)}


def parse_date(value: str) -> str | None:
    parts = unicodedata.normalize("NFC", value).casefold().split()
    if (
        len(parts) == 3
        and parts[1] in MONTH_NUMBER
        and re.fullmatch(r"\d{1,2}", parts[0])
        and re.fullmatch(r"\d{4}", parts[2])
    ):
        try:
            return datetime(int(parts[2]), MONTH_NUMBER[parts[1]], int(parts[0])).date().isoformat()
        except ValueError:
            return None
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def extract_fields(pages: PageText, kind: AnalysisKind) -> list[ExtractedField]:
    if kind == AnalysisKind.PROPERTY_INFORMATION:
        return information.extract_information(pages, CAPAKEY, parse_date)
    if kind in {
        AnalysisKind.SOIL_CERTIFICATE,
        AnalysisKind.SYNDIC_INFORMATION,
    } and information.identify(pages):
        return []
    if kind in CO_KINDS:
        from viesett.coownership.extraction import extract_co

        return extract_co(pages, kind)[0]
    if kind == AnalysisKind.UNKNOWN:
        return []
    if kind == AnalysisKind.FLOOD_REPORT and not is_waterinfo_report(pages):
        return []
    prefix = {
        AnalysisKind.EPC: "epc",
        AnalysisKind.ASBESTOS_CERTIFICATE: "asbestos",
        AnalysisKind.ELECTRICAL_INSPECTION: "electrical",
        AnalysisKind.SOIL_CERTIFICATE: "soil",
        AnalysisKind.FLOOD_REPORT: "flood",
    }[kind]
    fields: list[ExtractedField] = []

    def add(
        key: str,
        value: str | int | float | bool,
        page: int,
        start: int,
        end: int,
        value_kind: str = "text",
    ) -> None:
        fields.append(
            ExtractedField.model_validate(
                {
                    "key": f"document.{prefix}.{key}",
                    "value": value,
                    "value_kind": value_kind,
                    "page": page,
                    "start": start,
                    "end": end,
                    "parser_version": VERSIONS[kind],
                }
            )
        )

    # Require explicit field labels; an issuer's unlabeled contact address is not
    # the inspected property's address. Next-line values are supported.
    labels: dict[str, str] = {
        "address": r"(?:adres(?: van (?:het gebouw|de woning|de installatie))?|ligging)",
        "certificate_id": (
            "(?:certificaatnummer|attestnummer|unieke code|referentie|verslagnummer)"
        ),
        "box_number": r"(?:busnummer|bus|eenheid)",
    }
    if kind == AnalysisKind.ELECTRICAL_INSPECTION:
        labels.update(
            {
                "inspection_body": (
                    r"(?:controleorganisme|keuringsorganisme|organisme agréé|organisme de contrôle)"
                ),
                "inspection_type": (
                    "(?:type (?:controle|keuring|de contrôle)|"
                    "aard van (?:het onderzoek|de keuring))"
                ),
            }
        )
        labels["certificate_id"] = (
            r"(?:certificaatnummer|attestnummer|unieke code|verslagnummer|n° de rapport)"
        )
    if kind == AnalysisKind.SOIL_CERTIFICATE:
        labels.update(
            {
                "cadastral_division": r"(?:kadastrale afdeling|afdeling)",
                "section": r"sectie",
                "parcel_number": r"perceelnummer",
                "soil_quality_statement": r"(?:bodemkwaliteit|conclusie bodemkwaliteit)",
                "advice": r"(?:advies|voorwaarde)",
            }
        )
    date_labels = {
        "issue_date": (
            "(?:datum (?:van opmaak|attest|certificaat)|opgemaakt op|afgeleverd op|uitgiftedatum)"
        ),
        "valid_until": r"(?:geldig tot(?: en met)?|geldigheidsdatum)",
    }
    if kind == AnalysisKind.ELECTRICAL_INSPECTION:
        date_labels["inspection_date"] = (
            r"(?:inspectiedatum|keuringsdatum|datum (?:controle|onderzoek)|date du contrôle)"
        )
    if kind == AnalysisKind.SOIL_CERTIFICATE:
        date_labels["issue_date"] = r"(?:datum(?: bodemattest)?|afgeleverd op|uitgiftedatum)"
    if kind == AnalysisKind.ASBESTOS_CERTIFICATE:
        date_labels["issue_date"] = r"(?:" + date_labels["issue_date"] + r"|uitgegeven op)"
    if kind == AnalysisKind.FLOOD_REPORT:
        report_source(pages, add)
    elif kind == AnalysisKind.EPC:
        residential_layout(pages, add, parse_date)
        front = pages.pages[0] if pages.pages else None
        if (
            front
            and front.number == 1
            and front.state == PageTextState.OCR_TEXT
            and front.scale_label
            and front.text.endswith("\n" + front.scale_label)
            and any(f.key == "document.epc.residential" for f in fields)
            and any(f.key == "document.epc.energy_score" and f.page == 1 for f in fields)
        ):
            end = len(front.text)
            add("label", front.scale_label.value, 1, end - len(front.scale_label), end, "epc_label")
            fields[-1].section = "Energielabel · selected scale marker"
    for page in pages.pages:
        if kind == AnalysisKind.FLOOD_REPORT:
            report_fields(page, add, parse_date)
            continue
        text = page.text
        for key, label in labels.items():
            for m in re.finditer(
                r"(?im)^[ \t]*" + label + r"[ \t]*:[ \t]*(?:\n[ \t]*)?([^:\n]{1,300})$", text
            ):
                value = m.group(1).strip()
                # Some issuers use segmented alphabetic references. A bare word
                # or a wrapped heading below an empty reference is insufficient.
                if key == "certificate_id" and not re.fullmatch(
                    r"(?=.*\d)[\w./ -]{2,90}|(?:[A-Z]{2,16}-){2,4}[A-Z]{2,16}", value
                ):
                    continue
                if value:
                    add(key, value, page.number, m.start(1), m.end(1))
        for key, label in date_labels.items():
            for m in re.finditer(r"(?im)^\s*" + label + r"\s*:?\s*(" + DATE + r")\s*$", text):
                value = parse_date(m.group(1))
                if value:
                    add(key, value, page.number, m.start(1), m.end(1), "date")
                elif key == "valid_until":
                    add("conflict", key, page.number, m.start(1), m.end(1))
        if kind == AnalysisKind.EPC:
            for m in re.finditer(
                r"(?im)^[ \t]*(?:EPC[ -]label|energie-?\s*label|label)[ \t]*:?[ \t]*"
                r"(?:\n[ \t]*)?(A\+|[A-F])[ \t]*$",
                text,
            ):
                if re.match(r"(?i)\s*\n[ \t]*(?:A\+|[A-F])(?:[ \t]|\n|$)", text[m.end() :]):
                    continue
                add(
                    "label",
                    EpcLabel(m.group(1).upper()).value,
                    page.number,
                    m.start(1),
                    m.end(1),
                    "epc_label",
                )
            for m in re.finditer(
                (
                    r"(?im)^\s*(?:energiescore|energieverbruik)\s*:?\s*"
                    r"(-?(?:\d{1,4}|\d[ \xa0]\d{3}|\d[.]\d{3}(?=,))"
                    r"(?:[.,]\d{1,2})?)\s*(kWh\s*/\s*\(?m[²2]"
                    r"(?:[.\s/]*jaar|\s+per jaar)?)\)?\s*$"
                ),
                text,
            ):
                number = "".join(m[1].split())
                score = float(
                    number.replace(".", "").replace(",", ".") if "," in number else number
                )
                if -1000 <= score <= 3000:
                    add("energy_score", score, page.number, m.start(1), m.end(1), "decimal")
                    if "jaar" in m[2].casefold():
                        add(
                            "energy_score_unit",
                            "kWh/(m² year)",
                            page.number,
                            m.start(2),
                            m.end(2),
                            "text",
                        )
            for m in re.finditer(
                (
                    "(?im)^\\s*(?:certificaattype|bestemming)\\s*:\\s*(residentieel|"
                    "niet-residentieel|woning|appartement)\\s*$|\\bEPC Residentieel\\b"
                ),
                text,
            ):
                value = m.group(1).lower() if m.group(1) else "residentieel"
                add(
                    "residential",
                    value != "niet-residentieel",
                    page.number,
                    m.start(),
                    m.end(),
                    "boolean",
                )
        elif kind == AnalysisKind.ASBESTOS_CERTIFICATE:
            asbestos_cover(page, add)
            for m in re.finditer(
                (
                    "(?im)^\\s*(?:eindconclusie|conclusie|asbestveiligheid)\\s*:?\\s"
                    "*(niet[- ]asbestveilig|asbestveilig)\\s*$"
                ),
                text,
            ):
                add(
                    "asbestos_safe",
                    not m.group(1).lower().startswith("niet"),
                    page.number,
                    m.start(1),
                    m.end(1),
                    "boolean",
                )
                add("conclusion", m.group(1), page.number, m.start(1), m.end(1))
            for m in re.finditer(
                (
                    "(?im)^\\s*(?:aantal (?:asbestmaterialen|asbesthoudende "
                    "materialen)|asbestmaterialen)\\s*:\\s*(\\d{1,4})\\s*$"
                ),
                text,
            ):
                add("material_count", int(m.group(1)), page.number, m.start(1), m.end(1), "integer")
            variants = {
                "privatieve delen": AsbestosVariant.PRIVATE_UNIT,
                "privatief deel": AsbestosVariant.PRIVATE_UNIT,
                "gemene delen": AsbestosVariant.COMMON_PARTS,
                "gemeenschappelijke delen": AsbestosVariant.COMMON_PARTS,
                "gemeenschappelijk gebruikte delen": AsbestosVariant.COMMONLY_USED_PARTS,
            }
            for m in re.finditer(
                (
                    "(?im)^\\s*(?:onderwerp|toepassingsgebied)\\s*:\\s*(privatieve "
                    "delen|privatief deel|gemene delen|gemeenschappelijke delen|"
                    "gemeenschappelijk gebruikte "
                    "delen)\\s*$"
                ),
                text,
            ):
                add(
                    "variant", variants[m.group(1).lower()].value, page.number, m.start(1), m.end(1)
                )
            for m in re.finditer(
                r"(?im)^\s*(verwijderen|beheren|dringend verwijderen)\s*:\s*([^\n]{1,300})$", text
            ):
                add("action", m.group(0).strip(), page.number, m.start(), m.end())
            for key, label in (("recommendation", "aanbeveling"), ("action", "verplichte actie")):
                for m in re.finditer(
                    r"(?im)^[ \t]*" + label + r"[ \t]*:[ \t]*([^\n]{1,300})$", text
                ):
                    add(key, m[1].strip(), page.number, m.start(1), m.end(1))
        elif kind == AnalysisKind.ELECTRICAL_INSPECTION:
            if page.state not in {PageTextState.NATIVE_TEXT, PageTextState.OCR_TEXT}:
                continue
            electrical_layout(page, add, parse_date)
            for m in re.finditer(
                (
                    r"(?im)^\s*(?:besluit|conclusie|resultaat|conclusion)\s*:\s*"
                    r"(niet[- ]conform|conform|voldoet niet|voldoet|(?:non[ -])?conforme)"
                    r"[ \t]*\.?[ \t]*$"
                ),
                text,
            ):
                if qualified_result(text[m.end() :]):
                    continue
                add(
                    "conforming",
                    m.group(1).lower() in {"conform", "conforme", "voldoet"},
                    page.number,
                    m.start(1),
                    m.end(1),
                    "boolean",
                )
                add("conclusion", m.group(1), page.number, m.start(1), m.end(1))
            for key, label in {
                "violation": "(?:inbreuk|infraction)",
                "follow_up": "(?:opvolging|suivi)",
            }.items():
                for m in re.finditer(
                    r"(?im)^\s*" + label + r"(?:\s+\d+)?\s*:\s*([^\n]{1,300})$", text
                ):
                    add(key, m.group(1).strip(), page.number, m.start(1), m.end(1))
        elif kind == AnalysisKind.SOIL_CERTIFICATE:
            for m in re.finditer(
                r"(?im)^[ \t]*(?:(?:capakey|perceelnummer|perceelsleutel)[ \t]*:?[ \t]*)?("
                + CAPAKEY
                + r")[ \t]*$",
                text,
            ):
                add(
                    "parcel.capakey",
                    m[1].upper().replace("-", "/"),
                    page.number,
                    m.start(1),
                    m.end(1),
                )
            soil_layout(page, add, parse_date, DATE)
    if kind == AnalysisKind.ELECTRICAL_INSPECTION:
        # A packet covering several installations cannot supply a single verdict.
        ambiguous = any(
            re.search(
                r"(?im)^\s*(?:(?:elektrische )?installatie|installation(?: électrique)?)"
                r"[ \t]+(?:n(?:°|r\.?)?[ \t]*)?(?:\d+|[a-z])\b|"
                r"^[ \t]*(?:aantal installaties|nombre d['’]installations)\s*:\s*(?!1\b)\d+",
                page.text,
            )
            for page in pages.pages
        ) or any(
            len({f.value for f in fields if f.key == "document.electrical." + key}) > 1
            for key in ("address", "box_number", "certificate_id", "inspection_date")
        )
        if ambiguous:
            fields = [f for f in fields if not f.key.endswith((".conforming", ".conclusion"))]
    # Conflicting singleton values are absent, never first-match-wins. Repeated
    # parcels/actions remain separate. Bounded fields cannot retain full pages.
    multi = {
        "document.soil.parcel.capakey",
        "document.soil.parcel_number",
        "document.soil.section",
        "document.soil.cadastral_division",
        "document.soil.investigation_reference",
        "document.soil.advice",
        "document.electrical.violation",
        "document.electrical.follow_up",
        "document.asbestos.action",
        "document.asbestos.recommendation",
        "document.asbestos.asbestos_safe",
        "document.asbestos.conclusion",
        "document.flood.parcel.capakey",
        "document.flood.parcel.division_code",
        "document.flood.parcel_section_number",
        "document.flood.address",
    }
    result: list[ExtractedField] = []
    for key in dict.fromkeys(f.key for f in fields):
        group = [f for f in fields if f.key == key]
        values = {str(f.value) for f in group}
        if key in multi:
            result.extend({str(f.value): f for f in group}.values())
        elif len(values) == 1:
            result.append(group[0])
        elif key.endswith((".address", ".box_number")):
            # Retain all contradictory identifiers for association, never just one.
            result.extend(group)
        elif key.startswith(
            ("document.epc.", "document.electrical.", "document.asbestos.")
        ) or key in {
            "document.soil.conclusion_status",
            "document.soil.risk_ground",
            "document.soil.scope",
            "document.soil.gir_recorded",
            "document.soil.issue_date",
            "document.soil.certificate_id",
            "document.soil.investigation_status",
            "document.soil.follow_up",
        }:
            # A contradiction is a limitation of the packet, never a preferred verdict.
            result.extend(
                f.model_copy(
                    update={
                        "key": f"document.{prefix}.conflict",
                        "value_kind": "text",
                        "value": key.rsplit(".", 1)[-1],
                    }
                )
                for f in group
            )
    if len(result) > 300:
        raise ExtractionFailure("structured_field_limit")
    return result
