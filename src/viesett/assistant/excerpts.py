"""Copy a reviewed method line from an eligible, authorized local section."""

import re

from viesett.assistant.answers import GAPS
from viesett.assistant.context import Selection, Snapshot
from viesett.assistant.contracts import Answer, Interpretation
from viesett.assistant.preparation import METHOD, candidates
from viesett.domain.intelligence import PageTextState
from viesett.services.document_sections import LocalSection

QUALIFIER = re.compile(
    r"(?:(?:Beperking|Opmerking|Scope|Limitation|Note): )?"
    r"(?:Enkel toegankelijke delen|Alleen toegankelijke delen|Geen staalname|"
    r"Geen destructief onderzoek|Zonder staalname|Accessible areas only|"
    r"No sampling|Without sampling|No destructive testing)\.?",
    re.I | re.ASCII,
)


def extract(
    answer: Answer, view: Snapshot, selection: Selection, hits: list[LocalSection]
) -> Answer:
    if selection.brief.intent != "method":
        return answer
    eligible = candidates(selection)
    nl = selection.brief.language == "nl"
    blocks = []
    for hit in hits[:2]:
        source = eligible.pop(hit.document_id, None)
        doc = next((d for d in view.data.documents if d.id == hit.document_id), None)
        line, _, tail = hit.text.partition("\n")
        if (
            not source
            or not doc
            or not doc.can_view
            or doc.status not in {"ANALYZED", "READY"}
            or view.current_ids is not None
            and doc.id not in view.current_ids
            or doc.analysis_id != hit.analysis_id
            or hit.association != "MATCHED"
            or not doc.page_count
            or not 1 <= hit.page <= doc.page_count
            or hit.reading.number != hit.page
            or hit.reading.state != PageTextState.NATIVE_TEXT
            or not hit.whole_line
            or hit.start < 0
            or not METHOD.fullmatch(line)
        ):
            continue
        start = hit.start
        quote = line
        if hit.previous and QUALIFIER.fullmatch(hit.previous):
            quote = hit.previous + "\n" + quote
            start -= len(hit.previous) + 1
        for following in tail.split("\n")[:2]:
            if not QUALIFIER.fullmatch(following):
                break
            quote += "\n" + following
        if start < 0 or len(quote) > 520 or start + len(quote) > hit.reading.character_count:
            continue
        blocks.append(
            Interpretation(
                text=("Inspection method as printed", "Onderzoeksmethode zoals vermeld")[nl],
                source=source.model_copy(update={"page": hit.page}),
                quote=quote,
                start=start,
                end=start + len(quote),
            )
        )
    if not blocks:
        return answer
    result = answer.model_copy(deep=True)
    result.excerpts = blocks
    result.summary = (
        "The cited passage describes the method. Check the surrounding text for its limits.",
        "De aangehaalde passage beschrijft de methode. Bekijk ook de beperkingen in de brontekst.",
    )[nl]
    result.uncertainties = [
        (
            "This excerpt covers only the cited text. Other qualifications may apply.",
            "Dit fragment toont een deel van de tekst. Andere beperkingen zijn mogelijk.",
        )[nl]
        if x == GAPS["method"][nl]
        else x
        for x in result.uncertainties
    ]
    return result
