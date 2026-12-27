import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from typing import cast
from uuid import UUID

from fastapi import HTTPException
from pydantic import JsonValue
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.core.config import Settings
from viesett.db.intelligence_models import (
    DocumentAnalysis,
    DocumentProcessingJob,
    DocumentTextArtifact,
)
from viesett.db.models import EvidenceItem, ObjectDeletionTask, PropertyDocument, utcnow
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.classification import (
    CLASSIFIER_VERSION,
    classify,
    effective_kind,
    require_classification_context,
)
from viesett.document_intelligence.extractors import VERSIONS, extract_fields
from viesett.document_intelligence.ocr import (
    PROCESSING_VERSION,
    operational_ocr_failure,
    operational_ocr_reason,
    read_document,
)
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.quality import field_coverage
from viesett.domain.intelligence import (
    UNREADABLE_PAGE_STATES,
    AnalysisKind,
    AnalysisOut,
    AnalysisReport,
    AnalyzeRequest,
    Association,
    Classification,
    ExtractionStatus,
    PageText,
)
from viesett.domain.jobs import ACTIVE_JOB_STATES, OPERATIONAL_FAILURES, JobStatus
from viesett.domain.schemas import EvidenceCreate, SourceLocator, TypedValue
from viesett.domain.types import (
    Authority,
    DocumentKind,
    DocumentStatus,
    SourceType,
    WorkspaceStatus,
)
from viesett.services.evidence import record_evidence
from viesett.services.ownership import owned_document, owned_workspace
from viesett.services.property_snapshot import snapshot
from viesett.storage.private import PrivateObjectStorage


@dataclass(frozen=True)
class PreparedReading:
    source_sha256: str
    artifact_key: str
    result: PageText | ExtractionFailure
    force: bool = False


async def read_source(
    document: PropertyDocument, config: Settings, storage: PrivateObjectStorage
) -> PageText:
    if document.size_bytes > config.max_upload_bytes:
        raise ExtractionFailure("pdf_input_limit")
    try:
        content = await asyncio.to_thread(storage.read, document.storage_key)
    except OSError:
        raise ExtractionFailure("private_storage_unavailable", retry=True) from None
    if (
        len(content) != document.size_bytes
        or hashlib.sha256(content).hexdigest() != document.sha256
    ):
        raise ExtractionFailure("source_integrity_failure")
    return await read_document(content, config)


async def refresh_analysis_results(
    db: AsyncSession, user: UUID, workspace_id: UUID, when: date | None, *, commit: bool
) -> None:
    from viesett.services.coownership import refresh_if_present
    from viesett.services.due_diligence import refresh_due_diligence

    await refresh_due_diligence(db, user, workspace_id, when, commit=commit)
    await refresh_if_present(db, user, workspace_id, when, commit=commit)


async def analyses(
    db: AsyncSession, workspace_id: UUID, document_id: UUID
) -> list[DocumentAnalysis]:
    return list(
        (
            await db.scalars(
                select(DocumentAnalysis)
                .where(
                    DocumentAnalysis.workspace_id == workspace_id,
                    DocumentAnalysis.document_id == document_id,
                )
                .order_by(DocumentAnalysis.generation.desc())
            )
        ).all()
    )


async def analysis_report(
    db: AsyncSession, user: UUID, workspace_id: UUID, document_id: UUID, history: bool = False
) -> AnalysisReport:
    await owned_document(db, user, workspace_id, document_id)
    rows = await analyses(db, workspace_id, document_id)
    if not rows:
        raise HTTPException(404, "Not found")
    if rows[0].status == ExtractionStatus.READY and document_id in await withheld_documents(
        db, workspace_id
    ):
        raise HTTPException(409, "This document has no current published analysis")
    return AnalysisReport(
        current=AnalysisOut.model_validate(rows[0]),
        history=[AnalysisOut.model_validate(row) for row in rows[1:]] if history else [],
    )


