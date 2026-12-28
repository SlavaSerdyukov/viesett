"""Structural anchors verified against specific report families."""

import re
from collections.abc import Callable
from typing import Literal

from viesett.document_intelligence.association import address_parts
from viesett.domain.intelligence import PageText, TextPage

FLOOD_TITLE = r"(?im)^[ \t]*overstromingsrapport\s+(\d{2}[./-]\d{2}[./-]\d{4})[ \t]*$"
FLOOD_SECTION = r"(?im)^[ \t]*identificatie perceel\s+en gebouwen[ \t]*$"
FLOOD_P_LABEL = r"(?im)^[ \t]*perceelscore[ \t]*(?:\(P-score\)|of[ \t]+P-score)"
FLOOD_G_LABEL = r"(?im)^[ \t]*gebouwenscore[ \t]*(?:\(G-score\)|of[ \t]+G-score)"
WATERINFO_MARKER = r"(?i)\b(waterinfo\.(?:vlaanderen\.)?be)(?![.\w-])"
CAPAKEY = r"\b[0-9]{5}[A-Z][0-9]{4}[/\-][0-9]{2}[A-Z_0][0-9]{3}\b"
DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4})"
DATE_FORMAT = Callable[[str], str | None]
FieldKind = Literal["text", "integer", "decimal", "boolean", "date", "epc_label", "money"]
EmitField = Callable[[str, str | int | float | bool, int, int, int, FieldKind], None]


def is_waterinfo_report(pages: PageText) -> bool:
    cover = pages.pages[0].text
    return all(
        re.search(pattern, cover)
        for pattern in (FLOOD_TITLE, FLOOD_SECTION, FLOOD_P_LABEL, FLOOD_G_LABEL)
    ) and any(re.search(WATERINFO_MARKER, p.text) for p in (pages.pages[0], pages.pages[-1]))


def report_fields(page: TextPage, emit: EmitField, parse_date: DATE_FORMAT) -> None:
    """Scores are literal cover values, excluding the scale legend and other parcels."""
    if page.number != 1:
        return
    title = re.search(FLOOD_TITLE, page.text)
    if not title:
        return
    if day := parse_date(title[1]):
        _emit(emit, page, "issue_date", title, day, "date")
    # Work on an original prefix so every offset still targets the source page.
    body = re.split(r"(?im)^[ \t]*(?:legende|legenda|toelichting)\b", page.text, maxsplit=1)[0]
    multiple = len({v.upper().replace("-", "/") for v in re.findall(CAPAKEY, body, re.I)}) > 1
    buildings = re.findall(r"(?im)^[ \t]*gebouw[ \t]+\d+\b", body)
    labels = {
        "p_score": FLOOD_P_LABEL + r"[ \t]*:?[ \t]*([A-D])[ \t]*$",
        "g_score": FLOOD_G_LABEL + r"[ \t]*:?[ \t]*([A-D])[ \t]*$",
        "parcel.capakey": (
            rf"(?im)^[ \t]*(?:CaPaKey|Perceelsleutel)[ \t]*:?[ \t]*({CAPAKEY})[ \t]*$"
        ),
        "parcel_section_number": (
            r"(?im)^[ \t]*(Afdeling[ \t]+\d{1,5}[ \t]+Sectie[ \t]+[A-Z]"
            r"[ \t]+Perceelnummer[ \t]+\d{1,4}/[0-9A-Z_]{1,10})[ \t]*$"
        ),
        "parcel.division_code": (
            r"(?im)^[ \t]*kadastraal afdelingsnummer[ \t]*:[ \t]*(\d{5})[ \t]*$"
        ),
    }
    for key, pattern in labels.items():
        if key in {"p_score", "g_score"} and (
            multiple or (key == "g_score" and len(buildings) > 1)
        ):
            continue
        for match in re.finditer(pattern, body):
            value = match[1]
            if key == "parcel.capakey":
                value = value.upper().replace("-", "/")
            elif key in {"p_score", "g_score"}:
                value = value.upper()
            _emit(emit, page, key, match, value)
    classifications = {
        "signal_area": "ligging in signaalgebied",
        "delineated_zone": "ligging in afgebakende oeverzone of afgebakend overstromingsgebied",
        "flood_risk_zone": "ligging in een risicozone voor overstromingen",
    }
    for key, label in classifications.items():
        for match in re.finditer(rf"(?im)^[ \t]*{label}[ \t]*:?[ \t]*(ja|nee|neen)[ \t]*$", body):
            _emit(emit, page, key, match, match[1].casefold() == "ja", "boolean")
    for match in re.finditer(r"(?im)^[ \t]*Adres[ \t]*:[ \t]*([^\n]{1,200})$", body):
        _emit_address(page, emit, match)


def report_source(pages: PageText, emit: EmitField) -> None:
    for page in (pages.pages[0], pages.pages[-1]):
        if marker := re.search(WATERINFO_MARKER, page.text):
            _emit(emit, page, "report_source", marker, "Waterinfo")
            return


