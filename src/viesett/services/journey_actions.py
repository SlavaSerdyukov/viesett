"""Organize the existing product projection. No eligibility or due-diligence rules live here."""

import json
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from viesett.domain.journey import Action
from viesett.domain.product import (
    CitationResponse,
    DossierSnapshotResponse,
    FindingResponse,
    QuestionResponse,
)
from viesett.domain.schemas import DraftCreate
from viesett.domain.types import DocumentKind
from viesett.domain.workflow import Kind, Recipient, Stage, Status
from viesett.services.drafts import CO_COMPONENT_LABELS, generate_request

Pair = tuple[str, str]
DOCS = {
    "SOIL_CERTIFICATE": ("soil certificate", "bodemattest"),
    "EPC": ("EPC", "EPC"),
    "ASBESTOS_CERTIFICATE": ("asbestos certificate", "asbestattest"),
    "ELECTRICAL_INSPECTION": ("electrical report", "elektrisch keuringsverslag"),
    "FLOOD_REPORT": ("Waterinfo report", "Waterinfo-rapport"),
    "PROPERTY_INFORMATION": ("property information extract", "vastgoedinformatie"),
}
VARIANTS = {
    "PRIVATE_UNIT": ("private unit", "privatieve delen"),
    "COMMON_PARTS": ("common parts", "gemeenschappelijke delen"),
    "COMMONLY_USED_PARTS": ("shared use", "gezamenlijk gebruikte delen"),
}
QUESTIONS = {
    "electrical-conclusion": (
        "Confirm the electrical inspection result",
        "Bevestig het besluit van de elektrische keuring",
    ),
    "electrical-works": ("Ask about electrical repairs", "Vraag naar elektrische herstellingen"),
    "electrical-purpose": ("Check the inspection purpose", "Controleer het doel van de keuring"),
    "electrical-transfer": ("Clarify the sale inspection", "Bespreek de verkoopkeuring"),
    "epc-transfer": ("Check the renovation conditions", "Controleer de renovatievoorwaarden"),
    "asbestos-measures": ("Ask about asbestos measures", "Vraag naar asbestmaatregelen"),
    "asbestos-conflict": (
        "Resolve conflicting asbestos reports",
        "Vergelijk de strijdige asbestattesten",
    ),
    "asbestos-certificate": ("Check the asbestos certificate", "Controleer het asbestattest"),
    "soil-transfer": (
        "Check the soil certificate requirement",
        "Vraag wanneer een bodemattest nodig is",
    ),
    "soil-risk": ("Clarify the risk-ground statement", "Bespreek de vermelding van risicogrond"),
    "soil-certificate": ("Request the soil certificate", "Vraag het bodemattest op"),
    "flood-identity": (
        "Confirm the Waterinfo report match",
        "Controleer of het Waterinfo-rapport bij dit pand hoort",
    ),
}
ROLES: dict[str, Recipient] = {
    "SELLER": "SELLER",
    "SYNDIC": "SYNDIC",
    "AGENT": "AGENT",
    "NOTARY": "NOTARY",
}
CLOSED = {"COMPLETED", "DISMISSED"}