def unreadable_page_count(run: DocumentAnalysis) -> int:
    return sum(
        isinstance(page, dict) and page.get("state") in UNREADABLE_PAGE_STATES
        for page in run.page_readability or []
    )


def analysis_outdated(run: DocumentAnalysis) -> bool:
    return (
        run.parser_version != VERSIONS[run.effective_classification]
        or run.automated_classification.get("classifier_version") != CLASSIFIER_VERSION
        or run.processing_version != PROCESSING_VERSION
    )


async def withheld_documents(db: AsyncSession, workspace_id: UUID) -> set[UUID]:
    """Keep earlier successful rows for retry/history without using them as current facts."""
    D, A, J = PropertyDocument, DocumentAnalysis, DocumentProcessingJob
    rows = await db.execute(
        select(
            D.id,
            D.sha256,
            D.supersedes_document_id,
            D.status,
            J.status,
            A.status,
            A.parser_version,
            A.effective_classification,
            A.processing_version,
            A.automated_classification,
            A.source_sha256,
            A.created_at,
            J.created_at,
        )
        .outerjoin(A, (A.workspace_id == D.workspace_id) & (A.document_id == D.id))
        .outerjoin(J, (J.workspace_id == D.workspace_id) & (J.document_id == D.id))
        .where(D.workspace_id == workspace_id)
        .distinct(D.id)
        .order_by(D.id, A.generation.desc())
    )
    hidden: set[UUID] = set()
    for (
        did,
        digest,
        replaced,
        status,
        job,
        analysis,
        parser,
        kind,
        processing,
        prediction,
        source,
        created,
        queued,
    ) in rows:
        if replaced and status == DocumentStatus.READY:
            hidden.add(replaced)
        if (
            status != DocumentStatus.READY
            or job in ACTIVE_JOB_STATES
            or (job == JobStatus.FAILED_TERMINAL and created and created < queued)
            or (
                analysis
                and (
                    analysis != ExtractionStatus.READY
                    or source != digest
                    or parser != VERSIONS[kind]
                    or processing != PROCESSING_VERSION
                    or prediction.get("classifier_version") != CLASSIFIER_VERSION
                )
            )
        ):
            hidden.add(did)
    return hidden


def analysis_operational_reason(run: DocumentAnalysis) -> str | None:
    if run.failure_code in OPERATIONAL_FAILURES:
        return run.failure_code
    return operational_ocr_reason(
        {
            code
            for page in run.page_readability or []
            if isinstance(page, dict) and isinstance(code := page.get("failure_code"), str)
        }
    )


def matching_analysis(
    latest: DocumentAnalysis | None, document: PropertyDocument, request: AnalyzeRequest
) -> bool:
    return bool(
        latest
        and latest.status == ExtractionStatus.READY
        and latest.source_sha256 == document.sha256
        and (request.manual_kind is None or latest.manual_classification == request.manual_kind)
        and not analysis_outdated(latest)
        and analysis_operational_reason(latest) is None
    )