def _emit(
    emit: EmitField,
    page: TextPage,
    key: str,
    match: re.Match[str],
    value: str | bool,
    value_kind: FieldKind = "text",
) -> None:
    emit(key, value, page.number, match.start(1), match.end(1), value_kind)


def _emit_address(page: TextPage, emit: EmitField, match: re.Match[str]) -> None:
    value = re.sub(r"\b([0-9]{4})[ \t]+[-–][ \t]+", r"\1 ", " ".join(match[1].split()))
    if address_parts(value):
        _emit(emit, page, "address", match, value)


def asbestos_cover(page: TextPage, emit: EmitField) -> None:
    if page.number != 1 or not re.search(r"(?im)^\s*asbestinventarisattest\s*$", page.text):
        return
    if not re.search(r"(?im)^\s*attestnummer\s*:", page.text):
        return
    # The OVAM title and adjacent property line may occur late in PDF text order.
    for match in re.finditer(
        r"(?im)^[ \t]*asbestinventarisattest[ \t]*\n[ \t]*([^\n]{1,200})$", page.text
    ):
        _emit_address(page, emit, match)


def qualified_result(rest: str) -> bool:
    return bool(
        re.match(
            r"(?i)\s*(?:behalve|uitgezonderd|mits|sauf|sous réserve|à l['’]exception|"
            r"onder voorbehoud|niet[ -]conform|non[ -]conforme|conform(?:e)?)\b",
            rest,
        )
    )


def electrical_layout(page: TextPage, emit: EmitField, parse_date: DATE_FORMAT) -> None:
    for match in re.finditer(
        r"(?im)^[ \t]*(?:referentie|référence)[ \t]*:[ \t]*([^\n]{1,300}?)"
        r"(?=[ \t]*(?:$|(?:datum controle|date du contrôle)[ \t]*:))",
        page.text,
    ):
        if reference := match[1].strip():
            _emit(emit, page, "certificate_id", match, reference)
    for match in re.finditer(
        r"(?im)^[ \t]*(?:adres (?:van de )?installatie|ligging van de installatie"
        r"|(?:adresse|lieu) de l['’]installation)[ \t]*:[ \t]*(?:\n[ \t]*)?"
        r"([^\n]{1,200}?)(?=[ \t]+(?:Nummer[ \t]+(?:meter|teller)\b"
        r"|EAN\b|N°[ \t]+compteur\b)|[ \t]*$)",
        page.text,
    ):
        _emit_address(page, emit, match)
    # A report-reference row can carry its date in the adjacent table column.
    for match in re.finditer(
        rf"(?im)^[ \t]*(?:(?:referentie|référence)\s*:[^\n]{{1,100}}?[ \t]+)?"
        rf"(?:datum controle|date du contrôle)[ \t]*:[ \t]*({DATE})(?=[ \t]*$)",
        page.text,
    ):
        if day := parse_date(match[1]):
            _emit(emit, page, "inspection_date", match, day, "date")
    # Accept only the complete reference, including its wrapped long title.
    # A prefix match would also accept "conform ... behalve ...".
    title = (
        r"boek[ \t]+1(?:[ \t]+betre(?:ff|ﬀ)ende\s+de\s+elektrische\s+installaties"
        r"\s+op\s+laagspanning\s+en\s+op\s+zeer\s+lage\s+spanning"
        r"(?:\s+van\s+het\s+k\.?b\.?\s+\d{2}/\d{2}/\d{4})?)?"
    )
    ending = (
        r"(?:[ \t]*\.?[ \t]*$|[ \t]*\.[ \t]+"
        r"(?=een aanvullend bezoek moet worden uitgevoerd v[oó]{2}r[ \t]*:[ \t]*$))"
    )
    for match in re.finditer(
        r"(?im)^[ \t]*(?:(?:besluit|conclusie|conclusion)[ \t]*:[ \t]*)?"
        r"(?:de (?:elektrische )?installatie is[ \t]+((?:niet[ -])?conform)"
        rf"[ \t]+(?:met|aan)?[ \t]*(?:de voorschriften van (?:het AREI|{title})"
        r"|het AREI)|l['’]installation(?: électrique)?[ \t]+"
        r"(n['’]est pas conforme|est non[ -]conforme|est conforme)"
        r"[ \t]+(?:aux prescriptions du (?:RGIE|livre 1 du RGIE)|au RGIE))" + ending,
        page.text,
    ):
        if qualified_result(page.text[match.end() :]):
            continue
        index = 1 if match[1] else 2
        value = match[index].casefold()
        conforming = value in {"conform", "est conforme"}
        conclusion = "conform" if conforming else "niet-conform"
        emit("conforming", conforming, page.number, match.start(index), match.end(index), "boolean")
        emit("conclusion", conclusion, page.number, match.start(index), match.end(index), "text")
