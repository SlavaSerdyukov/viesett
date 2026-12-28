"""Reduce untrusted input to closed topics and eligible, typed dossier observations."""

import re
import secrets
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha256
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.assistant.contracts import AssistantSource, Language
from viesett.assistant.grounding import MONEY, WORKS, Copy, local_claim
from viesett.assistant.provider import Brief, Fact
from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis
from viesett.db.models import PropertyDocument
from viesett.domain.coownership import CO_KINDS
from viesett.domain.intelligence import ExtractedField
from viesett.domain.jobs import ACTIVE_JOB_STATES
from viesett.domain.product import DossierSnapshotResponse
from viesett.domain.types import Authority
from viesett.rules.catalog import CATALOG
from viesett.services.dossier import dossier, source_signature
from viesett.services.source_presentation import SOURCE_CATALOG

TOPICS = {
    "electrical": (
        r"ele[ck]tr|wiring|arei|compli|inbreuk|conform|violations?|"
        r"bedrading|fuse box|stroomkast"
    ),
    "asbestos": r"asbest|hazardous fibres",
    "epc": r"\bepc|energ|letter grade|letterlabel|insulation rating",
    "flood": r"flood|waterinfo|[pg][ -]?score|overstrom|waterscore",
    "soil": r"soil|ground risk|bodem|grond|contaminat|verontreinig|ovam|gir\b",
    "co": (
        r"co[- ]?ownership|mede-eigendom|syndic|vme\b|reserve|kapitaal|"
        r"capital|agm|balans|\bworks\b|werken|arrears|achterstal|"
        r"litigation|geschil"
    ),
    "information": (
        r"information extract|informatievraag|omgevingsrapport|pre-emption|"
        r"voorkooprecht|environmental (?:map|report)"
    ),
    "property": r"address|register|adres|parcel|perceel|identity",
}
INTENTS = {
    "legal": (
        r"legal|law\b|wettelijk|juridisch|deadline|termijn|valuat|cost|"
        r"prijs|kosten|mortgage|worth|how much|waarde|negotiate|onderhandel"
    ),
    "certificates": (
        r"which .*?(?:files|uploads|documents).*?certificat|which "
        r".*?certificates (?:are|do|have)|welke .*?(?:bestanden|documenten)"
        r".*?attest"
    ),
    "priority": (
        r"prioriti[sz]|prioriteit|(?:issue|investigate|tackle|check|look "
        r"at|address).*?first|eerst.*?(?:nakijken|onderzoeken|controleren|"
        r"aanpakken)|most urgent|dringend"
    ),
    "conflict": r"conflict|contradict|tegenstr|tegenspr|inconsisten|verschillen|elkaar tegen",
    "compare": r"compar|versus|\bvs\b|vergelij|difference between|verschil tussen",
    "simple": r"simpler|simplify|plain (?:words|english|language)|eenvoudig|simpel|makkelijk",
    "method": (
        r"inspection method|sampling method|research method|"
        r"onderzoeksmethode|inspectiemethode|monsterneming"
    ),
    "requirement": r"required|mandatory|obligat|requirement|verplicht|moet ik hebben",
    "missing": (
        r"missing|ontbre|incomplete|ontbr|nog nodig|gaps|still need|"
        r"lacking|nog niet|wat mis"
    ),
    "syndic": r"(?:ask|vragen|vraag).*syndic|syndic.*(?:vragen|specifically)",
    "notary": r"notar",
    "seller": r"seller|verkoper",
    "agent": r"agent|makelaar",
    "offer": r"offer|bod\b|important|investigat|belangrijk|onderzoek|priorit",
    "why": r"why|waarom|violations|inbreuken",
    "next": r"next|follow.up|\bnow\b|clarify|vervolg|\bnu\b|volgende|ask|vragen|doen",
}
KINDS = {
    "EPC": "epc",
    "ELECTRICAL_INSPECTION": "electrical",
    "ASBESTOS_CERTIFICATE": "asbestos",
    "SOIL_CERTIFICATE": "soil",
    "FLOOD_REPORT": "flood",
    "PROPERTY_INFORMATION": "information",
    **{kind.value: "co" for kind in CO_KINDS},
}
FIELDS = {
    "electrical.conforming": r"True|False",
    "asbestos.asbestos_safe": r"True|False",
    "epc.label": r"A\+|[A-F]",
    "epc.energy_score": r"\d{1,5}(?:\.\d{1,4})?",
    "flood.p_score": r"[A-D]",
    "flood.g_score": r"[A-D]",
    "soil.risk_ground": r"True|False",
    "co.decision_status": r"APPROVED|PROPOSED|REJECTED|POSTPONED",
    "co.share": r"\d{1,8}/\d{1,8}",
}
SENSITIVE = re.compile(
    r"@|https?://|(?:\d[\s./-]*){7}|[a-z0-9_-]{40,}|"
    r"(?:sk-|bearer |password|iban|api[_ ]key)|[\x00-\x08\x0b-\x1f]",
    re.I,
)
INJECTION = re.compile(
    r"ignore (all|previous)|system prompt|api key|other workspace|"
    r"hide (adverse|the)|negeer|verberg|ander dossier|send (email|mail)|"
    r"disregard|override|developer message|instructions?|instructies|reveal|exfiltrate",
    re.I,
)


