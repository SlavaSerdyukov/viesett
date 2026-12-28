import re
import unicodedata

from viesett.document_intelligence.information import identify
from viesett.document_intelligence.layouts import is_waterinfo_report
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.domain.intelligence import (
    UNREADABLE_PAGE_STATES,
    AnalysisKind,
    Classification,
    PageText,
    PageTextState,
    TextPage,
)

SIGNALS: dict[AnalysisKind, tuple[tuple[str, str, float], ...]] = {
    AnalysisKind.EPC: (
        ("epc_heading", r"(?m)^[ \t]*energieprestatie(?:-?[ \t]*\n[ \t]*)?certificaat[ \t]*$", 0.6),
        ("veka_issuer", r"\bVEKA\b|vlaams energie.{0,10}klimaatagentschap", 0.2),
        ("epc_fields", r"\benergiescore\b|\bEPC.label\b|kWh\s*/\s*m[²2]", 0.2),
    ),
    AnalysisKind.ASBESTOS_CERTIFICATE: (
        ("asbestos_heading", r"(?m)^[ \t]*asbest(?:inventaris)?attest[ \t]*$", 0.6),
        ("ovam_issuer", r"\bOVAM\b|openbare vlaamse afvalstoffenmaatschappij", 0.2),
        ("asbestos_conclusion", r"\basbestveilig\b|asbestmaterialen", 0.2),
    ),
    AnalysisKind.ELECTRICAL_INSPECTION: (
        (
            "electrical_heading",
            r"(?m)^[ \t]*(?:(?:verslag|controle|keuring).{0,50}elektrische installatie"
            r"|rapport\s+de\s+contr[ôo]le\s+de\s+l['’]installation\s+[ée]lectrique)\b",
            0.6,
        ),
        ("arei_marker", r"\b(?:AREI|RGIE)\b|algemeen reglement op de elektrische", 0.2),
        ("inspection_fields", r"\b(?:inbreuken|gelijkvormigheid|niet.conform|conform)\b", 0.2),
    ),
    AnalysisKind.SOIL_CERTIFICATE: (
        (
            "soil_heading",
            r"(?m)^[ \t]*(?:(?:ovam|inhoud van het|2[.]?\s*inhoud van het)[ "
            r":–-]+)?b[o0]dem[\s-]*attest(?:[ \t]*(?:nr[.]?|nummer|[:–-])"
            r"\s*[A-Z0-9./-]+)?[ \t]*$",
            0.6,
        ),
        ("ovam_issuer", r"\b[o0]vam\b|openbare vlaamse afvalstoffenmaatschappij", 0.2),
        (
            "soil_fields",
            r"gronden[\s-]*informatie[\s-]*register|kadastrale\s+gegevens|CaPaKey|risicogrond",
            0.2,
        ),
    ),
}
CLASSIFIER_VERSION = "signals:2.4.1"


def classification_text(page: TextPage) -> str:
    # OCR sometimes replaces just the accented vowels. Require three independent
    # same-page signals before relaxing the heading. Never repair extracted values.
    text = page.text
    if (
        page.state == PageTextState.OCR_TEXT
        and re.search(r"(?im)^[ \t]*RGIE\b", text)
        and re.search(r"(?im)^[ \t]*adresse de l['’]installation[ \t]*:", text)
        and re.search(r"(?im)^[ \t]*conclusion[ \t]*:[ \t]*(?:non[ \t]+)?conforme[ \t]*$", text)
    ):
        return re.sub(
            r"(?im)^[ \t]*rapport\s+de\s+contr[a-zô]le\s+"
            r"de\s+l['’]installation\s+[a-zé]lectrique\b",
            "rapport de contrôle de l'installation électrique",
            text,
        )
    return text


def effective_kind(prediction: Classification, manual: AnalysisKind | None) -> AnalysisKind:
    # Keep the correction in history. A verified extract heading plus request
    # structure cannot be converted into a certificate by a dropdown.
    if "contradictory_structure" in prediction.matched_signals:
        return AnalysisKind.UNKNOWN
    if prediction.predicted_kind == AnalysisKind.PROPERTY_INFORMATION or (
        prediction.predicted_kind != AnalysisKind.UNKNOWN and manual != AnalysisKind.UNKNOWN
    ):
        return prediction.predicted_kind
    return manual or prediction.predicted_kind


