"""Conservative row reconstruction. Never pair orphan values across pages."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from viesett.domain.intelligence import TextPage

SECTIONS = {
    "BUILDING": (
        r"(?:financiële gegevens (?:van het )?gebouw|gebouwtotalen|"
        r"gemeenschappelijke fondsen|kapitaal gebouw|fonds de l['’]immeuble)"
    ),
    "LOT": (
        r"(?:privatieve kavel|individuele kavel|bedragen per kavel|"
        r"privatieve kosten|lot privatif)"
    ),
    "WORKS": r"(?:werken en beslissingen|geplande werken|beslissingen algemene vergadering)",
    "LITIGATION": r"(?:procedures en geschillen|gerechtelijke procedures)",
    "IDENTITY": r"(?:identificatie (?:gebouw|vme)|gebouwgegevens)",
}
ALIASES = {
    "Werkkapitaal": r"(?:stand (?:van het )?)?werk[\s-]*(?:kapitaal|fonds)|fonds de roulement",
    "Reservekapitaal": r"(?:stand (?:van het )?)?reserve[\s-]*(?:kapitaal|fonds)|fonds de réserve",
    "Achterstallen verkoper": (
        r"(?:achterstallen (?:van de )?verkoper|openstaande schulden "
        r"verkoper|achterstal uittredende mede-eigenaar)"
    ),
    "Gebouwadres": r"(?:gebouwadres|adres (?:van het )?gebouw|ligging gebouw)",
    "Toestand op": r"(?:toestand op|stand op|toestand per|situatie op|saldo per)",
    "Datum document": r"(?:datum document|documentdatum|datum van het document)",
    "Vergaderdatum": r"(?:vergaderdatum|datum (?:van de )?(?:algemene vergadering|av))",
    "Hangende rechtszaken": (
        r"(?:hangende rechtszaken|lopende gerechtelijke procedures|"
        r"hangende rechtsgedingen)"
    ),
    "Goedgekeurde werken": r"(?:goedgekeurde werken|besliste werken)",
    "Goedgekeurd budget": r"(?:goedgekeurd budget|goedgekeurde uitgave)",
    "Geraamde kost": r"(?:geraamde kost|raming werken)",
    "Beslissing": r"(?:beslissing|besluit|status beslissing)",
    "Kavel": r"(?:kavel|privatieve kavel nr[.]?)",
    "VME": r"(?:vme|vereniging van mede-eigenaars)",
}
CAPITAL = {"Werkkapitaal", "Reservekapitaal"}


@dataclass(frozen=True)
class Row:
    text: str
    start: int
    end: int
    section: str | None = None
    scope: str | None = None
    malformed: bool = False


def label(value: str) -> str | None:
    return next(
        (name for name, pattern in ALIASES.items() if re.fullmatch(pattern, value.strip(), re.I)),
        None,
    )


def lines(page: TextPage, syndic: bool) -> Iterator[Row]:
    raw = list(re.finditer(r"[^\n]+", page.text))
    section = None
    columns: list[str] = []
    skip = False
    for i, match in enumerate(raw):
        if skip:
            skip = False
            continue
        line = match.group().strip()
        start, end = match.span()
        if not syndic or len(line) > 500:
            yield Row(line, start, end)
            continue
        heading = re.sub(r"^\d+[.)]?\s+", "", line).rstrip(":")
        marker = next((k for k, v in SECTIONS.items() if re.fullmatch(v, heading, re.I)), None)
        if marker:
            section = marker
            columns = []
            continue
        cells = [c.strip() for c in re.split(r"\s*[|]\s*|\t+| {2,}", line)]
        if cells[0].lower() in {"fonds", "omschrijving", "kapitaal"}:
            columns = [
                {"IMMEUBLE": "GEBOUW", "LOT": "KAVEL"}.get(c.upper(), c.upper()) for c in cells[1:]
            ]
            if len(columns) != 2 or set(columns) != {"GEBOUW", "KAVEL"}:
                columns = ["UNKNOWN"]
            continue
        if (
            len(cells) >= 2
            and (name := label(cells[0])) in CAPITAL
            and (columns or "|" in line or len(cells) > 2)
        ):
            if len(columns) != 2 or len(cells) != 3:
                yield Row("", start, end, section, malformed=True)
                continue
            for col, amount in zip(columns, cells[1:], strict=True):
                if amount and amount not in {"-", "—"}:
                    yield Row(
                        f"{name}: {amount}",
                        start,
                        end,
                        section or "CAPITAL_TABLE",
                        "BUILDING" if col == "GEBOUW" else "LOT",
                    )
            continue
        columns = []
        parts = re.split(r"\s*[:|]\s*|\t+| {2,}", line, maxsplit=1)
        key = label(parts[0])
        if key:
            value = parts[1] if len(parts) == 2 else ""
            if not value and i + 1 < len(raw) and raw[i + 1].start() - end <= 2:
                candidate = raw[i + 1].group().strip()
                if (
                    candidate
                    and len(candidate) <= 180
                    and not re.search(r"[:|]", candidate)
                    and not label(candidate)
                ):
                    value = candidate
                    end = raw[i + 1].end()
                    skip = True
            if not value or "|" in value:
                yield Row("", start, end, section, malformed=True)
                continue
            line = f"{key}: {value}"
        scope = section if section in {"BUILDING", "LOT"} else None
        yield Row(line, start, end, section, scope)
