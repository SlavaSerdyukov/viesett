from collections import Counter
from hashlib import sha256
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Executable

from viesett.db.intelligence_models import DocumentAnalysis, DocumentProcessingJob
from viesett.db.models import EvidenceItem, PropertyDocument
from viesett.db.product_models import DemoWorkspace
from viesett.db.property_models import PropertyResolution, PublicEnrichmentRun
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.information import LABELS as INFORMATION_LABELS
from viesett.document_intelligence.quality import assess_quality
from viesett.domain.coownership import CoSnapshot
from viesett.domain.intelligence import (
    AnalysisKind,
    Association,
    AssociationStatus,
    ExtractedField,
    Requirement,
)
from viesett.domain.jobs import ACTIVE_JOB_STATES, OPERATIONAL_FAILURES, JobStatus
from viesett.domain.product import (
    CitationResponse,
    CompletenessResponse,
    CoOwnershipSummaryResponse,
    DocumentSummaryResponse,
    DossierSnapshotResponse,
    EvidenceResponse,
    FindingResponse,
    PropertyView,
    QuestionResponse,
)
from viesett.domain.schemas import WorkspaceOut
from viesett.domain.types import DocumentStatus
from viesett.services.buyer_presentation import (
    association_note,
    document_action,
    document_name,
    finding_category,
    finding_text,
)
from viesett.services.buyer_questions import TEMPLATES, epc_request, request
from viesett.services.coownership import refresh_if_present
from viesett.services.document_analysis import (
    analysis_operational_reason,
    analysis_outdated,
    unreadable_page_count,
    withheld_documents,
)
from viesett.services.due_diligence import refresh_due_diligence
from viesett.services.evidence import list_findings
from viesett.services.journey import board, get_edits
from viesett.services.ownership import owned_workspace
from viesett.services.property_snapshot import snapshot
from viesett.services.source_presentation import present_citation
from viesett.services.transaction_context import answers, missing_questions

GROUPS = [
    ("EPC", "Energy"),
    ("ASBESTOS", "Asbestos"),
    ("ELECTRICAL", "Electrical"),
    ("SOIL", "Soil"),
    ("CO_", "Co-ownership"),
    ("RESERVE", "Co-ownership"),
    ("CAPITAL", "Co-ownership"),
    ("AGM", "Co-ownership"),
    ("ARTICLE", "Co-ownership"),
    ("SHARE", "Co-ownership"),
    ("ADDRESS", "Property identity"),
    ("UNIT", "Property identity"),
    ("PARCEL", "Property identity"),
]


def completeness(
    requirements: list[Requirement], co: CoSnapshot | None, *, in_progress: bool = False
) -> CompletenessResponse:
    applicable = [r for r in requirements if r.applicability == "REQUIRED"]
    done = sum(r.presence == "PRESENT" and r.validity_status != "EXPIRED" for r in applicable)
    total = len(applicable)
    conditional = sum(r.applicability in {"CONDITIONAL", "UNKNOWN"} for r in requirements)
    if co and co.co_ownership_status != "NOT_ESTABLISHED":
        components = [c for c in co.article_3_94_completeness if c.status != "NOT_APPLICABLE"]
        total += len(components)
        done += sum(c.status in {"PRESENT", "EXPLICIT_NONE"} for c in components)
    state = (
        "IN_PROGRESS"
        if in_progress
        else "BLOCKED_BY_MISSING_DATA"
        if total == 0
        else "COMPLETE"
        if done == total and conditional == 0
        else "INCOMPLETE"
    )
    return CompletenessResponse(
        state=state,
        completed_count=done,
        applicable_count=total,
        percentage=round(done * 100 / total) if total else None,
        conditional_count=conditional,
    )


def finding_group(code: str) -> str:
    if "CONSISTENCY" in code or "_VS_" in code:
        return "Consistency"
    return next((group for marker, group in GROUPS if marker in code), "Documents")


def fact_label(key: str) -> str:
    return (
        key.removeprefix("document.")
        .removeprefix("property.")
        .replace("_", " ")
        .replace(".", " · ")
    )


