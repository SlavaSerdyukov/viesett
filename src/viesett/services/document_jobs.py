import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.db.intelligence_models import DocumentProcessingJob
from viesett.domain.intelligence import AnalysisOut, AnalyzeRequest
from viesett.domain.jobs import (
    ACTIVE_JOB_STATES,
    OPERATIONAL_FAILURES,
    DocumentJobResponse,
    JobStatus,
)
from viesett.domain.types import DocumentStatus, WorkspaceStatus
from viesett.services.document_analysis import analyses, matching_analysis, refresh_analysis_results
from viesett.services.ownership import owned_document, owned_workspace

LOG = logging.getLogger("viesett.processing")


def job_request(job: DocumentProcessingJob) -> AnalyzeRequest:
    # Internal attempt marker is excluded from user input and reused request data.
    return AnalyzeRequest.model_validate(
        {k: v for k, v in job.request_data.items() if k != "_ocr_attempt"}
    )


async def enqueue(
    db: AsyncSession,
    user: UUID,
    workspace_id: UUID,
    document_id: UUID,
    request: AnalyzeRequest,
    *,
    explicit: bool = True,
) -> DocumentJobResponse | AnalysisOut:
    workspace = await owned_workspace(db, user, workspace_id, lock=True)
    document = await owned_document(db, user, workspace_id, document_id)
    if workspace.status != WorkspaceStatus.ACTIVE or document.status != DocumentStatus.READY:
        raise HTTPException(409, "Analysis requires an active workspace and a ready document")
    current = await db.scalar(
        select(DocumentProcessingJob)
        .where(
            DocumentProcessingJob.workspace_id == workspace_id,
            DocumentProcessingJob.document_id == document_id,
        )
        .with_for_update()
    )
    if current and current.status in ACTIVE_JOB_STATES:
        previous = job_request(current)
        if (request.manual_kind is not None and request.manual_kind != previous.manual_kind) or (
            request.evaluation_date is not None
            and request.evaluation_date != previous.evaluation_date
        ):
            raise HTTPException(409, "The document is already being read")
        await db.commit()
        return DocumentJobResponse.model_validate(current)
    runs = await analyses(db, workspace_id, document_id)
    latest = runs[0] if runs else None
    operational_retry = bool(explicit and current and current.failure_code in OPERATIONAL_FAILURES)
    if latest and not operational_retry and matching_analysis(latest, document, request):
        if explicit and request.evaluation_date is not None:
            await refresh_analysis_results(
                db, user, workspace_id, request.evaluation_date, commit=False
            )
        await db.commit()
        return AnalysisOut.model_validate(latest)
    if current:
        if not explicit:
            await db.commit()
            return DocumentJobResponse.model_validate(current)
        await db.delete(current)
        await db.flush()
    job = DocumentProcessingJob(
        document_id=document_id,
        workspace_id=workspace_id,
        status=JobStatus.QUEUED,
        request_data=request.model_dump(mode="json"),
    )
    db.add(job)
    await db.commit()
    LOG.info("document_job_queued document_id=%s", document_id)
    return DocumentJobResponse.model_validate(job)