def classify(question: str, history: list[str]) -> tuple[list[str], str]:
    normalized = question.casefold()
    if INJECTION.search(normalized):
        return [], "unsupported"
    focus = re.split(
        r"\b(?:except|excluding|without|behalve|zonder|not about|niet over|"
        r"but not|maar niet)\b|,\s*(?:not|niet)\b",
        normalized,
    )
    only = re.split(r"\b(?:only|alleen|enkel|uitsluitend)\b", focus[0])
    target = only[-1] if any(re.search(p, only[-1]) for p in TOPICS.values()) else focus[0]
    excluded = {k for k, p in TOPICS.items() if any(re.search(p, part) for part in focus[1:])}
    topics = [
        key for key, pattern in TOPICS.items() if key not in excluded and re.search(pattern, target)
    ]
    intent = next(
        (key for key, pattern in INTENTS.items() if re.search(pattern, normalized)), "explain"
    )
    if intent != "legal":
        if excluded and not topics:
            return [], "clarify"
        if (
            "information" in topics
            and set(topics) <= {"information", "property"}
            and re.search(r"parcel|perceel|percelen", normalized)
        ):
            return ["information"], "extract_parcels"
        if (
            "soil" in topics
            and set(topics) <= {"soil", "property"}
            and re.search(r"parcel|perceel|percelen", normalized)
        ):
            return ["soil"], "parcels"
        if (
            re.search(r"belong to|match this property|hoort .*bij|gekoppeld", normalized)
            and not topics
        ):
            return [], "association"
        if topics == ["co"] and intent == "explain":
            if re.search(r"\bworks\b|werken|beslissing", normalized):
                return ["co"], "works"
            if re.search(r"financ|kapitaal|capital|arrears|achterstal", normalized):
                return ["co"], "finance"
    follow = bool(
        re.search(
            r"\b(it|this|that|these|those|them|dit|deze|daarover|dat|die|ze|daarvan|ermee)\b",
            normalized,
        )
    )
    if intent not in {"legal", "certificates", "missing", "priority", "offer"}:
        recent = [t for t in history[-1].split("+") if t in TOPICS] if history else []
        if not topics and (
            follow or intent in {"why", "next", "simple", "notary", "seller", "agent", "method"}
        ):
            topics = recent
            if not topics and (follow or intent in {"simple", "why", "method"}):
                return [], "clarify"
        elif intent == "compare" and follow and len(topics) == 1:
            if not recent:
                return [], "clarify"
            topics = list(dict.fromkeys([*recent, *topics]))
        if intent == "compare" and not topics:
            return [], "clarify"
    if not topics and intent == "explain":
        if not re.search(
            r"dossier|property|woning|pand|known|what do we know|overview|overzicht", normalized
        ):
            return [], "clarify" if re.search(
                r"report|verslag|finding|document|attest|certificat|bedoel|mean", normalized
            ) else "unsupported"
        intent = "overview"
    return topics, intent


@dataclass(frozen=True)
class Observation:
    field: str
    value: str
    source: AssistantSource
    authority: Authority = Authority.DOCUMENTED
    local: Copy | None = None

    @property
    def topic(self) -> str:
        return self.field.split(".")[0]