async def analyze_document(
    db: AsyncSession,
    user: UUID,
    workspace_id: UUID,
    document_id: UUID,
    request: AnalyzeRequest,
    config: Settings,
    storage: PrivateObjectStorage,
    *,
    prepared: PreparedReading | None = None,
) -> AnalysisOut:
    from viesett.domain.coownership import CO_KINDS

    workspace = await owned_workspace(db, user, workspace_id, lock=True)
    document = await owned_document(db, user, workspace_id, document_id)
    if workspace.status != WorkspaceStatus.ACTIVE or document.status != DocumentStatus.READY:
        raise HTTPException(409, "Analysis requires an active workspace and a ready document")
    if prepared and prepared.source_sha256 != document.sha256:
        raise HTTPException(409, "Document changed before analysis")
    previous = await analyses(db, workspace_id, document_id)
    latest = previous[0] if previous else None
    manual = (
        request.manual_kind
        if request.manual_kind is not None
        else (latest.manual_classification if latest else None)
    )
    if (
        latest
        and not (prepared and prepared.force)
        and matching_analysis(latest, document, request)
    ):
        if prepared:
            await db.execute(
                delete(ObjectDeletionTask).where(
                    ObjectDeletionTask.storage_key == prepared.artifact_key
                )
            )
        await refresh_analysis_results(
            db, user, workspace_id, request.evaluation_date, commit=prepared is None
        )
        return AnalysisOut.model_validate(latest)
    key = prepared.artifact_key if prepared else storage.new_key()
    run = DocumentAnalysis(
        workspace_id=workspace_id,
        document_id=document_id,
        generation=latest.generation + 1 if latest else 1,
        status=ExtractionStatus.EXTRACTING,
        automated_classification=Classification().model_dump(mode="json"),
        manual_classification=manual,
        correction_recorded=request.manual_kind is not None,
        effective_classification=manual or AnalysisKind.UNKNOWN,
        association=Association(reason="Processing not complete").model_dump(mode="json"),
        fields=[],
        evidence_ids=[],
        page_count=0,
        parser_version="pdf-text:1.0.0",
        processing_version=PROCESSING_VERSION,
        source_sha256=document.sha256,
        artifact_storage_key=key,
        failure_code=None,
        retry_eligible=True,
    )
    db.add(run)
    if prepared is not None:
        # The artifact FK must not depend on a later SELECT causing an autoflush.
        await db.flush()
    if prepared is None:
        db.add(ObjectDeletionTask(storage_key=key, not_before=utcnow() + timedelta(minutes=10)))
        await db.commit()
        workspace = await owned_workspace(db, user, workspace_id, lock=True)
        document = await owned_document(db, user, workspace_id, document_id)
        current = await analyses(db, workspace_id, document_id)
        if current[0].id != run.id or workspace.status != WorkspaceStatus.ACTIVE:
            run.status = ExtractionStatus.FAILED
            run.failure_code = "superseded_or_archived"
            run.retry_eligible = True
            run.completed_at = utcnow()
            await db.commit()
            return AnalysisOut.model_validate(run)
    interruption = None
    try:
        pages = prepared.result if prepared else await read_source(document, config, storage)
        if isinstance(pages, ExtractionFailure):
            raise pages
        issue = operational_ocr_failure(pages)
        if issue:
            interruption = ExtractionFailure(issue.code, retry=issue.retry, pages=pages)
        prediction = classify(pages)
        kind = effective_kind(prediction, manual)
        require_classification_context(pages, kind)
        if kind in CO_KINDS:
            from viesett.coownership.extraction import extract_co

            fields, metadata = extract_co(pages, kind)
            run.co_metadata = metadata.model_dump(mode="json")
        else:
            fields = extract_fields(pages, kind)
        association = associate(fields, await snapshot(db, workspace_id, user))
        run.automated_classification = prediction.model_dump(mode="json")
        run.effective_classification = kind
        run.parser_version = VERSIONS[kind]
        run.association = association.model_dump(mode="json")
        run.page_count = len(pages.pages)
        run.page_readability = cast(
            list[JsonValue], [page.model_dump(mode="json") for page in pages.readings()]
        )
        run.fields = [f.model_dump(mode="json") for f in fields]
        run.field_coverage = field_coverage(pages, kind, {f.key for f in fields})
        # M4 keeps normalized cited facts instead of a second full-text copy of
        # attendance lists or disputes. Offsets refer to the original PDF parse.
        artifact = (
            json.dumps(
                {
                    "format": "co-ownership-facts:1.0.0",
                    "parser_version": pages.parser_version,
                    "page_count": len(pages.pages),
                    "fields": [f.model_dump(mode="json") for f in fields],
                    **({"ocr": pages.ocr.model_dump(mode="json")} if pages.ocr else {}),
                },
                ensure_ascii=False,
            ).encode()
            if kind in CO_KINDS
            else pages.model_dump_json().encode()
        )
        storage.put(key, artifact)
        db.add(
            DocumentTextArtifact(
                document_id=document_id,
                workspace_id=workspace_id,
                analysis_id=run.id,
                parser_name="pypdf+ocr" if pages.ocr else "pypdf",
                parser_version=pages.parser_version,
                page_count=len(pages.pages),
                content_hash=hashlib.sha256(artifact).hexdigest(),
                storage_key=key,
            )
        )
        await db.flush()
        prior = list(
            (
                await db.scalars(
                    select(EvidenceItem).where(
                        EvidenceItem.document_id == document_id,
                        EvidenceItem.workspace_id == workspace_id,
                        EvidenceItem.source_version.like("document-extractor:%"),
                        EvidenceItem.superseded_at.is_(None),
                    )
                )
            ).all()
        )
        for item in prior:
            item.superseded_at = utcnow()
        await db.flush()
        ids = []
        for field in fields:
            ocr = pages.ocr if pages.ocr and field.page in pages.ocr.pages else None
            old = next(
                (
                    e
                    for e in prior
                    if e.key == field.key and e.typed_value.get("value") == field.value
                ),
                None,
            )
            item = await record_evidence(
                db,
                user,
                workspace_id,
                EvidenceCreate(
                    document_id=document_id,
                    key=field.key,
                    typed_value=TypedValue(kind=field.value_kind, value=field.value),
                    source_type=SourceType.DOCUMENT,
                    authority=Authority.DOCUMENTED,
                    source_locator=SourceLocator(
                        document_id=document_id,
                        page=field.page,
                        section=field.section,
                        start_offset=field.start,
                        end_offset=field.end,
                        parser_version=field.parser_version,
                        analysis_generation=run.generation,
                        extraction_method="OCR_TEXT" if ocr else "NATIVE_TEXT",
                        observation_group=field.group,
                        ocr_engine=ocr.engine if ocr else None,
                        ocr_engine_version=ocr.version if ocr else None,
                        effective_date=field.effective_date,
                        currency=field.currency,
                        context=field.context,
                    ),
                    confidence=field.confidence,
                    observed_at=utcnow(),
                ),
            )
            item.source_version = "document-extractor:" + field.parser_version
            item.supersedes_evidence_id = old.id if old else None
            ids.append(str(item.id))
        run.evidence_ids = ids
        document.document_kind = DocumentKind(kind.value)
        run.status = ExtractionStatus.READY
        run.failure_code = interruption.code if interruption else None
        run.retry_eligible = interruption.retry if interruption else False
        await db.execute(delete(ObjectDeletionTask).where(ObjectDeletionTask.storage_key == key))
    except (ExtractionFailure, OSError) as error:
        failure = (
            error
            if isinstance(error, ExtractionFailure)
            else ExtractionFailure("private_storage_unavailable", retry=True)
        )
        if interruption and failure.code == "ocr_insufficient_context":
            failure = interruption
        operational = failure.code in OPERATIONAL_FAILURES
        if prepared and latest and latest.status == ExtractionStatus.READY and operational:
            raise failure from None
        run.status = (
            ExtractionStatus.OCR_REQUIRED
            if failure.code.startswith("ocr_") and not operational
            else ExtractionStatus.FAILED
        )
        run.failure_code = failure.code
        if failure.pages is not None:
            run.page_count = len(failure.pages.pages)
            run.page_readability = cast(
                list[JsonValue],
                [page.model_dump(mode="json") for page in failure.pages.readings()],
            )
        run.retry_eligible = failure.retry
        run.fields = []
        # The durable reservation handles failed writes/cleanup without logging.
    run.completed_at = utcnow()
    await db.flush()
    # A worker publishes only after setting the job outcome in the same transaction.
    if prepared is None:
        await refresh_analysis_results(db, user, workspace_id, request.evaluation_date, commit=True)
    return AnalysisOut.model_validate(run)
