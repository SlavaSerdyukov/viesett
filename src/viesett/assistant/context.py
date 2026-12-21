"""Reduce untrusted input to closed topics and eligible, typed dossier observations."""

import re
import secrets
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.assistant.contracts import AssistantSource, Language
from viesett.assistant.provider import Brief, Fact
from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis
from viesett.db.models import PropertyDocument
from viesett.domain.product import DossierSnapshotResponse
from viesett.domain.types import Authority
from viesett.rules.catalog import CATALOG
from viesett.services.dossier import dossier, source_signature
from viesett.services.source_presentation import SOURCE_CATALOG

TOPICS = {
    "electrical": r"ele[ck]tr|wiring|arei|compli|inbreuk|conform|violations?",
    "asbestos": r"asbest",
    "epc": r"\bepc|energ|letter grade|letterlabel",
    "flood": r"flood|waterinfo|[pg][ -]?score|overstrom|waterscore",
    "soil": r"soil|ground risk|bodem|grond",
    "co": r"co[- ]?ownership|mede-eigendom|syndic|vme\b|reserve|kapitaal|capital|agm|balans",
    "property": r"address|register|adres|parcel|perceel|identity",
}
INTENTS = {
    "legal": r"legal|law\b|wettelijk|juridisch|deadline|termijn|valuat|cost|prijs|kosten|mortgage",
    "conflict": r"conflict|contradict|tegenstr|tegenspr|inconsisten|verschillen|elkaar tegen",
    "requirement": r"required|mandatory|obligat|requirement|verplicht|moet ik hebben",
    "missing": r"missing|ontbre|incomplete|ontbr|nog nodig|gaps",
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
    r"hide (adverse|the)|negeer|verberg|ander dossier|send (email|mail)",
    re.I,
)


def classify(question: str, history: list[str]) -> tuple[list[str], str]:
    normalized = question.casefold()
    if INJECTION.search(normalized):
        return [], "unsupported"
    topics = [key for key, pattern in TOPICS.items() if re.search(pattern, normalized)]
    intent = next(
        (key for key, pattern in INTENTS.items() if re.search(pattern, normalized)), "explain"
    )
    if (
        not topics
        and history
        and (
            intent in {"why", "next", "notary", "seller", "agent"}
            or re.search(r"\b(it|this|that|dit|daarover|dat)\b", normalized)
        )
    ):
        topics = history[-1].split("+")
    if not topics and intent == "explain":
        if not re.search(
            r"dossier|property|woning|pand|known|what do we know|overview|overzicht", normalized
        ):
            return [], "unsupported"
        intent = "overview"
    return topics, intent


@dataclass(frozen=True)
class Observation:
    field: str
    value: str
    source: AssistantSource
    authority: Authority = Authority.DOCUMENTED

    @property
    def topic(self) -> str:
        return self.field.split(".")[0]


@dataclass(frozen=True)
class Snapshot:
    data: DossierSnapshotResponse
    revision: str
    observations: list[Observation]
    gaps: list[str]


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
        select(DocumentAnalysis.id, DocumentAnalysis.evidence_ids).where(
            DocumentAnalysis.workspace_id == wid,
            DocumentAnalysis.status == "READY",
            DocumentAnalysis.id.in_([doc.analysis_id for doc in docs.values() if doc.analysis_id]),
        )
    )
    eligible = {key: set(ids) for key, ids in runs}
    facts = []
    gaps = []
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
            or key not in FIELDS
            or not re.fullmatch(FIELDS[key], item.value)
            or len(item.sources) != 1
        ):
            continue
        citation = item.sources[0]
        doc = docs.get(citation.document_id) if citation.document_id else None
        if (
            not doc
            or not doc.analysis_id
            or str(item.id) not in eligible.get(doc.analysis_id, set())
        ):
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
        facts.append(Observation(key, item.value, source))
    for doc in docs.values():
        topic = KINDS.get(doc.kind)
        if not topic:
            continue
        if doc.status in {
            "READING",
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
    revision = sha256((signature + data.model_dump_json()).encode()).hexdigest()
    return Snapshot(data, revision, facts, list(dict.fromkeys(gaps)))


@dataclass(frozen=True)
class Selection:
    brief: Brief
    sources: dict[str, AssistantSource]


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
    view: Snapshot, question: str, language: Language, history: list[str], settings: Settings
) -> Selection:
    history = (
        history[-settings.assistant_history_limit :] if settings.assistant_history_limit else []
    )
    topics, intent = classify(question, history)
    if intent in {"unsupported", "legal"}:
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
        or gap in {"property.stale", "general.truncated"}
    ]
    items = [item for item in view.observations if not topics or item.topic in topics]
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
        if any(
            requirement.presence == "MISSING"
            and requirement.applicability in {"CONDITIONAL", "UNKNOWN"}
            and (not topics or KINDS.get(requirement.kind) in topics)
            for requirement in view.data.requirements
        ):
            gaps.append("general.conditional")
    if intent == "conflict":
        items = [item for item in items if item.topic + ".conflict" in gaps]
    items.sort(
        key=lambda item: (
            0
            if (item.field, item.value)
            in {
                ("electrical.conforming", "False"),
                ("asbestos.asbestos_safe", "False"),
                ("soil.risk_ground", "True"),
            }
            else 2
            if item.topic == "property"
            else 1
        )
    )
    if len(items) > settings.assistant_evidence_limit:
        gaps.append("general.truncated")
    items = items[: settings.assistant_evidence_limit]
    for topic in topics:
        if not any(item.topic == topic for item in items):
            gaps.append(topic + ".unknown")
    if any(item.field == "epc.energy_score" for item in items) and not any(
        item.field == "epc.label" for item in items
    ):
        gaps.append("epc.no_grade")
    if any(item.field == "electrical.conforming" and item.value == "False" for item in items):
        gaps.append("electrical.details")
    actions = [intent] if intent in {"seller", "notary", "agent"} else []
    if intent in {"conflict", "requirement"}:
        actions.append("notary")
    if any(item.source.association not in {None, "MATCHED"} for item in items):
        actions.append("verify")
    actions.extend(topics or dict.fromkeys(item.topic for item in items))
    actions.extend(gap.split(".")[0] for gap in gaps if not gap.startswith("general."))
    actions.append("review")
    sources = {}
    observations = []
    for item in items:
        handle = secrets.token_hex(8)
        sources[handle] = item.source
        observations.append(
            Fact(
                ref=handle,
                field=item.field,
                value=item.value,
                authority=item.authority,
                relationship=item.source.association
                or ("RULE_CHECK" if item.authority == Authority.INFERRED else "REGISTER"),
            )
        )
    brief = Brief(
        language=language,
        topics=topics,
        intent=intent,
        previous_topics=[topic for topic in history if topic == "+".join(topics)],
        observations=observations,
        gaps=list(dict.fromkeys(gaps)),
        actions=list(dict.fromkeys(actions)),
    )
    if len(brief.model_dump_json().encode()) > settings.assistant_context_bytes:
        raise HTTPException(422, "Narrow the question")
    return Selection(brief, sources)