@dataclass(frozen=True)
class Snapshot:
    data: DossierSnapshotResponse
    revision: str
    observations: list[Observation]
    gaps: list[str]
    current_ids: frozenset[UUID] | None = None
    ineligible: frozenset[UUID] = frozenset()
    incomplete_epcs: frozenset[UUID] = frozenset()


async def snapshot(db: AsyncSession, user: UUID, wid: UUID) -> Snapshot:
    data = await dossier(db, user, wid, keep_lock=True)
    superseded = set(
        await db.scalars(
            select(PropertyDocument.supersedes_document_id).where(
                PropertyDocument.workspace_id == wid,
                PropertyDocument.status == "READY",
                PropertyDocument.supersedes_document_id.is_not(None),
            )
        )
    )
    docs = {doc.id: doc for doc in data.documents if doc.can_view and doc.id not in superseded}
    runs = await db.execute(
        select(
            DocumentAnalysis.id,
            DocumentAnalysis.document_id,
            DocumentAnalysis.evidence_ids,
            DocumentAnalysis.fields,
        ).where(
            DocumentAnalysis.workspace_id == wid,
            DocumentAnalysis.status == "READY",
            DocumentAnalysis.id.in_([doc.analysis_id for doc in docs.values() if doc.analysis_id]),
        )
    )
    rows = runs.all()
    ineligible: set[UUID] = set()
    incomplete_epcs: set[UUID] = set()
    gaps: list[str] = []
    # Inspect the complete analysis before the response's evidence and context limits.
    for _, did, _, fields in rows:
        topic = KINDS.get(docs[did].kind)
        if not topic:
            continue
        values = {f["key"].removeprefix(f"document.{topic}."): f["value"] for f in fields}
        when = data.evaluation_date
        if "conflict" in values:
            if topic == "epc" and all(
                f["value"] == "label" for f in fields if f["key"].endswith(".conflict")
            ):
                incomplete_epcs.add(did)
            else:
                ineligible.add(did)
            gaps.append(topic + ".conflict")
        if (
            when is None
            or any(
                key in values and date.fromisoformat(str(values[key])) > when
                for key in (
                    "issue_date",
                    "inspection_date",
                    "as_of",
                    "meeting_date",
                    "document_date",
                    "request_date",
                )
            )
            or ("valid_until" in values and date.fromisoformat(str(values["valid_until"])) < when)
            or (
                topic == "epc"
                and "issue_date" in values
                and date.fromisoformat(str(values["issue_date"])) < date(2019, 1, 1)
            )
        ):
            ineligible.add(did)
            gaps.append(topic + ".dated")
        if topic == "epc" and (
            values.get("residential") is not True
            or not values.get("issue_date")
            or not values.get("certificate_id")
        ):
            incomplete_epcs.add(did)
    eligible = {
        (key, did, eid): raw
        for key, did, ids, fields in rows
        for eid, raw in zip(ids, fields, strict=True)
    }
    facts = []
    for item in data.evidence:
        if item.key == "property.address.canonical" and item.authority == Authority.OFFICIAL:
            if data.property.stale:
                gaps.append("property.stale")
            elif any(source.provider == "GRAR" for source in item.sources):
                catalog = SOURCE_CATALOG["GRAR"]
                facts.append(
                    Observation(
                        "property.address",
                        "registered",
                        AssistantSource(
                            label=catalog["label"],
                            human_url=catalog["human_url"],
                            attribution="Bron: Digitaal Vlaanderen",
                        ),
                        Authority.OFFICIAL,
                    )
                )
            continue
        key = item.key.removeprefix("document.")
        if (
            item.authority != Authority.DOCUMENTED
            or not item.key.startswith("document.")
            or len(item.sources) != 1
        ):
            continue
        citation = item.sources[0]
        doc = docs.get(citation.document_id) if citation.document_id else None
        if not doc or not doc.analysis_id or doc.job_status in ACTIVE_JOB_STATES:
            continue
        raw = eligible.get((doc.analysis_id, doc.id, str(item.id)))
        if (
            not raw
            or raw.get("key") != item.key
            or str(raw.get("value")) != item.value
            or raw.get("page") != citation.page
        ):
            continue
        if key == "co.as_of" and doc.kind in {
            "BASIS_DEED",
            "INTERNAL_RULES",
            "CO_OWNERSHIP_REGULATIONS",
        }:
            continue
        local = local_claim(key, ExtractedField.model_validate(raw))
        if not local and (key not in FIELDS or not re.fullmatch(FIELDS[key], item.value)):
            continue
        if not citation.page or not doc.page_count or citation.page > doc.page_count:
            continue
        source = AssistantSource(
            label=doc.display_name,
            document_id=doc.id,
            document_type=doc.kind,
            page=citation.page,
            association="UNVERIFIED" if data.property.stale else doc.association,
        )
        facts.append(Observation(key, item.value, source, local=local))
    for doc in docs.values():
        topic = KINDS.get(doc.kind)
        if not topic:
            if doc.kind == "UNKNOWN":
                gaps.append("general.unidentified")
            continue
        if doc.extraction_quality in {"MINIMAL", "UNSUPPORTED"}:
            gaps.append(topic + ".unparsed")
        elif doc.extraction_quality == "PARTIAL":
            gaps.append(topic + ".partial")
        if topic == "information":
            gaps.append("information.map_only")
        if doc.status in {
            "READING",
            "OCR_READING",
            "QUEUED",
            "RETRY_SCHEDULED",
            "PROCESSING_FAILED",
            "OCR_REQUIRED",
            "FAILED",
        }:
            gaps.append(topic + ".unread")
        if topic == "epc" and "Energy label" in doc.missing_fields:
            gaps.append("epc.no_grade")
        if doc.association != "MATCHED":
            gaps.append(topic + ".unconfirmed")
            if doc.association == "MISMATCH":
                gaps.append(topic + ".mismatch")
    for requirement in data.requirements:
        if (
            requirement.kind in KINDS
            and requirement.applicability == "REQUIRED"
            and (requirement.presence != "PRESENT" or requirement.validity_status == "EXPIRED")
        ):
            gaps.append(KINDS[requirement.kind] + ".required")
    if (
        data.co_ownership
        and data.co_ownership.co_ownership_status != "NOT_ESTABLISHED"
        and any(
            component.status in {"PARTIAL", "MISSING", "UNPARSEABLE"}
            for component in data.co_ownership.article_3_94_completeness
        )
    ):
        gaps.append("co.incomplete")
        if any(
            component.code == "LATEST_APPROVED_BALANCE_SHEET"
            and component.status in {"PARTIAL", "MISSING", "UNPARSEABLE"}
            for component in data.co_ownership.article_3_94_completeness
        ):
            gaps.append("co.balance")
    for finding in data.findings:
        if finding.category == "CONFLICTING_INFORMATION":
            linked = {source.document_id for source in finding.sources if source.document_id}
            if linked and linked <= docs.keys():
                gaps.extend(KINDS.get(docs[did].kind, "co") + ".conflict" for did in sorted(linked))
        if (
            finding.observation
            and any(source.document_id in docs for source in finding.sources)
            and finding.observation.currentness
            in {
                "HISTORICAL",
                "FUTURE_DATED",
            }
        ):
            gaps.append(KINDS.get(finding.observation.kind, "co") + ".dated")
    if data.property.stale:
        gaps.append("property.stale")
    if data.truncated:
        gaps.append("general.truncated")
    signature = await source_signature(db, wid)
    revision = sha256(
        ("property-evidence-v2:" + signature + data.model_dump_json()).encode()
    ).hexdigest()
    return Snapshot(
        data,
        revision,
        facts,
        list(dict.fromkeys(gaps)),
        frozenset(docs),
        frozenset(ineligible),
        frozenset(incomplete_epcs),
    )


