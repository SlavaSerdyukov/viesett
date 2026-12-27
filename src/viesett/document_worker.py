"""PostgreSQL-backed worker for local document reading and analysis."""

import argparse
import asyncio
import json
import logging
from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, delete, func, or_, select, text, update
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession
from sqlalchemy.sql import ColumnElement

from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis, DocumentProcessingJob
from viesett.db.models import ObjectDeletionTask, PropertyDocument, PropertyWorkspace, utcnow
from viesett.db.session import create_engine, session_factory
from viesett.document_intelligence.ocr import ocr_started, operational_ocr_failure
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.quality import assess_quality
from viesett.domain.intelligence import (
    UNREADABLE_PAGE_STATES,
    ExtractionStatus,
    PageText,
)
from viesett.domain.jobs import OPERATIONAL_FAILURES, JobStatus
from viesett.domain.types import DocumentStatus, WorkspaceStatus
from viesett.services.document_analysis import (
    PreparedReading,
    analyze_document,
    read_source,
    refresh_analysis_results,
)
from viesett.services.document_jobs import LOG, job_request
from viesett.services.ownership import owned_workspace
from viesett.storage.private import LocalPrivateStorage, PrivateObjectStorage

MAX_ATTEMPTS = 3
HEARTBEAT_SECONDS = 10
LEASE_SECONDS = 45
TRANSIENT_SQLSTATES = {
    "08003",  # connection does not exist
    "08006",  # connection failure
    "40001",  # serialization failure
    "40P01",  # deadlock
    "55P03",  # lock unavailable
    "57014",  # statement timeout or server-side cancellation
}


class JobCancelled(Exception):
    """The source or claim is no longer available."""


def fail_job(
    job: DocumentProcessingJob, code: str, *, retry: bool, cancelled: bool = False
) -> None:
    now = utcnow()
    job.status = (
        JobStatus.CANCELLED
        if cancelled
        else JobStatus.FAILED_RETRYABLE
        if retry and job.attempt_count < MAX_ATTEMPTS
        else JobStatus.FAILED_TERMINAL
    )
    job.failure_code = code
    job.completed_at = None if job.status == JobStatus.FAILED_RETRYABLE else now
    job.available_at = now + timedelta(seconds=3 * job.attempt_count)