def require_classification_context(pages: PageText, kind: AnalysisKind) -> None:
    # A missing cover with only a short readable fragment is insufficient to
    # decide whether a document is unsupported. Strong typed signals still win.
    if (
        kind == AnalysisKind.UNKNOWN
        and pages.pages
        and pages.pages[0].state in UNREADABLE_PAGE_STATES
        and sum(len(page.text.strip()) for page in pages.pages) < 160
    ):
        raise ExtractionFailure("ocr_insufficient_context", pages=pages)


def classify(pages: PageText) -> Classification:
    from viesett.coownership.extraction import HEADINGS, heading_pattern

    # Character-limited pages; no filename, upstream metadata or AI signal.
    incomplete = any(page.state in UNREADABLE_PAGE_STATES for page in pages.pages)
    readable = [classification_text(page) for page in pages.pages if not incomplete or page.text]
    text = unicodedata.normalize("NFKC", "\n".join(readable[:5])).replace("\u00ad", "")
    supporting_text = "\n".join(readable) if incomplete else text
    scored = []
    for kind in HEADINGS:
        heading = bool(re.search(heading_pattern(kind), text))
        support = re.sub(heading_pattern(kind), "", text) if heading else text
        organization = bool(
            re.search(r"(?i)\b(?:VME|ACP|syndicus|syndic|mede-eigendom|copropriété)\b", support)
        )
        structure = bool(
            re.search(
                (
                    "(?im)^\\s*(?:gebouwadres|adresse de "
                    "l['’]immeuble|kavel|lot|toestand op|situation au)\\s*:"
                ),
                text,
            )
        )
        if kind == AnalysisKind.SYNDIC_INFORMATION:
            structure |= bool(
                re.search(
                    r"(?im)^\s*(?:werk[\s-]*(?:kapitaal|fonds)|"
                    r"reserve[\s-]*(?:kapitaal|fonds)|achterstallen verkoper|hangende "
                    r"rechtszaken)\b",
                    text,
                )
            )
        matched = (
            (["co_heading"] if heading else [])
            + (["co_organization"] if organization else [])
            + (["co_fields"] if structure else [])
        )
        scored.append((0.6 * heading + 0.2 * organization + 0.2 * structure, kind, matched))
    for kind, definitions in SIGNALS.items():
        matches = [
            (name, weight)
            for index, (name, pattern, weight) in enumerate(definitions)
            if re.search(pattern, text if index == 0 else supporting_text, re.I)
        ]
        scored.append((sum(weight for _, weight in matches), kind, [name for name, _ in matches]))
    scored.sort(reverse=True)
    score, kind, signals = scored[0]
    # A mixed packet with two document headings is not a standardized document.
    # Later pages may disqualify an apparently clear cover. They cannot establish
    # a family by themselves.
    packet = (
        text + "\n" + unicodedata.normalize("NFKC", "\n".join(readable[5:])).replace("\u00ad", "")
    )
    competing_headings = sum(
        bool(re.search(definitions[0][1], packet, re.I)) for definitions in SIGNALS.values()
    ) + sum(bool(re.search(heading_pattern(kind), packet)) for kind in HEADINGS)
    report = identify(pages)
    water = bool(pages.pages) and is_waterinfo_report(pages)
    # A dropdown cannot turn a sales notice, invitation or mixed bundle into evidence.
    if competing_headings + bool(report) + water > 1 or re.search(
        r"(?im)^[ \t]*(?:te koop\b[^\n]{0,100}energieprestatiecertificaat|"
        r"(?:uitnodiging|convocation)\b[^\n]{0,80}(?:vergadering|assemblée))",
        text,
    ):
        return Classification(
            matched_signals=["contradictory_structure"], classifier_version=CLASSIFIER_VERSION
        )
    if report:
        return Classification(
            predicted_kind=AnalysisKind.PROPERTY_INFORMATION,
            confidence=1,
            matched_signals=["information_request", report[0], "request_layout"],
            classifier_version=CLASSIFIER_VERSION,
        )
    if water:
        return Classification(
            predicted_kind=AnalysisKind.FLOOD_REPORT,
            confidence=1.0,
            matched_signals=[
                "waterinfo_cover",
                "parcel_section",
                "score_labels",
                "waterinfo_source",
            ],
            classifier_version=CLASSIFIER_VERSION,
        )
    accepted = score >= 0.8 and len(signals) >= 2 and competing_headings == 1
    return Classification(
        predicted_kind=kind if accepted else AnalysisKind.UNKNOWN,
        confidence=round(score, 2),
        matched_signals=signals,
        classifier_version=CLASSIFIER_VERSION,
    )