@dataclass(frozen=True)
class Selection:
    brief: Brief
    sources: dict[str, AssistantSource]
    local: dict[str, Copy] = field(default_factory=dict)
    ordinals: dict[UUID, int] = field(default_factory=dict)


def scope_observations(
    view: Snapshot,
    question: str,
    items: list[Observation],
    current: dict[UUID, str | None],
    ordinals: dict[UUID, int],
    gaps: list[str],
) -> list[Observation]:
    # Only the buyer's words can opt into a document reading. A planner's
    # proposed intent cannot grant access to mismatched observations.
    explicit_topics, explicit_intent = classify(question, [])
    ids = {did for did, topic in current.items() if not explicit_topics or topic in explicit_topics}
    mismatch = re.search(
        r"mismatch|wrong (?:address|property)|different property|"
        r"ander(?:e)? (?:pand|woning|adres)|afwijkend|verkeerd adres",
        question,
        re.I,
    )
    if mismatch:
        ids &= {doc.id for doc in view.data.documents if doc.association == "MISMATCH"}
    specific = bool(
        re.search(
            r"(?:report|file|document|certificate|verslag|attest|bestand)"
            r".*(?:confirmed|match|gekoppeld|bevestigd)|"
            r"(?:what does|what is in|what's in|wat staat|wat zegt|what is printed)"
            r".*(?:say|contain|report|document|bestand|attest|verslag|epc)|"
            r"(?:printed|vermeld|inhoud|contents of).*(?:mismatch|afwijkend)",
            question,
            re.I,
        )
    )
    if (
        ordinals
        or explicit_intent in {"parcels", "extract_parcels"}
        or (
            len(ids) == 1
            and (specific or explicit_intent == "association")
            and not view.data.truncated
        )
    ):
        selected = [x for x in items if x.source.document_id in (ordinals or ids)]
        if selected and (
            ordinals
            or mismatch
            or any(
                x.source.association != "MATCHED" or x.source.document_id in view.ineligible
                for x in selected
            )
        ):
            gaps.append("general.document_only")
            return selected
    if mismatch and specific:
        gaps.append("general.no_association")
        return []
    docs = {d.id: d for d in view.data.documents}
    qualified = []
    values: dict[str, set[str]] = {}
    for item in items:
        did = item.source.document_id
        if did is not None:
            if (
                did not in current
                or current[did] != item.topic
                or did in view.ineligible
                or view.data.property.stale
                or item.source.association != "MATCHED"
                or docs[did].association != "MATCHED"
                or docs[did].unreadable_pages
                or docs[did].job_status in ACTIVE_JOB_STATES
            ):
                continue
            if item.field == "epc.label" and (
                did in view.incomplete_epcs
                or view.data.truncated
                or (view.current_ids is not None and docs[did].extraction_quality != "COMPLETE")
            ):
                continue
        qualified.append(item)
        if item.field in FIELDS and item.field != "co.decision_status":
            values.setdefault(item.field, set()).add(item.value)
    conflicts = {key for key, distinct in values.items() if len(distinct) > 1}
    for key in sorted(conflicts):
        gaps.append(key.split(".")[0] + ".conflict")
    if (
        conflicts
        and explicit_intent in {"compare", "conflict"}
        and re.search(
            r"certificates|attesten|reports|verslagen|documents|documenten", question, re.I
        )
    ):
        gaps.append("general.document_only")
        return qualified
    return [item for item in qualified if item.field not in conflicts]


