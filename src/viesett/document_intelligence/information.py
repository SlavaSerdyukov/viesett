"""Narrow identification of informational requests. Never read a map legend as a result."""

import re
from collections.abc import Callable

from viesett.domain.intelligence import ExtractedField, PageText, TextPage

VERSION = "property-information:1.0.0"
TITLES = {
    "HOUSING_REPAIR": r"herstelvorderingen",
    "HOUSING_QUALITY": r"ongeschikt\s+en\s+onbewoonbaar\s*verklaringen",
    "ENVIRONMENT": r"omgevingsrapport",
    "PREEMPTION": r"vlaamse\s+voorkooprechten",
}
LABELS = {
    "HOUSING_REPAIR": ("Housing repair claims extract", "Informatievraag herstelvorderingen"),
    "HOUSING_QUALITY": (
        "Housing suitability extract",
        "Informatievraag ongeschikt en onbewoonbaar",
    ),
    "ENVIRONMENT": ("Environmental map report", "Omgevingsrapport"),
    "PREEMPTION": ("Right of pre-emption extract", "Informatievraag voorkooprechten"),
}


def identify(pages: PageText) -> tuple[str, TextPage, re.Match[str]] | None:
    matches = []
    for page in pages.pages[:3]:
        text = page.text[:8000]
        if not (
            re.search(r"(?i)\bgegevens\s+opvraging\b", text)
            and re.search(r"(?i)\b(?:kaartweergave|perceelnummer)\b", text)
        ):
            continue
        for code, title in TITLES.items():
            match = re.search(r"(?im)^[ \t]*informatievraag\s*[:–-]?\s*" + title + r"[ \t]*$", text)
            if match:
                matches.append((code, page, match))
    return matches[0] if len(matches) == 1 else None


def extract_information(
    pages: PageText, capakey: str, parse_date: Callable[[str], str | None]
) -> list[ExtractedField]:
    found = identify(pages)
    if not found:
        return []
    code, page, heading = found

    def field(key: str, value: str, match: re.Match[str], group: int = 0) -> ExtractedField:
        return ExtractedField(
            key="document.information." + key,
            value=value,
            value_kind="date" if key == "request_date" else "text",
            page=page.number,
            start=match.start(group),
            end=match.end(group),
            parser_version=VERSION,
            context="INFORMATION_REQUEST",
        )

    result = [field("report_type", code, heading)]
    keys = {m.group().upper().replace("-", "/"): m for m in re.finditer(capakey, page.text, re.I)}
    if len(keys) == 1:
        key, locator = next(iter(keys.items()))
        result.append(field("parcel.capakey", key, locator))
    dates = list(
        re.finditer(
            r"(?im)^[ \t]*datum\s+(?:opzoeking|opvraging|bevraging|aanvraag)"
            r"\s*:\s*(\d{2}/\d{2}/\d{4})[ \t]*$",
            page.text,
        )
    )
    if len(dates) == 1 and (value := parse_date(dates[0][1])):
        result.append(field("request_date", value, dates[0], 1))
    return result
