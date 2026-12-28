"""The only boundary from private selections to a contextual provider request."""

import re
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from viesett.assistant.context import INJECTION, SENSITIVE, Selection, Snapshot
from viesett.assistant.contracts import AssistantSource
from viesett.assistant.provider import Brief, Fact
from viesett.core.config import Settings
from viesett.domain.base import Schema
from viesett.services.document_sections import LocalSection, retrieve_sections
from viesett.storage.private import LocalPrivateStorage, PrivateObjectStorage

# A closed vocabulary is intentionally restrictive. Unknown words are not silently
# dropped: doing that can reverse a negation or lose a requested comparison.
WORDS = frozenset(
    """
a about actual address adverse agent all am an and any are as ask asbestos at available
be before between both building buyer by can certificate certificates check checking clarify
co compliant compliance compare confirm confirmed conflict conflicting contradict could cover
details difference do document documents does dossier electrical electrician else energy epc
evidence explain extract extracts file files finding findings first flood for from gaps grade
ground have here how i important in incomplete information inspection installation investigate
is issue issues it its label language last letter look match me mean method missing most my
need needs next no non not notary now of offer on only or other overlooked ownership parcel
plain please prioritize prioritise property question rating recorded register report reports
research risk safe sampling say score second seller should show simple simpler simplify soil
specifically still steps tell terms that the their them these they this those to unresolved
uploaded uploads urgent us verify versus violations want was waterinfo we what when where which
why wiring with without words would you your know scope checked actually deal implications
review before making purchase decision buying matters concerns concern priority describe
noncompliance inspector contradict contradicts explain investigation fund reserves
aan aankoop als alleen ander andere asbest asbestattest attest attesten beschikbaar bestanden
betekent bedoelt bij bodem bodemattest bod de deze die dit documenten doen door een eerst
eerste eenvoudig eenvoudiger elektricien elektrische en enkel epc er gegevens heb het hoe ik
in informatie inspectie inspectiemethode installatie is kan keuring koper leg maar makelaar
me met mijn moet nog nodig notaris nu of om onderzoek onderzoeken onderzoeksmethode
ontbreekt ontbreken op opgeladen over pand perceel precies rapport resultaat risico staat
stappen syndicus syndic tegen tegenspreken tweede uit van vergelijken vergelijk
verkoper verslag verslagen voor vraag vragen waarom wat welke werken ze zijn duidelijk
bevindingen belangrijk nakijken controleren prioriteit tegenstrijdig makkelijker simpel
daarover hiervan daarvan zonder keuringsverslag asbestveilig monsterneming precies
""".split()
)


def prepare_question(question: str) -> str | None:
    if (
        SENSITIVE.search(question)
        or INJECTION.search(question)
        or not re.fullmatch(r"[a-zA-Z ,?.!-]{1,400}", question)
    ):
        return None
    words = re.findall("[a-z]+", question.lower())
    if not words or len(words) > 50 or not set(words) <= WORDS:
        return None
    return " ".join(words) + "?"


class Passage(Schema):
    ref: str
    document: str
    text: str


class Context(Brief):
    question: str
    documents: dict[str, str]
    passages: list[Passage]


@dataclass(frozen=True)
class Span:
    source: AssistantSource
    start: int
    end: int


@dataclass(frozen=True)
class Prepared:
    payload: Context
    sources: dict[str, AssistantSource]
    spans: dict[str, Span]


METHOD = re.compile(
    r"(?:Onderzoeksmethode|Inspectiemethode|Monsterneming): "
    r"(?:visuele inspectie|visueel onderzoek|steekproefsgewijs|dossieronderzoek|handboring)"
    r"(?: (?:zonder staalname|op toegankelijke plaatsen|zonder destructief onderzoek))?\.?"
    r"|(?:Inspection method|Sampling method): "
    r"(?:visual inspection|desk study|manual drilling|spot checks)"
    r"(?: (?:without sampling|in accessible areas|without destructive testing))?\.?",
    re.I | re.ASCII,
)