class DocumentWorker:
    def __init__(
        self, engine: AsyncEngine, config: Settings, storage: PrivateObjectStorage
    ) -> None:
        self.engine = engine
        self.sessions = session_factory(engine)
        self.config = config
        self.storage = storage

    async def claim(self, guard: AsyncConnection, db: AsyncSession) -> DocumentProcessingJob | None:
        now = utcnow()
        stale = now - timedelta(seconds=LEASE_SECONDS)
        candidates = await db.scalars(
            select(DocumentProcessingJob)
            .where(
                or_(
                    and_(
                        DocumentProcessingJob.status.in_(
                            [JobStatus.QUEUED, JobStatus.FAILED_RETRYABLE]
                        ),
                        DocumentProcessingJob.available_at <= now,
                    ),
                    and_(
                        DocumentProcessingJob.status == JobStatus.RUNNING,
                        DocumentProcessingJob.heartbeat_at < stale,
                    ),
                )
            )
            .order_by(DocumentProcessingJob.available_at, DocumentProcessingJob.id)
            .limit(4)
            .with_for_update(skip_locked=True)
        )
        for job in candidates:
            # The dedicated transaction spans processing and releases the lock on
            # disconnect. The lease alone must not permit two live OCR processes.
            locked = await guard.scalar(
                text("SELECT pg_try_advisory_xact_lock(hashtextextended(:key, 0))"),
                {"key": "viesett:document-job:" + str(job.id)},
            )
            if not locked:
                continue
            if job.attempt_count == MAX_ATTEMPTS:
                job.status = JobStatus.FAILED_TERMINAL
                job.failure_code = "processing_interrupted"
                job.completed_at = now
                LOG.info(
                    "document_job_terminal document_id=%s code=processing_interrupted",
                    job.document_id,
                )
                return None
            job.status = JobStatus.RUNNING
            job.attempt_count += 1
            job.started_at = job.heartbeat_at = now
            job.completed_at = None
            job.failure_code = None
            return job
        return None

    @staticmethod
    def fence(job: DocumentProcessingJob) -> tuple[ColumnElement[bool], ...]:
        cls = DocumentProcessingJob
        return (
            cls.id == job.id,
            cls.status == JobStatus.RUNNING,
            cls.attempt_count == job.attempt_count,
        )

    async def heartbeat(self, job: DocumentProcessingJob) -> bool:
        async with self.sessions.begin() as db:
            current = await db.scalar(
                update(DocumentProcessingJob)
                .where(*self.fence(job))
                .values(heartbeat_at=utcnow())
                .returning(DocumentProcessingJob.id)
            )
            return current is not None

    async def pulse(self, job: DocumentProcessingJob) -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            if not await self.heartbeat(job):
                raise JobCancelled

    async def load_source(self, job: DocumentProcessingJob) -> tuple[PropertyDocument, UUID]:
        async with self.sessions() as db:
            row = (
                await db.execute(
                    select(PropertyDocument, PropertyWorkspace.owner_user_id)
                    .join(PropertyWorkspace, PropertyWorkspace.id == PropertyDocument.workspace_id)
                    .join(
                        DocumentProcessingJob,
                        and_(
                            DocumentProcessingJob.document_id == PropertyDocument.id,
                            DocumentProcessingJob.workspace_id == PropertyDocument.workspace_id,
                        ),
                    )
                    .where(
                        *self.fence(job),
                        PropertyDocument.id == job.document_id,
                        PropertyWorkspace.id == job.workspace_id,
                        PropertyWorkspace.status == WorkspaceStatus.ACTIVE,
                        PropertyDocument.status == DocumentStatus.READY,
                    )
                )
            ).one_or_none()
            if row is None:
                raise JobCancelled
            document, owner = row
            return document, owner

    async def process(self, job: DocumentProcessingJob) -> None:
        document, owner = await self.load_source(job)
        request = job_request(job)

        async def mark_ocr() -> None:
            async with self.sessions.begin() as db:
                updated = await db.scalar(
                    update(DocumentProcessingJob)
                    .where(*self.fence(job))
                    .values(
                        request_data={
                            **request.model_dump(mode="json"),
                            "_ocr_attempt": job.attempt_count,
                        }
                    )
                    .returning(DocumentProcessingJob.id)
                )
                if updated is None:
                    raise JobCancelled

        marker = ocr_started.set(mark_ocr)
        reading: PageText | ExtractionFailure
        try:
            reading = await read_source(document, self.config, self.storage)
        except ExtractionFailure as failure:
            if failure.retry and job.attempt_count < MAX_ATTEMPTS:
                raise
            reading = failure
        finally:
            ocr_started.reset(marker)
        interruption = (
            operational_ocr_failure(reading)
            if isinstance(reading, PageText)
            else reading
            if reading.code in OPERATIONAL_FAILURES
            else None
        )

        key = self.storage.new_key()
        async with self.sessions.begin() as db:
            db.add(ObjectDeletionTask(storage_key=key, not_before=utcnow() + timedelta(minutes=10)))
        async with self.sessions.begin() as db:
            # Same lock order as document/owner deletion and enqueue.
            await owned_workspace(db, owner, job.workspace_id, lock=True)
            current = await db.scalar(
                select(DocumentProcessingJob).where(*self.fence(job)).with_for_update()
            )
            if current is None:
                raise JobCancelled
            # Keep current usable evidence if the new reading was interrupted.
            if (
                interruption
                and await db.scalar(
                    select(DocumentAnalysis.status)
                    .where(DocumentAnalysis.document_id == job.document_id)
                    .order_by(DocumentAnalysis.generation.desc())
                    .limit(1)
                )
                == ExtractionStatus.READY
            ):
                await db.execute(
                    delete(ObjectDeletionTask).where(ObjectDeletionTask.storage_key == key)
                )
                fail_job(current, interruption.code, retry=interruption.retry)
                LOG.info(
                    "document_job_ended document_id=%s status=%s code=%s",
                    job.document_id,
                    current.status,
                    interruption.code,
                )
                return

            result = await analyze_document(
                db,
                owner,
                job.workspace_id,
                job.document_id,
                request,
                self.config,
                self.storage,
                prepared=PreparedReading(document.sha256, key, reading, force=True),
            )
            if (
                result.retry_eligible
                and result.status != ExtractionStatus.READY
                and job.attempt_count < MAX_ATTEMPTS
            ):
                raise ExtractionFailure(result.failure_code or "processing_interrupted", retry=True)
            if (
                result.failure_code in OPERATIONAL_FAILURES
                or result.status == ExtractionStatus.FAILED
            ):
                fail_job(
                    current,
                    result.failure_code or "processing_failed",
                    retry=result.retry_eligible,
                )
            else:
                current.status = JobStatus.SUCCEEDED
                current.completed_at = utcnow()
                current.failure_code = result.failure_code
            await db.flush()
            await refresh_analysis_results(
                db, owner, job.workspace_id, request.evaluation_date, commit=False
            )
        pages = reading.pages if isinstance(reading, ExtractionFailure) else reading
        unreadable = (
            sum(page.state in UNREADABLE_PAGE_STATES for page in pages.pages) if pages else 0
        )
        quality, _ = assess_quality(
            result.effective_classification,
            result.status,
            {field.key for field in result.fields},
            result.association.status,
            result.co_metadata.parse_status if result.co_metadata else None,
            unreadable_pages=unreadable,
        )
        LOG.info(
            "document_job_completed document_id=%s duration_ms=%s result=%s quality=%s pages=%s "
            "ocr_pages=%s unreadable_pages=%s job_status=%s code=%s",
            job.document_id,
            int((utcnow() - job.started_at).total_seconds() * 1000) if job.started_at else 0,
            result.status.value,
            quality,
            len(pages.pages) if pages else 0,
            sum(page.ocr_attempted for page in pages.pages) if pages else 0,
            unreadable,
            current.status,
            current.failure_code,
        )

    async def stop_claim(
        self,
        job: DocumentProcessingJob,
        code: str,
        *,
        retry: bool = False,
        cancelled: bool = False,
    ) -> None:
        async with self.sessions.begin() as db:
            current = await db.scalar(
                select(DocumentProcessingJob).where(*self.fence(job)).with_for_update()
            )
            if current is None:
                return
            if retry and not cancelled:
                eligible = await db.scalar(
                    select(PropertyDocument.id)
                    .join(PropertyWorkspace, PropertyWorkspace.id == PropertyDocument.workspace_id)
                    .where(
                        PropertyDocument.id == job.document_id,
                        PropertyDocument.status == DocumentStatus.READY,
                        PropertyWorkspace.status == WorkspaceStatus.ACTIVE,
                    )
                )
                cancelled = eligible is None
            fail_job(current, code, retry=retry, cancelled=cancelled)
        LOG.info(
            "document_job_ended document_id=%s status=%s code=%s",
            job.document_id,
            current.status,
            code,
        )

    async def run_once(self) -> bool:
        async with self.engine.begin() as guard:
            async with self.sessions.begin() as db:
                job = await self.claim(guard, db)
            if job is None:
                return False
            LOG.info(
                "document_job_claimed document_id=%s attempt=%s", job.document_id, job.attempt_count
            )
            await self.run_claim(job)
            return True

    async def run_claim(self, job: DocumentProcessingJob) -> None:
        work = asyncio.create_task(self.process(job))
        pulse = asyncio.create_task(self.pulse(job))
        code = None
        retry = cancelled = False
        try:
            async with asyncio.timeout(self.config.document_job_timeout_seconds):
                done, _ = await asyncio.wait([work, pulse], return_when=asyncio.FIRST_COMPLETED)
                if work in done:
                    work.result()
                else:
                    pulse.result()
        except (JobCancelled, HTTPException):
            code, cancelled = "processing_cancelled", True
        except TimeoutError:
            code, retry = "processing_timeout", True
        except ExtractionFailure as failure:
            code, retry = failure.code, failure.retry
        except DBAPIError as failure:
            code = "processing_database_error"
            sqlstate = getattr(failure.orig, "sqlstate", None)
            retry = failure.connection_invalidated or sqlstate in TRANSIENT_SQLSTATES
        except Exception:
            code = "processing_failed"
        finally:
            work.cancel()
            pulse.cancel()
            await asyncio.gather(work, pulse, return_exceptions=True)
        if code:
            await self.stop_claim(job, code, retry=retry, cancelled=cancelled)

    async def health(self) -> dict[str, int | float]:
        async with self.sessions() as db:
            now = utcnow()
            queued, oldest = (
                await db.execute(
                    select(func.count(), func.min(DocumentProcessingJob.created_at)).where(
                        DocumentProcessingJob.status.in_(
                            [JobStatus.QUEUED, JobStatus.FAILED_RETRYABLE]
                        )
                    )
                )
            ).one()
            stale = await db.scalar(
                select(func.count())
                .select_from(DocumentProcessingJob)
                .where(
                    DocumentProcessingJob.status == JobStatus.RUNNING,
                    DocumentProcessingJob.heartbeat_at < now - timedelta(seconds=LEASE_SECONDS),
                )
            )
            return {
                "queued": queued,
                "oldest_queued_seconds": max(0, (now - oldest).total_seconds()) if oldest else 0,
                "stale_running": stale or 0,
            }


async def run(status: bool, once: bool) -> None:
    config = Settings()
    engine = create_engine(config)
    worker = DocumentWorker(engine, config, LocalPrivateStorage(config.storage_root))
    try:
        if status:
            print(json.dumps(await worker.health()))
        elif once:
            await worker.run_once()
        else:
            await worker.health()
            LOG.info("document_worker_ready")
            while True:
                try:
                    if not await worker.run_once():
                        await asyncio.sleep(1)
                except SQLAlchemyError:
                    LOG.warning("document_worker_database_unavailable")
                    await asyncio.sleep(5)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true")
    mode.add_argument("--status", action="store_true")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        asyncio.run(run(options.status, options.once))
    except KeyboardInterrupt:
        pass
    except Exception:
        LOG.error("document_worker_unavailable")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
