"""Labelled OVAM observations. Offsets always refer to the unmodified page."""

import re
from collections.abc import Callable

from viesett.domain.intelligence import TextPage

# Do not convert a GIR entry, a risk-ground designation or lack of data into a
# contamination finding. Restrict conclusions to complete affirmative statements.
STATEMENTS = (
    (
        "inventory_information",
        "NO_DATA",
        r"(?:de\s+)?ovam heeft voor deze grond geen gegevens uit de gemeentelijke inventaris",
    ),
    (
        "conclusion_status",
        "NO_INFORMATION",
        r"(?:er (?:zijn|is) geen (?:gegevens|informatie) "
        r"(?:beschikbaar )?over de bodemkwaliteit(?: beschikbaar)?|"
        r"(?:de )?ovam (?:heeft|beschikt over) geen gegevens over "
        r"bodemverontreiniging(?: op deze grond)?)",
    ),
    (
        "conclusion_status",
        "NO_ADVERSE_REPORTED",
        r"(?:de )?ovam (?:heeft|beschikt over) geen aanwijzingen "
        r"(?:voor|van|over) bodemverontreiniging(?: op deze grond)?",
    ),
    (
        "conclusion_status",
        "CONTAMINATION_REPORTED",
        r"(?:op deze grond (?:is|werd) bodemverontreiniging vastgesteld|er "
        r"is bodemverontreiniging vastgesteld)",
    ),
    (
        "conclusion_status",
        "QUALIFIED",
        r"(?:bodemverontreiniging (?:is niet uitgesloten|kan niet worden "
        r"uitgesloten)|geen eenduidige uitspraak mogelijk)",
    ),
    (
        "investigation_status",
        "INVESTIGATED",
        r"(?:er (?:is|werd) (?:een )?(?:oriënterend|beschrijvend) "
        r"bodemonderzoek uitgevoerd|(?:oriënterend|beschrijvend) "
        r"bodemonderzoek uitgevoerd)",
    ),
    (
        "investigation_status",
        "NO_REPORT_AVAILABLE",
        r"geen (?:oriënterend |beschrijvend )?bodemonderzoek beschikbaar",
    ),
    (
        "follow_up",
        "FURTHER_MEASURES",
        r"(?:er zijn )?(?:verdere|bijkomende) maatregelen (?:nodig|noodzakelijk|vereist)",
    ),
    (
        "follow_up",
        "NO_FURTHER_MEASURES_STATED",
        r"(?:er zijn )?geen (?:verdere|bijkomende) maatregelen (?:nodig|noodzakelijk|vereist)",
    ),
    (
        "restriction",
        "RESTRICTIONS_REPORTED",
        r"(?:er zijn )?gebruiksbeperkingen (?:van toepassing|opgelegd)",
    ),
    (
        "scope",
        "PARTIAL_PARCEL",
        r"(?:dit bodemattest (?:gaat over|betreft|heeft betrekking op) een )?deel van (?:een |"
        r"het )?(?:kadastraal )?perceel",
    ),
    (
        "scope",
        "WHOLE_PARCEL",
        r"(?:dit bodemattest betreft het )?volledig(?:e)? (?:kadastraal )?perceel",
    ),
)


def soil_layout(
    page: TextPage, add: Callable[..., None], parse: Callable[[str], str | None], date_pattern: str
) -> None:
    text = page.text

    def capture(
        key: str, value: str | bool, m: re.Match[str], index: int = 0, kind: str = "text"
    ) -> None:
        add(key, value, page.number, m.start(index), m.end(index), kind)

    for label, key in (
        (
            r"(?:bodemattest(?:nummer| nr[.]?)|nummer (?:van het )?bodemattest|"
            r"ons kenmerk|attestnummer)",
            "certificate_id",
        ),
        (
            r"(?:referentie (?:van het )?bodemonderzoek|(?:oriënterend |"
            r"beschrijvend )?bodemonderzoek(?: nr[.]?)?|onderzoeksreferentie)",
            "investigation_reference",
        ),
        (r"(?:adres van de grond|ligging van (?:het perceel|de grond))", "address"),
    ):
        value = r"[^\n]{3,170}" if key == "address" else r"[a-z0-9][a-z0-9/_.-]{1,63}"
        for m in re.finditer(
            r"(?im)^[ \t]*" + label + r"\s*(?:[:|]\s*|\n[ \t]*|[ \t]{2,})(" + value + r")[ \t]*$",
            text,
        ):
            if key != "address" and not any(c.isdigit() for c in m[1]):
                continue
            capture(key, m[1].strip(), m, 1)
    for m in re.finditer(
        r"(?im)^[ \t]*(?:(?:afgeleverd door|uitgever|uitgereikt door)"
        r"\s*:\s*)?(OVAM|openbare vlaamse afvalstoffenmaatschappij)[ \t]*$",
        text,
    ):
        capture("issuer", "OVAM", m, 1)
    for m in re.finditer(
        r"(?im)^[ \t]*(?:afgiftedatum|datum van (?:afgifte|het bodemattest|"
        r"uitreiking)|uitgereikt op|datum attest|datum van aflevering|"
        r"datum bodemattest)\s*[:|]?\s*(" + date_pattern + r")[ \t]*$",
        text,
    ):
        if date := parse(m[1]):
            capture("issue_date", date, m, 1, "date")
    for m in re.finditer(
        r"(?im)^[ \t]*(?:deze grond|het perceel|de grond)\s+is\s+(niet\s+)?"
        r"opgenomen\s+in\s+het\s+gronden[\s-]*informatie[\s-]*register[. \t]*$",
        text,
    ):
        capture("gir_recorded", not bool(m[1]), m, kind="boolean")
        capture("gir_statement", " ".join(m.group().split()).strip(".")[:200], m)
    for m in re.finditer(
        r"(?im)(?:^|[.]\s+)[ \t]*(?:(?:bijgevolg\s+is\s+deze\s+grond|"
        r"(?:deze|de)\s+grond\s+is)\s+(een|geen)\s+risicogrond|"
        r"(?:de\s+)?ovam\s+heeft\s+geen\s+aanwijzingen\s+dat\s+deze\s+"
        r"grond\s+een\s+risicogrond\s+is)[. \t]*$",
        text,
    ):
        capture("risk_ground", (m[1] or "").lower() == "een", m, kind="boolean")
    for m in re.finditer(
        r"(?im)^[ \t]*bodemkwaliteit\s*[:|]\s*(geen informatie beschikbaar)[. \t]*$", text
    ):
        capture("conclusion_status", "NO_INFORMATION", m, 1)
    for key, code, pattern in STATEMENTS:
        for m in re.finditer(
            r"(?im)^[ \t]*(?:(?:bodemkwaliteit|conclusie|onderzoek|advies|"
            r"omvang|maatregelen|beperkingen)\s*[:|]\s*)?("
            + pattern.replace(" ", r"\s+")
            + r")[. \t]*$",
            text,
        ):
            capture(key, code, m, 1)