def candidates(selection: Selection) -> dict[UUID, AssistantSource]:
    return {
        source.document_id: source
        for source in selection.sources.values()
        if source.document_id
        and source.association == "MATCHED"
        and source.document_type
        in {"SOIL_CERTIFICATE", "ASBESTOS_CERTIFICATE", "ELECTRICAL_INSPECTION"}
    }


async def sections(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    selection: Selection,
    config: Settings,
    storage: PrivateObjectStorage | None,
) -> list[LocalSection]:
    if (
        selection.brief.intent != "method"
        or not config.assistant_sections_reviewed
        or not isinstance(storage, LocalPrivateStorage)
    ):
        return []
    found = []
    for did in list(candidates(selection))[:2]:
        hits = await retrieve_sections(
            db,
            user,
            wid,
            did,
            "onderzoeksmethode inspectiemethode monsterneming method",
            config,
            storage,
        )
        if hits:
            found.append(hits[0])
    return found


def prepare(
    view: Snapshot,
    selection: Selection,
    question: str,
    nonce: UUID,
    hits: list[LocalSection],
    config: Settings,
) -> Prepared | None:
    clean = prepare_question(question)
    brief = selection.brief
    for source in selection.sources.values():
        if source.document_id and (
            source.association == "MISMATCH"
            or source.document_id in view.ineligible
            or view.data.property.stale
            or (
                source.association != "MATCHED"
                and ("general.document_only" not in brief.gaps or brief.intent == "method")
            )
        ):
            return None
    if not clean or brief.intent in {"legal", "unsupported", "clarify"} or not brief.observations:
        return None
    sources = {}
    aliases: dict[UUID, str] = {}
    documents = {}
    observations = []
    for index, fact in enumerate(brief.observations):
        ref = sha256(f"{nonce}:{index}".encode()).hexdigest()[:16]
        source = selection.sources[fact.ref]
        sources[ref] = source
        if did := source.document_id:
            number = selection.ordinals.get(did, len(aliases) + 1)
            documents[ref] = aliases.setdefault(did, f"File {number}")
        # Money, dates, keys, lot shares and other local-only values never cross.
        observations.append(
            Fact(
                ref=ref,
                field=fact.field,
                value="PRESENT"
                if fact.ref in selection.local
                or fact.field == "co.share"
                or (source.document_id and source.association != "MATCHED")
                else fact.value,
                authority=fact.authority,
                relationship=fact.relationship,
            )
        )
    spans: dict[str, Span] = {}
    passages = []
    if brief.intent == "method":
        eligible = candidates(selection)
        if (
            not config.assistant_sections_reviewed
            or not 1 <= len(eligible) <= 2
            or len(hits) != len(eligible)
        ):
            return None
        for hit in hits:
            origin = eligible.pop(hit.document_id, None)
            doc = next((d for d in view.data.documents if d.id == hit.document_id), None)
            line = hit.text.partition("\n")[0]
            if (
                not origin
                or not doc
                or not doc.can_view
                or not doc.page_count
                or not 1 <= hit.page <= doc.page_count
                or doc.analysis_id != hit.analysis_id
                or hit.association != "MATCHED"
                or hit.reading.state != "NATIVE_TEXT"
                or not hit.whole_line
                or not METHOD.fullmatch(line)
            ):
                return None
            ref = sha256(f"{nonce}:passage:{len(spans)}".encode()).hexdigest()[:16]
            spans[ref] = Span(
                origin.model_copy(update={"page": hit.page}), hit.start, hit.start + len(line)
            )
            passages.append(Passage(ref=ref, document=aliases[hit.document_id], text=line))
    payload = Context(
        **brief.model_dump(exclude={"observations"}),
        observations=observations,
        documents=documents,
        question=clean,
        passages=passages,
    )
    if len(aliases) > 4 or len(payload.model_dump_json().encode()) > config.assistant_context_bytes:
        return None
    return Prepared(payload, sources, spans)