async def source_signature(db: AsyncSession, workspace_id: UUID) -> str:
    statements: list[Executable] = [
        select(DocumentProcessingJob.id, DocumentProcessingJob.status)
        .where(DocumentProcessingJob.workspace_id == workspace_id)
        .order_by(DocumentProcessingJob.id),
        select(
            PropertyDocument.id, PropertyDocument.status, PropertyDocument.supersedes_document_id
        )
        .where(PropertyDocument.workspace_id == workspace_id)
        .order_by(PropertyDocument.id),
        select(DocumentAnalysis.document_id, DocumentAnalysis.id, DocumentAnalysis.status)
        .where(DocumentAnalysis.workspace_id == workspace_id)
        .distinct(DocumentAnalysis.document_id)
        .order_by(DocumentAnalysis.document_id, DocumentAnalysis.generation.desc()),
        select(EvidenceItem.id)
        .where(EvidenceItem.workspace_id == workspace_id, EvidenceItem.superseded_at.is_(None))
        .order_by(EvidenceItem.id),
        select(PropertyResolution.id, PropertyResolution.status)
        .where(PropertyResolution.workspace_id == workspace_id)
        .order_by(PropertyResolution.generation.desc())
        .limit(1),
        select(PublicEnrichmentRun.id)
        .where(PublicEnrichmentRun.workspace_id == workspace_id)
        .order_by(PublicEnrichmentRun.attempted_at.desc(), PublicEnrichmentRun.id.desc())
        .limit(1),
    ]
    digest = sha256()
    for statement in statements:
        digest.update(str((await db.execute(statement)).all()).encode())
    return digest.hexdigest()