def digest(*values: object) -> str:
    return sha256(
        json.dumps(values, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()


def identity(data: DossierSnapshotResponse) -> str:
    p = data.property
    return digest(
        p.address_id,
        p.unit_id,
        sorted(p.parcels),
        p.box,
        (p.address or p.query) if not p.address_id else None,
    )


def options(kind: Kind, status: Status) -> list[Status]:
    if status in CLOSED:
        return [status, "OPEN"]
    choices: list[Status] = ["OPEN", "IN_PROGRESS"]
    if kind in {"REQUEST", "QUESTION", "ASSOCIATION", "COPY", "ISSUE", "CONFLICT"}:
        choices.extend(["REQUESTED", "AWAITING"])
    return [*choices, "COMPLETED", "DISMISSED"]


@dataclass
class Suggestion:
    action: Action
    basis: str
    dependencies: list[UUID]


def finding_basis(f: FindingResponse) -> str:
    return digest(
        f.code, f.category, f.severity, f.title, f.explanation, f.rule_version, f.observation
    )


def question_origin(q: QuestionResponse) -> str:
    code, _, detail = q.key.partition(":")
    # These catalogue keys may contain volatile evidence row IDs. Keep the
    # current deep link but anchor tracking to the actual document and pages.
    if code == "CO_GOVERNANCE_RESTRICTION" or (
        code == "CO_CAPITAL_CALL_RESPONSIBILITY" and detail.startswith("[")
    ):
        pages = sorted({(str(s.document_id), s.page or 0) for s in q.sources if s.document_id})
        if pages:
            return "question:" + code + ":" + digest(pages)[:32]
    return "question:" + q.key


def question_copy(q: QuestionResponse) -> Pair:
    if q.question_text_nl:
        return q.question_text, q.question_text_nl
    if q.target_role == "NOTARY":
        nl = (
            "Welke privatieve kavel en aanhorigheden horen bij deze aankoop?"
            if q.key.startswith("UNIT_CONSISTENCY:")
            else "Wat is het bereik en de uitwerking van deze beperking voor mijn kavel?"
            if q.key.startswith("CO_GOVERNANCE_RESTRICTION:")
            else "Welke verdeelsleutel geldt en wie draagt deze kosten volgens de "
            "overdrachtsafspraken en de timing van artikel 3.94?"
        )
    else:
        subject = {
            "ADDRESS_CONSISTENCY": "het afwijkende adres in de documenten",
            "UNIT_CONSISTENCY": "de identificatie van de privatieve kavel",
            "PARCEL_CONSISTENCY": "het verschil in perceelnummers",
            "CO_OWNERSHIP_IDENTITY_CONSISTENCY": "de identiteit van de VME",
            "RESERVE_CAPITAL_AMOUNT_CONSISTENCY": "de bedragen van het reservekapitaal",
            "WORKING_CAPITAL_AMOUNT_CONSISTENCY": "de bedragen van het werkkapitaal",
            "CAPITAL_CALL_CONSISTENCY": "de afwijkende bedragen van de kapitaaloproep",
            "AGM_WORK_VS_CAPITAL_CALL": "de kapitaaloproep en de goedgekeurde werken",
            "AGM_WORK_VS_SYNDIC_INFO": "de verschillende informatie over de geplande werken",
            "CO_PLANNED_WORK_REVIEW": "het budget voor de goedgekeurde werken",
            "CO_PENDING_LITIGATION": "de stand van de lopende rechtszaak",
            "BE_RESERVE_CAPITAL_CONTRIBUTION": "de jaarlijkse bijdrage aan het reservekapitaal",
        }.get(q.key.partition(":")[0], "de ontbrekende gegevens over de mede-eigendom")
        nl = f"Kunt u {subject} toelichten en de bijbehorende stukken bezorgen?"
    return q.question_text, nl


def suggestions(
    data: DossierSnapshotResponse, signatures: dict[UUID, str], superseded: set[UUID]
) -> dict[str, Suggestion]:
    result: dict[str, Suggestion] = {}
    prop = data.property
    subject = identity(data)
    docs = {d.id: d for d in data.documents if d.id not in superseded}
    findings = {f.id: f for f in data.findings}
    covered: set[UUID] = set()
    consumed: set[str] = set()

    def add(
        kind: Kind,
        stage: Stage,
        origin: str,
        title: Pair,
        reason: Pair,
        priority: int,
        *,
        recipient: Recipient = "BUYER",
        sources: list[CitationResponse] | None = None,
        question: QuestionResponse | None = None,
        related: list[FindingResponse] | None = None,
        message: Pair | None = None,
        material: object = None,
        refs: list[UUID] | None = None,
        requested_kind: str | None = None,
        discriminator: str = "",
    ) -> None:
        relevant = related or []
        links = list(sources or [])
        if question:
            consumed.add(question.key)
            message = (
                message
                if message and question.key.startswith("ARTICLE_3_94_PACKAGE_COMPLETENESS:")
                else question_copy(question)
            )
            recipient = ROLES[question.target_role]
            links.extend(question.sources)
            relevant.extend(findings[i] for i in question.finding_ids if i in findings)
        for f in relevant:
            links.extend(f.sources)
            covered.add(f.id)
        if requested_kind:
            # A finding can also cite inputs used to establish applicability.
            # Only a copy of the requested kind can illustrate its coverage.
            links = [
                s
                for s in links
                if s.kind == "RULE_AUTHORITY"
                or (
                    s.document_id is not None
                    and s.document_id in docs
                    and docs[s.document_id].kind == requested_kind
                )
            ]
        unique = {
            (s.document_id, s.page, s.kind, s.uri, s.label): s
            for s in links
            if not s.document_id or (s.document_id in docs and docs[s.document_id].can_view)
        }
        ids = sorted({s.document_id for s in unique.values() if s.document_id} | set(refs or []))
        key = "sys_" + digest(data.workspace.id, kind, origin, discriminator)[:32]
        basis = digest(
            subject,
            prop.stale if kind == "IDENTITY" else None,
            kind,
            recipient,
            material,
            message,
            sorted({finding_basis(f) for f in relevant}),
            [(i, signatures.get(i)) for i in ids],
        )
        result[key] = Suggestion(
            Action(
                key=key,
                kind=kind,
                stage=stage,
                recipient=recipient,
                origin=origin,
                title=title[0],
                title_nl=title[1],
                reason=reason[0],
                reason_nl=reason[1],
                request=message[0] if message else None,
                request_nl=message[1] if message else None,
                question_key=question.key if question else None,
                finding_ids=list(dict.fromkeys(f.id for f in relevant)),
                sources=list(unique.values())[:12],
                options=options(kind, "OPEN"),
                priority=priority,
            ),
            basis,
            ids,
        )

    if prop.status != "RESOLVED" or prop.stale:
        add(
            "IDENTITY",
            "DISCOVERY",
            "property",
            ("Confirm the property", "Controleer het pand"),
            (
                "Check the address, unit and parcels in Overview.",
                "Controleer adres, eenheid en percelen in het overzicht.",
            ),
            0,
            material=prop.status,
        )
    if any(c.code == "PURCHASE_INTENT" for c in data.context_questions):
        add(
            "CONTEXT",
            "DISCOVERY",
            "PURCHASE_INTENT",
            ("Confirm your purchase context", "Bevestig je aankoopcontext"),
            (
                "Your plans help identify which document checks apply.",
                "Je plannen helpen bepalen welke documentcontroles gelden.",
            ),
            1,
        )
    for r in data.requirements:
        if r.applicability != "REQUIRED" or (
            r.presence == "PRESENT" and r.validity_status != "EXPIRED"
        ):
            continue
        kind = r.kind.value
        name, nl = DOCS.get(kind, ("document", "document"))
        msg = tuple(
            generate_request(
                DraftCreate(requested_document_types=[DocumentKind(kind)], language=language)
            )[1]
            for language in ("en", "nl")
        )
        if r.variant in VARIANTS:
            v = VARIANTS[r.variant]
            name += f" · {v[0]}"
            nl += f" · {v[1]}"
            msg = (msg[0] + " (" + v[0] + ")", msg[1] + " (" + v[1] + ")")
        q = next(
            (
                x
                for x in data.questions
                if (kind == "SOIL_CERTIFICATE" and x.key == "soil-certificate")
                or (kind == "EPC" and x.key.startswith("epc-copy:"))
                or (kind == "ELECTRICAL_INSPECTION" and x.key == "electrical-conclusion")
                or (
                    kind == "ASBESTOS_CERTIFICATE"
                    and x.key == "asbestos-certificate"
                    and x.key not in consumed
                )
            ),
            None,
        )
        related = [f for f in data.findings if f.code == r.rule.code]
        links = [s for e in data.evidence if e.id in r.evidence_ids for s in e.sources]
        gap = (
            (
                "No usable copy for this check yet.",
                "Er is nog geen bruikbare kopie voor deze controle.",
            )
            if r.presence == "MISSING"
            else (
                "A supplied file does not meet the current check. Review the document details.",
                "De kopie voldoet nog niet aan deze controle. Bekijk de documentdetails.",
            )
        )
        add(
            "REQUEST",
            "COLLECTION",
            r.rule.code,
            (f"Request the {name}", f"Vraag het {nl} op"),
            gap,
            3,
            recipient="SELLER",
            question=q,
            related=related,
            sources=links,
            refs=r.document_ids,
            requested_kind=kind,
            message=(msg[0], msg[1]),
            material=(
                r.rule.version,
                r.applicability_basis,
                r.presence,
                r.validity_status,
                sorted(r.missing_parcels),
            ),
        )
    co = data.co_ownership
    if co and co.co_ownership_status != "NOT_ESTABLISHED":
        for component in co.article_3_94_completeness:
            if component.status in {"PRESENT", "EXPLICIT_NONE", "NOT_APPLICABLE"}:
                continue
            en = CO_COMPONENT_LABELS["en"][component.code]
            nl_label = CO_COMPONENT_LABELS["nl"][component.code]
            periods = (
                ", ".join(f"{p.start} – {p.end}" for p in component.coverage.gaps)
                if component.coverage
                else ""
            )
            suffix = " (" + periods + ")" if periods else ""
            add(
                "REQUEST",
                "COLLECTION",
                component.code,
                ("Request the " + en, "Vraag de volgende informatie op · " + nl_label),
                (
                    "The co-ownership file is incomplete.",
                    "Het dossier van de mede-eigendom is onvolledig.",
                ),
                5,
                recipient="SYNDIC",
                question=next(
                    (
                        x
                        for x in data.questions
                        if x.key == "ARTICLE_3_94_PACKAGE_COMPLETENESS:" + component.code
                    ),
                    None,
                ),
                related=[
                    f
                    for f in data.findings
                    if f.code == "ARTICLE_3_94_PACKAGE_COMPLETENESS"
                    and en.casefold() in f.title.casefold()
                ],
                message=(
                    f"Could you provide the {en}{suffix} for this property?",
                    f"Kunt u dit bezorgen voor het pand: {nl_label}{suffix}?",
                ),
                sources=[
                    s for e in data.evidence if e.id in component.evidence_ids for s in e.sources
                ],
                material=(component.status, component.rule_version, periods),
            )
    for doc in docs.values():
        if not doc.can_view or doc.status in {
            "QUEUED",
            "READING",
            "OCR_READING",
            "RETRY_SCHEDULED",
            "PENDING",
            "EXTRACTING",
        }:
            continue
        ref = CitationResponse(kind="DOCUMENT", label=doc.display_name, document_id=doc.id, page=1)
        n = DOCS.get(doc.kind, ("document", "document"))[1]
        if doc.association != "MATCHED" and doc.analysis_id and doc.kind != "UNKNOWN":
            q = next(
                (
                    x
                    for x in data.questions
                    if (
                        x.key == "flood-identity"
                        and any(s.document_id == doc.id for s in x.sources)
                    )
                    or x.key in {f"ADDRESS_CONSISTENCY:{doc.id}", f"UNIT_CONSISTENCY:{doc.id}"}
                ),
                None,
            )
            add(
                "ASSOCIATION",
                "REVIEW",
                "DOCUMENT_PROPERTY_ASSOCIATION",
                ("Confirm the match · " + doc.display_name, "Controleer de koppeling · " + n),
                (
                    "This document is not confirmed for the selected property.",
                    "Dit document is nog niet aan het gekozen pand gekoppeld.",
                ),
                2,
                recipient="AGENT",
                sources=[ref],
                question=q,
                related=[
                    f
                    for f in data.findings
                    if f.code
                    in {"DOCUMENT_PROPERTY_ASSOCIATION", "ADDRESS_CONSISTENCY", "UNIT_CONSISTENCY"}
                    and any(s.document_id == doc.id for s in f.sources)
                ],
                discriminator=str(doc.id),
                message=(
                    "Could you confirm the address and unit covered by this document?",
                    "Kunt u het adres en de eenheid van dit document bevestigen?",
                ),
            )
        if (
            doc.status
            in {
                "FAILED",
                "UNKNOWN",
                "OCR_REQUIRED",
                "UNPARSEABLE",
                "UNSUPPORTED_LAYOUT",
                "PROCESSING_FAILED",
            }
            or doc.unreadable_pages
        ):
            add(
                "COPY",
                "COLLECTION",
                "readable-copy",
                ("Check the copy · " + doc.display_name, "Controleer de kopie · " + n),
                (
                    "Check the type and readability. Retry processing or request a clearer copy.",
                    "Controleer type en leesbaarheid. Probeer opnieuw of vraag een betere kopie.",
                ),
                4,
                recipient="SELLER",
                sources=[ref],
                discriminator=str(doc.id),
                message=(
                    "Could you provide a clearer copy of the " + doc.display_name + "?",
                    f"Kunt u een duidelijkere kopie van dit document bezorgen ({n})?",
                ),
            )
    for q in data.questions:
        if q.key in consumed or q.key.startswith("ARTICLE_3_94_PACKAGE_COMPLETENESS:"):
            continue
        related = [
            f
            for f in data.findings
            if f.code == q.key.split(":")[0]
            and (not q.sources or any(s in f.sources for s in q.sources))
        ]
        related.extend(findings[i] for i in q.finding_ids if i in findings)
        conflict = any(f.category == "CONFLICTING_INFORMATION" for f in related)
        stage: Stage = "NOTARY" if q.target_role == "NOTARY" else "CLARIFICATIONS"
        text = question_copy(q)
        name_pair = QUESTIONS.get(
            q.key,
            ("Request a clearer EPC", "Vraag een duidelijker EPC")
            if q.key.startswith("epc-copy:")
            else (text[0], text[1]),
        )
        add(
            "CONFLICT" if conflict else "QUESTION",
            stage,
            question_origin(q),
            name_pair,
            (q.reason, "Bespreek dit open punt uit het dossier en vraag zo nodig bewijs."),
            4 if conflict or q.key == "electrical-works" else 6,
            question=q,
            related=related,
            material=q.template_version,
        )
    for f in data.findings:
        if (
            f.id in covered
            or f.severity == "INFO"
            or f.category not in {"CONFLICTING_INFORMATION", "DOCUMENTED_ISSUE"}
        ):
            continue
        conflict = f.category == "CONFLICTING_INFORMATION"
        add(
            "CONFLICT" if conflict else "ISSUE",
            "REVIEW",
            f.code,
            (
                f.title,
                "Bespreek de tegenstrijdigheid"
                if conflict
                else "Bespreek de vaststelling met een deskundige",
            ),
            (
                f.explanation,
                "Controleer de geciteerde bronnen en vraag een deskundige om toelichting.",
            ),
            2 if conflict else 4,
            related=[f],
            recipient="SPECIALIST",
            discriminator=digest(sorted(str(s.document_id) for s in f.sources if s.document_id)),
        )
    final: list[tuple[Kind, Stage, str, Pair, Pair, int]] = [
        (
            "REVIEW",
            "DECISION",
            "review",
            ("Review the open points", "Bekijk de open punten"),
            (
                "Compare documented issues, uncertainties and questions before deciding.",
                "Vergelijk vaststellingen, onzekerheden en vragen voor je beslist.",
            ),
            8,
        ),
        (
            "HANDOFF",
            "NOTARY",
            "handoff",
            ("Prepare the notary handoff", "Bereid het notarispakket voor"),
            (
                "Check the attachment list and select what you want to share.",
                "Controleer de lijst met bijlagen en kies wat je wilt delen.",
            ),
            9,
        ),
    ]
    for k, st, o, t, b, p in final:
        add(k, st, o, t, b, p, material=sorted(s.basis for s in result.values()), refs=list(docs))
    return result