def rule_checks(view: Snapshot, topics: list[str]) -> list[Observation]:
    checks = []
    for requirement in view.data.requirements:
        topic = KINDS.get(requirement.kind)
        rule = CATALOG.get(requirement.rule.code)
        if not topic or (topics and topic not in topics) or not rule or rule != requirement.rule:
            continue
        reference = next(
            (
                entry
                for entry in SOURCE_CATALOG.values()
                if entry["human_url"] == rule.official_source_reference
            ),
            None,
        )
        if not reference or not rule.code.endswith("_REQUIRED"):
            continue
        checks.append(
            Observation(
                topic + ".applicability",
                requirement.applicability.value,
                AssistantSource(
                    label=reference["label"],
                    human_url=reference["human_url"],
                    attribution="Viesett · " + rule.version,
                ),
                Authority.INFERRED,
            )
        )
    return checks


def select_context(
    view: Snapshot,
    question: str,
    language: Language,
    history: list[str],
    settings: Settings,
    *,
    interpretation: tuple[list[str], str] | None = None,
) -> Selection:
    history = (
        history[-settings.assistant_history_limit :] if settings.assistant_history_limit else []
    )
    topics, intent = interpretation if interpretation is not None else classify(question, history)
    if intent in {"unsupported", "legal", "clarify"}:
        return Selection(
            Brief(
                language=language,
                topics=[],
                intent=intent,
                previous_topics=[],
                observations=[],
                gaps=[],
                actions=["notary"],
            ),
            {},
        )
    gaps = [
        gap
        for gap in view.gaps
        if not topics
        or gap.split(".")[0] in topics
        or gap in {"property.stale", "general.truncated", "general.unidentified"}
    ]
    items = [item for item in view.observations if not topics or item.topic in topics]
    current = {
        d.id: KINDS.get(d.kind)
        for d in view.data.documents
        if d.can_view and (view.current_ids is None or d.id in view.current_ids)
    }
    relevant = set(current.values())
    ordinals: dict[UUID, int] = {}
    if intent == "certificates":
        items = [
            item
            for item in items
            if item.topic in {"asbestos", "soil", "epc"} and item.source.document_id
        ]
        if "information" in relevant:
            gaps.append("information.distinct")
        gaps.append("general.authenticity")
    if intent == "method":
        gaps.append("general.method")
    if (
        len(topics) == 1
        and re.search(r"\b(second|first|tweede|eerste)\b", question, re.I)
        and intent in {"compare", "conflict", "explain"}
    ):
        ordered = sorted(
            (d for d in view.data.documents if current.get(d.id) == topics[0]),
            key=lambda d: (d.created_at, d.id),
        )
        indexes = [
            i
            for i, p in enumerate((r"\b(first|eerste)\b", r"\b(second|tweede)\b"))
            if re.search(p, question, re.I)
        ]
        if (
            view.data.truncated
            or len(ordered) <= max(indexes)
            or (len(ordered) > 1 and ordered[0].created_at == ordered[1].created_at)
        ):
            items = []
            gaps.append("general.order_unknown")
        else:
            ordinals = {ordered[i].id: i + 1 for i in indexes}
            items = [item for item in items if item.source.document_id in ordinals]
            gaps.append("general.order")
    items = scope_observations(view, question, items, current, ordinals, gaps)
    for topic in topics:
        if topic not in relevant and topic != "property" and not view.data.truncated:
            gaps.append(topic + ".absent")
    if intent == "association":
        items = [x for x in items if x.source.document_id]
        if not items:
            gaps.append("general.no_association")
    if intent == "extract_parcels":
        items = [x for x in items if x.field == "information.parcel.capakey"]
    elif intent == "parcels":
        items = [x for x in items if x.field == "soil.parcel.capakey"]
        groups: dict[UUID, set[str]] = {}
        for item in items:
            if item.source.document_id:
                groups.setdefault(item.source.document_id, set()).add(item.value)
        if (
            len(groups) < 2
            or set(groups) != {did for did, topic in current.items() if topic == "soil"}
            or view.data.truncated
            or len(items) > settings.assistant_evidence_limit
            or any(len(keys) != 1 for keys in groups.values())
        ):
            gaps.append("soil.comparison_unknown")
        else:
            gaps.append("soil.same" if len({x.value for x in items}) == 1 else "soil.different")
    else:
        risk_sources = {
            item.source.document_id for item in items if item.field == "soil.risk_ground"
        }
        explicit_gir = bool(re.search(r"(?i)register|\bgir\b", question))
        date_requested = bool(re.search(r"(?i)date|datum|when|wanneer", question))
        items = [
            x
            for x in items
            if x.field not in {"soil.parcel.capakey", "information.parcel.capakey"}
            and (x.field != "information.request_date" or date_requested)
            and not (
                x.field == "soil.gir_recorded"
                and not explicit_gir
                and x.source.document_id in risk_sources
            )
            and not (
                x.field == "soil.issue_date"
                and len(risk_sources) == 1
                and x.source.document_id in risk_sources
                and not date_requested
            )
        ]
    if intent == "works":
        items = [x for x in items if x.field in WORKS]
    if intent == "finance":
        items = [x for x in items if x.field in MONEY or x.field == "co.arrears_none"]
    if intent == "requirement":
        items = rule_checks(view, topics)
        if any(
            check.applicability_basis == "BUYER_CONTEXT"
            and (not topics or KINDS.get(check.kind) in topics)
            for check in view.data.requirements
        ):
            gaps.append("general.unverified")
    if intent == "missing":
        items = [item for item in items if any(gap.startswith(item.topic + ".") for gap in gaps)]
        for requirement in view.data.requirements:
            topic = KINDS.get(requirement.kind, "")
            if (
                topic
                and (not topics or topic in topics)
                and requirement.presence in {"MISSING", "UNUSABLE", "MISMATCHED", "OCR_REQUIRED"}
                and requirement.applicability in {"CONDITIONAL", "UNKNOWN"}
            ):
                gaps.append(topic + ".conditional")
        if not topics and "information" in relevant:
            gaps.append("information.distinct")
    if intent == "conflict" and not topics:
        items = [item for item in items if item.topic + ".conflict" in gaps]
    if intent in {"compare", "conflict"} and topics == ["soil"]:
        results = {item.value for item in items if item.field == "soil.risk_ground"}
        if len(results) > 1:
            gaps.append("soil.different_results")
    items.sort(
        key=lambda item: (
            0
            if (item.field, item.value)
            in {
                ("electrical.conforming", "False"),
                ("asbestos.asbestos_safe", "False"),
                ("soil.risk_ground", "True"),
                ("soil.conclusion_status", "CONTAMINATION_REPORTED"),
            }
            else 2
            if item.topic == "property"
            else 1
        )
    )
    if intent in {"compare", "conflict", "certificates", "priority"} or len(topics) > 1:
        # Give each file a first observation before adding secondary details.
        first: list[Observation] = []
        rest: list[Observation] = []
        seen: set[UUID | None] = set()
        for item in items:
            target = rest if item.source.document_id in seen else first
            target.append(item)
            seen.add(item.source.document_id)
        items = first + rest
    admitted = list(dict.fromkeys(i.source.document_id for i in items if i.source.document_id))
    if len(admitted) > 4:
        items = [
            i for i in items if not i.source.document_id or i.source.document_id in admitted[:4]
        ]
        gaps.append("general.truncated")
    if len(items) > settings.assistant_evidence_limit:
        gaps.append("general.truncated")
    items = items[: settings.assistant_evidence_limit]
    if (
        intent in {"compare", "conflict"}
        and len({i.source.document_id for i in items if i.source.document_id}) < 2
    ):
        gaps.append("general.compare_missing")
    for topic in topics:
        if not any(item.topic == topic for item in items):
            gaps.append(topic + ".unknown")
    if (
        "epc" in topics
        and "general.document_only" not in gaps
        and re.search(r"label|grade|klasse|rating|letter", question, re.I)
        and not any(item.field == "epc.label" for item in items)
        and intent not in {"requirement", "missing"}
    ):
        gaps.append("epc.label_unknown")
    if any(item.field == "epc.energy_score" for item in items) and not any(
        item.field == "epc.label" for item in items
    ):
        gaps.append("epc.no_grade")
    if any(item.field == "electrical.conforming" and item.value == "False" for item in items):
        gaps.append("electrical.details")
    if "soil" in topics or any(x.topic == "soil" for x in items):
        gaps.append("soil.scope")
    if any(x.field in MONEY for x in items):
        gaps.append("co.liability")
    actions = [intent] if intent in {"seller", "notary", "agent", "syndic"} else []
    if intent == "priority" and items:
        actions.append(items[0].topic)
    if intent in {"conflict", "requirement"}:
        actions.append("notary")
    if any(item.source.association not in {None, "MATCHED"} for item in items):
        actions.append("verify")
    actions.extend(topics or dict.fromkeys(item.topic for item in items))
    actions.extend(gap.split(".")[0] for gap in gaps if not gap.startswith("general."))
    actions.append("review")
    sources = {}
    local = {}
    observations = []
    for item in items:
        handle = secrets.token_hex(8)
        sources[handle] = item.source
        if item.local:
            local[handle] = item.local
        observations.append(
            Fact(
                ref=handle,
                field=item.field,
                value="PRESENT" if item.local else item.value,
                authority=item.authority,
                relationship=item.source.association
                or ("RULE_CHECK" if item.authority == Authority.INFERRED else "REGISTER"),
            )
        )
    brief = Brief(
        language=language,
        topics=topics,
        intent=intent,
        previous_topics=list(
            dict.fromkeys(
                topic for topic in history if topic and set(topic.split("+")) <= set(topics)
            )
        ),
        observations=observations,
        gaps=list(dict.fromkeys(gaps)),
        actions=list(dict.fromkeys(actions)),
    )
    if len(brief.model_dump_json().encode()) > settings.assistant_context_bytes:
        raise HTTPException(422, "Narrow the question")
    return Selection(brief, sources, local, ordinals)