async def dossier(
    db: AsyncSession, user: UUID, workspace_id: UUID, *, keep_lock: bool = False
) -> DossierSnapshotResponse:
    # Existing refresh services are idempotent and hold workspace locks. Recheck
    # their input hashes under the final read lock to avoid composing generations.
    for _ in range(3):
        await owned_workspace(db, user, workspace_id, lock=True)
        before = await source_signature(db, workspace_id)
        await db.commit()
        due = await refresh_due_diligence(db, user, workspace_id)
        co = await refresh_if_present(db, user, workspace_id)
        workspace = await owned_workspace(db, user, workspace_id, lock=True)
        prop = await snapshot(db, workspace_id, user)
        unchanged = before == await source_signature(db, workspace_id)
        if (
            unchanged
            and prop.identity_revision == due.identity_revision
            and (co is None or co.identity_revision == prop.identity_revision)
        ):
            break
    else:
        from fastapi import HTTPException

        raise HTTPException(409, "Dossier changed; refresh again")
    docs = list(
        (
            await db.scalars(
                select(PropertyDocument)
                .where(
                    PropertyDocument.workspace_id == workspace_id,
                    PropertyDocument.status != DocumentStatus.DELETED,
                )
                .order_by(PropertyDocument.created_at.desc(), PropertyDocument.id)
                .limit(101)
            )
        ).all()
    )
    truncated = len(docs) > 100
    docs = docs[:100]
    raw_findings = await list_findings(db, [workspace_id], current_only=True, limit=201)
    # One latest analysis per document, no full analysis/evidence history in response.
    query = (
        select(DocumentAnalysis)
        .where(DocumentAnalysis.workspace_id == workspace_id)
        .distinct(DocumentAnalysis.document_id)
        .order_by(DocumentAnalysis.document_id, DocumentAnalysis.generation.desc())
    )
    runs = {r.document_id: r for r in (await db.scalars(query)).all()}
    kinds = {
        d.id: r.effective_classification.value if (r := runs.get(d.id)) else d.document_kind.value
        for d in docs
    }
    counts = Counter(document_name(kind) for kind in kinds.values())
    names = {}
    seen: Counter[str] = Counter()
    for d in reversed(docs):
        name = document_name(kinds[d.id])
        seen[name] += 1
        names[d.id] = f"{name} {seen[name]}" if counts[name] > 1 else name
    jobs = {
        job.document_id: job
        for job in await db.scalars(
            select(DocumentProcessingJob).where(
                DocumentProcessingJob.workspace_id == workspace_id,
                DocumentProcessingJob.document_id.in_([doc.id for doc in docs]),
            )
        )
    }
    hidden = await withheld_documents(db, workspace_id)
    visible = EvidenceItem.document_id.is_(None) | EvidenceItem.document_id.not_in(hidden)
    count = (
        await db.scalar(
            select(func.count())
            .select_from(EvidenceItem)
            .where(
                EvidenceItem.workspace_id == workspace_id,
                EvidenceItem.superseded_at.is_(None),
                visible,
            )
        )
        or 0
    )
    evidence = list(
        (
            await db.scalars(
                select(EvidenceItem)
                .where(
                    EvidenceItem.workspace_id == workspace_id,
                    EvidenceItem.superseded_at.is_(None),
                    visible,
                )
                .order_by(EvidenceItem.created_at, EvidenceItem.id)
                .limit(500)
            )
        ).all()
    )
    by_evidence = {e.id: e for e in evidence}
    # Bound the facts page without losing sources for claims using later rows.
    reference_ids = {eid for f in raw_findings[:200] for eid in f.evidence_ids}
    if co:

        def collect(value: object) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in {"evidence_ids", "source_evidence_ids"} and isinstance(item, list):
                        reference_ids.update(UUID(str(eid)) for eid in item)
                    elif isinstance(item, (list, dict)):
                        collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)

        collect(co.model_dump(mode="json"))
    if reference_ids - by_evidence.keys():
        extra = list(
            (
                await db.scalars(
                    select(EvidenceItem)
                    .where(
                        EvidenceItem.workspace_id == workspace_id,
                        EvidenceItem.id.in_(reference_ids - by_evidence.keys()),
                        visible,
                        EvidenceItem.superseded_at.is_(None),
                    )
                    .order_by(EvidenceItem.id)
                    .limit(5001)
                )
            ).all()
        )
        truncated |= len(extra) > 5000
        by_evidence.update({e.id: e for e in extra[:5000]})
    source_documents = {
        d.id: d
        for d in (
            await db.scalars(
                select(PropertyDocument).where(
                    PropertyDocument.workspace_id == workspace_id,
                    PropertyDocument.id.in_(
                        {e.document_id for e in by_evidence.values() if e.document_id}
                    ),
                )
            )
        ).all()
    }

    def citations(eids: list[UUID]) -> list[CitationResponse]:
        values: dict[object, CitationResponse] = {}
        for eid in eids:
            e = by_evidence.get(eid)
            if not e:
                continue
            document = source_documents.get(e.document_id) if e.document_id else None
            raw_page = e.source_locator.get("page")
            page = int(raw_page) if isinstance(raw_page, int) and raw_page > 0 else None
            source = present_citation(
                CitationResponse(
                    label=names.get(document.id, document_name(document.document_kind.value))
                    if document
                    else "Official Flemish register"
                    if e.authority == "OFFICIAL"
                    else "Buyer-provided transaction detail — unverified"
                    if e.authority == "UNVERIFIED"
                    else "Derived information",
                    document_id=document.id if document else None,
                    page=page,
                    uri=None if document else e.source_uri,
                    provider=e.provider,
                    source_identifier=e.fact_identifier,
                    kind="DOCUMENT"
                    if document
                    else "OFFICIAL_REGISTER"
                    if e.authority == "OFFICIAL"
                    else "USER_CONTEXT"
                    if e.authority == "UNVERIFIED"
                    else "DERIVED"
                    if e.authority == "INFERRED"
                    else "PUBLIC_INFORMATION",
                    retrieved_at=e.source_retrieved_at or e.observed_at,
                )
            )
            key = (document.id, page) if document else source.model_dump_json()
            values.setdefault(key, source)
        return sorted(
            values.values(),
            key=lambda source: (
                str(source.document_id or ""),
                source.page or 0,
                source.uri or "",
                source.label,
            ),
        )

    summaries = []
    for d in docs:
        r = runs.get(d.id)
        job = jobs.get(d.id)
        active = job is not None and job.status in ACTIVE_JOB_STATES
        operational = bool(
            (job and job.failure_code in OPERATIONAL_FAILURES)
            or (r and analysis_operational_reason(r))
        )
        state = (
            "SAFETY_REVIEW"
            if d.status != "READY"
            else r.status.value
            if r and r.status != "READY"
            else "UNKNOWN"
            if r and r.effective_classification == "UNKNOWN"
            else "ANALYZED"
            if r
            else "NOT_ANALYZED"
        )
        if r and r.status == "READY" and r.co_metadata:
            parsed = str(r.co_metadata.get("parse_status", "PARSED"))
            if parsed in {"PARTIALLY_PARSED", "UNSUPPORTED_LAYOUT", "UNPARSEABLE"}:
                state = parsed
        if job and active:
            state = {
                JobStatus.QUEUED: "QUEUED",
                JobStatus.RUNNING: "OCR_READING"
                if job.request_data.get("_ocr_attempt") == job.attempt_count
                else "READING",
                JobStatus.FAILED_RETRYABLE: "RETRY_SCHEDULED",
            }[job.status]
        elif operational:
            state = "PROCESSING_FAILED"
        elif job and job.status == JobStatus.FAILED_TERMINAL:
            state = "FAILED"
        if d.id in hidden and r and r.status == "READY":
            if not active and not operational:
                state = "NOT_ANALYZED"
            r = None
        match_details = (
            associate([ExtractedField.model_validate(f) for f in r.fields], prop)
            if r
            else Association(reason="Document not read")
        )
        assoc = match_details.status
        if co:
            match = next((a for a in co.associations if a.document_id == d.id), None)
            if match:
                assoc = match.status
        safe_fields = [
            f
            for f in (r.fields if r else [])
            if f.get("key")
            in {
                "document.epc.label",
                "document.electrical.conclusion",
                "document.asbestos.conclusion",
                "document.soil.issue_date",
                "document.information.request_date",
            }
        ]
        unreadable = unreadable_page_count(r) if r else 0
        quality, missing = (
            assess_quality(
                r.effective_classification,
                r.status,
                {str(f.get("key")) for f in r.fields},
                AssociationStatus(assoc),
                str(r.co_metadata.get("parse_status")) if r.co_metadata else None,
                unreadable_pages=unreadable,
            )
            if r and d.status == "READY"
            else (None, [])
        )
        summary = [
            fact_label(str(f["key"]).split(".")[-1]).capitalize() + ": " + str(f["value"])
            for f in safe_fields
        ]
        if r and r.effective_classification == AnalysisKind.EPC:
            names_by_key = {
                "document.epc.energy_score": "Energy score",
                "document.epc.issue_date": "Issue date",
                "document.epc.valid_until": "Printed validity",
            }
            for field in r.fields:
                if label := names_by_key.get(str(field["key"])):
                    unit = (
                        " kWh/(m² year)"
                        if label == "Energy score"
                        and any(f.get("key") == "document.epc.energy_score_unit" for f in r.fields)
                        else ""
                    )
                    summary.append(f"{label}: {field['value']}{unit}")
        if r and r.effective_classification == AnalysisKind.PROPERTY_INFORMATION:
            for entry in r.fields:
                if entry.get("key") == "document.information.report_type":
                    label = INFORMATION_LABELS[str(entry["value"])][0]
                    summary.append(
                        f"{label}. Only the request details are read. "
                        "Check the original map and legend."
                    )
            if r.manual_classification and r.manual_classification != r.effective_classification:
                summary.append(
                    "The selected type conflicts with this information extract. It "
                    "cannot establish certificate or syndic coverage."
                )
        if r and r.field_coverage:
            uncertain = [k for k, v in r.field_coverage.items() if v == "UNRELIABLE"]
            if uncertain and unreadable:
                summary.append(
                    "Some headings or pages could not be read reliably. Check the original."
                )
        if d.status == "QUARANTINED":
            summary.append(
                "Potential sensitive information detected. This PDF is isolated "
                "and excluded from analysis and the assistant."
                if d.safety_reason == "sensitive_document"
                else "Safety checks were unavailable. This PDF remains isolated."
            )
        if r and r.effective_classification == AnalysisKind.FLOOD_REPORT:
            for field in r.fields:
                if field.get("key") in {"document.flood.p_score", "document.flood.g_score"}:
                    name = "P-score" if field["key"] == "document.flood.p_score" else "G-score"
                    summary.append(f"{name} (PDF): {field['value']}")
        summaries.append(
            DocumentSummaryResponse(
                id=d.id,
                processing_since=(job.started_at or job.created_at)
                if job
                else r.created_at
                if r
                else d.created_at,
                processing_started_at=job.started_at if job else None,
                processing_completed_at=job.completed_at if job else r.completed_at if r else None,
                job_status=job.status if job else None,
                page_count=r.page_count if r and r.page_count else None,
                unreadable_pages=unreadable,
                filename=d.original_filename,
                display_name=names[d.id],
                kind=kinds[d.id],
                status=state,
                association=str(assoc),
                extraction_quality=quality,
                missing_fields=missing,
                association_signals=match_details.signals,
                association_note=association_note(
                    kinds[d.id], match_details.model_copy(update={"status": assoc})
                )
                if r
                else None,
                next_action=document_action(kinds[d.id], state, missing, str(assoc)),
                created_at=d.created_at,
                analysis_id=r.id if r else None,
                summary=summary,
                can_view=d.status == "READY",
                can_retry=workspace.status == "ACTIVE"
                and d.status == "READY"
                and not active
                and (
                    not r
                    or r.retry_eligible
                    or r.status == "OCR_REQUIRED"
                    or (r.status == "READY" and analysis_outdated(r))
                    or (operational)
                ),
            )
        )
    findings = []
    requests: dict[str, QuestionResponse] = {}
    summary_by_id = {d.id: d for d in summaries}
    superseded = {doc.supersedes_document_id for doc in docs if doc.status == "READY"}
    associated_findings = {}
    soil_unresolved = any(
        r.kind == "SOIL_CERTIFICATE" and r.applicability in {"CONDITIONAL", "UNKNOWN"}
        for r in due.requirements
    )
    electrical_context = due.inputs.get("facts", {})
    has_deed = isinstance(electrical_context, dict) and (
        "transaction.authentic_deed_date" in electrical_context
        and isinstance(electrical_context["transaction.authentic_deed_date"], dict)
        and electrical_context["transaction.authentic_deed_date"].get("authority") != "UNVERIFIED"
    )
    for f in raw_findings[:200]:
        group = finding_group(f.code)
        document = next(
            (summary_by_id[i] for i in f.provenance.document_ids if i in summary_by_id), None
        )
        conclusion = next(
            (
                c
                for c in (co.cross_document_findings if co else [])
                if c.code == f.code and c.summary == f.summary
            ),
            None,
        )
        question = next(
            (q for q in (co.questions if co else []) if conclusion and q.key == conclusion.key),
            None,
        )
        sources = citations(f.evidence_ids)
        intent: list[str] = []
        if f.code == "BE_ELECTRICAL_NEGATIVE_SALE":
            intent.append("electrical-works")
            if f.severity == "REVIEW":
                intent.append("electrical-purpose")
            if f.severity == "REVIEW" or not has_deed:
                intent.append("electrical-transfer")
        elif f.code == "FL_ASBESTOS_ADVERSE_OBSERVATION":
            if finding_category(f) == "DOCUMENTED_ISSUE":
                intent.append("asbestos-measures")
            if f.severity == "REVIEW" or (
                f.provenance.observation
                and f.provenance.observation.scope == "Certificate scope needs confirmation"
            ):
                intent.append("asbestos-certificate")
        elif f.code == "FL_ASBESTOS_CONCLUSION_CONFLICT":
            intent.append("asbestos-conflict")
        elif f.code == "FL_ASBESTOS_VALIDITY":
            intent.append("asbestos-certificate")
        elif f.code in {"FL_SOIL_REQUIRED", "FL_SOIL_PARCEL_COVERAGE"}:
            intent.append("soil-certificate")
            if soil_unresolved:
                intent.append("soil-transfer")
        elif f.code == "FL_SOIL_RISK_GROUND":
            intent.append("soil-risk")
        elif f.code == "FL_EPC_RENOVATION":
            intent.append("epc-transfer")
        elif f.code == "DOCUMENT_PROPERTY_ASSOCIATION" and document:
            associated_findings[document.id] = (f.id, sources)
            if document.kind == "FLOOD_REPORT":
                intent.append("flood-identity")
        for key in intent:
            request(requests, key, [s for s in sources if s.document_id], f.id)
        next_step = (
            question.question_text
            if question
            else TEMPLATES[intent[0]].en
            if intent
            else document.next_action
            if document and document.next_action
            else "Review the cited evidence and confirm any outstanding details."
        )
        if f.provenance.official_source_reference:
            sources.append(
                present_citation(
                    CitationResponse(
                        label=f.provenance.official_source_name or "Reviewed rule source",
                        uri=f.provenance.official_source_reference,
                        kind="RULE_AUTHORITY",
                    )
                )
            )
        title, explanation = finding_text(f, document)
        findings.append(
            FindingResponse(
                id=f.id,
                code=f.code,
                group=group,
                severity=f.severity,
                title=title,
                explanation=explanation,
                next_step=next_step,
                sources=sources,
                rule_version=f.provenance.version,
                category=finding_category(f),
                observation=f.provenance.observation,
            )
        )

    def current_copies(kind: str) -> list[DocumentSummaryResponse]:
        return [
            d
            for d in summaries
            if d.kind == kind
            and d.id not in superseded
            and d.id not in hidden
            and d.status == "ANALYZED"
            and d.analysis_id
            and d.can_view
        ]

    for family, missing_key, question_key in (
        ("ELECTRICAL_INSPECTION", "conforming", "electrical-conclusion"),
        ("ASBESTOS_CERTIFICATE", "variant", "asbestos-certificate"),
    ):
        matched_docs = [d for d in current_copies(family) if d.association == "MATCHED"]
        if question_key in requests:
            continue
        if any(
            not doc.unreadable_pages
            and any(str(f["key"]).endswith("." + missing_key) for f in runs[doc.id].fields)
            for doc in matched_docs
        ):
            continue
        for doc in matched_docs:
            request(
                requests,
                question_key,
                [CitationResponse(kind="DOCUMENT", label=doc.display_name, document_id=doc.id)],
            )
    supported_epcs = current_copies("EPC")
    if not any(d.association == "MATCHED" and not d.missing_fields for d in supported_epcs):
        for document in supported_epcs:
            if selection := epc_request(document):
                key, template = selection
                ref, sources = associated_findings.get(document.id, (None, []))
                if not sources:
                    sources = [
                        CitationResponse(
                            kind="DOCUMENT",
                            label=document.display_name,
                            document_id=document.id,
                            page=1,
                        )
                    ]
                request(requests, key, sources, ref, template=template)
    questions = list(requests.values())
    if co:
        questions.extend(
            QuestionResponse(
                key=q.key,
                target_role=q.target_role,
                question_text=q.question_text,
                reason=q.reason,
                sources=citations(q.evidence_ids),
            )
            for q in co.questions
        )
    is_demo = await db.get(DemoWorkspace, workspace_id) is not None
    co_summary = None
    if co:
        payload = co.model_dump(include=set(CoOwnershipSummaryResponse.model_fields))
        for key in (
            "planned_works",
            "capital_calls",
            "pending_litigation",
            "financial_exposure_estimates",
        ):
            rows = payload[key]
            if len(rows) > 100:
                truncated = True
                payload[key] = rows[:100]
        co_summary = CoOwnershipSummaryResponse.model_validate(payload)
    result = DossierSnapshotResponse(
        workspace=WorkspaceOut.model_validate(workspace).model_copy(update={"is_demo": is_demo}),
        is_demo=is_demo,
        property=PropertyView(
            status=prop.resolution_status or "NOT_RESOLVED",
            query=prop.latest_input_address_query,
            address=prop.address.canonical_address if prop.address else workspace.canonical_address,
            address_id=prop.address.official_id if prop.address else None,
            box=prop.address.box_number if prop.address else None,
            unit_id=prop.selected_building_unit.official_id
            if prop.selected_building_unit
            else None,
            parcels=[p.capakey for p in prop.parcels],
            last_refreshed=prop.last_successful_retrieval,
            stale=prop.stale,
            flood=prop.flood,
            heritage=prop.heritage[:100],
            sources=prop.sources,
            source_states=prop.source_states,
        ),
        completeness=completeness(
            due.requirements,
            co,
            in_progress=any(
                d.status in {"PENDING", "IN_PROGRESS"} or d.job_status in ACTIVE_JOB_STATES
                for d in summaries
            ),
        ),
        requirements=due.requirements,
        documents=summaries,
        findings=findings,
        findings_summary=dict(Counter(f.severity.value for f in findings)),
        co_ownership=co_summary,
        questions=questions,
        evidence=[
            EvidenceResponse(
                id=e.id,
                key=e.key,
                label=fact_label(e.key),
                value=str(e.typed_value.get("value", "")),
                authority=e.authority,
                date=e.observed_at,
                effective_date=e.source_locator.get("effective_date"),
                sources=citations([e.id]),
            )
            for e in evidence
        ],
        evidence_total=count,
        truncated=truncated or count > 500 or len(raw_findings) > 200,
        evaluation_date=due.evaluation_date,
        context_questions=missing_questions(due),
        context_answers=await answers(db, workspace_id, prop.identity_revision, due),
        last_updated=max(
            [workspace.updated_at, due.created_at]
            + [d.created_at for d in docs]
            + [r.completed_at or r.created_at for r in runs.values()]
            + [s.last_attempt_at for s in prop.source_states if s.last_attempt_at]
        ),
    )
    if not keep_lock:
        if await get_edits(db, workspace_id) is not None:
            await board(db, result)
        await db.commit()
    return result
