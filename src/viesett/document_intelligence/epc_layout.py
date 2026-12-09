"""Bounded reading of the residential VEKA cover and opening summary."""

import re
from datetime import date

from viesett.document_intelligence.association import address_parts
from viesett.document_intelligence.layouts import DATE, DATE_FORMAT, EmitField
from viesett.domain.intelligence import PageText

MONTHS = (
    "januari",
    "februari",
    "maart",
    "april",
    "mei",
    "juni",
    "juli",
    "augustus",
    "september",
    "oktober",
    "november",
    "december",
)
NUMBER = r"(-?[0-9]{1,4}(?:[.,][0-9]{1,2})?)"
UNIT = r"(kwh[ \t]*/[ \t]*\(?[ \t]*m[²2][ \t]*(?:[./][ \t]*)?(?:per[ \t]+)?jaar[ \t]*\)?)"


def residential_layout(pages: PageText, emit: EmitField, parse_date: DATE_FORMAT) -> None:
    if not pages.pages or pages.pages[0].number != 1:
        return
    cover = pages.pages[0].text
    heading = re.search(
        r"(?im)^[ \t]*energieprestatiecertificaat[ \t]*\n[ \t]*(residenti[eë]le eenheid)[ \t]*\n",
        cover[:600],
    )
    if not heading or not re.search(
        r"(?im)^[ \t]*certificaat(?:nummer|code)[ \t]*:", cover[heading.end() : heading.end() + 800]
    ):
        return
    emit("residential", True, 1, heading.start(1), heading.end(1), "boolean")
    offset = heading.end()
    front_lines = cover[offset : offset + 320].splitlines(keepends=True)
    if front_lines and (label := re.match(r"(?i)^\s*adres\s*:[ \t]*", front_lines[0])):
        offset += label.end()
        front_lines = cover[offset : offset + 320].splitlines(keepends=True)
    supplied = ""
    for line in front_lines[:2]:
        if re.search(r"(?i)certificaat|deskundige|uitgever", line):
            break
        supplied += line
        address = " ".join(supplied.split())
        if address_parts(address):
            emit("address", address, 1, offset, offset + len(supplied.rstrip()), "text")
            break
    for match in re.finditer(
        r"(?im)^[ \t]*(woning|appartement|eengezinswoning)"
        r"(?=[ \t]*$|[ \t]*,[ \t]*(?:(?:halfopen|open|gesloten) bebouwing|[a-z -]{2,45}$)\b)",
        cover[heading.end() : heading.end() + 300],
    ):
        emit(
            "property_type",
            match[1].casefold(),
            1,
            heading.end() + match.start(1),
            heading.end() + match.end(1),
            "text",
        )
    for match in re.finditer(rf"(?im)^[ \t]*datum[ \t]*:[ \t]*({DATE})[ \t]*$", cover):
        if issued := parse_date(match[1]):
            emit("issue_date", issued, 1, match.start(1), match.end(1), "date")
    expiry = re.search(
        r"(?im)(?:^[ \t]*|\bdit[ \t]+(?:certificaat|energieprestatiecertificaat|epc)[ \t]+is[ \t]+)"
        r"geldig tot(?: en met)?[ \t]+"
        rf"([0-9]{{1,2}}[ \t]+({'|'.join(MONTHS)})[ \t]+[0-9]{{4}})[ \t]*\.?[ \t]*$",
        cover,
    )
    if expiry:
        day, month, year = expiry[1].casefold().split()
        try:
            end = date(int(year), MONTHS.index(month) + 1, int(day))
        except ValueError:
            pass
        else:
            emit("valid_until", end.isoformat(), 1, expiry.start(1), expiry.end(1), "date")

    grade = re.search(r"(?im)^[ \t]*energielabel[ \t]*:?\s*\n[ \t]*([A-F]\+?)[ \t]*$", cover)
    if grade and grade[1].upper() in {"A+", "A", "B", "C", "D", "E", "F"}:
        emit("label", grade[1].upper(), 1, grade.start(1), grade.end(1), "epc_label")
    scores: list[tuple[int, re.Match[str]]] = []
    for page in pages.pages[:2]:
        scores.extend(
            (page.number, match)
            for match in re.finditer(
                rf"(?im)^[ \t]*(?:(?:uw|de)[ \t]+)?(?:huidige[ \t]+)?energiescore"
                rf"(?:[ \t]+(?:is|bedraagt))?[ \t]*:?[ \t]*(?:\n[ \t]*)?{NUMBER}[ \t]*{UNIT}"
                r"(?=[ \t]*[.,]|[ \t]*$)",
                page.text,
            )
        )
    chart = re.search(rf"(?im)^[ \t]*energielabel[ \t]*\n[ \t]*{NUMBER}[ \t]*{UNIT}[ \t]*$", cover)
    if chart and re.search(
        r"(?im)^.{0,55}\b(?:gemiddeld\w*|doelstelling\w*|referentie\w*)\b",
        cover[chart.end() : chart.end() + 320],
    ):
        # A labelled benchmark anchors the certificate reading above it.
        scores.append((1, chart))
    for number, match in scores:
        score = float(match[1].replace(",", "."))
        if -1000 <= score <= 3000:
            emit("energy_score", score, number, match.start(1), match.end(2), "decimal")
            emit("energy_score_unit", "kWh/(m² year)", number, match.start(2), match.end(2), "text")
