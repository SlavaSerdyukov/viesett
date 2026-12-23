"""Exercise M9.1A downgrade guards using only the disposable M7.1/M9 CI sentinel."""

import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis, DocumentProcessingJob
from viesett.db.models import PropertyDocument
from viesett.db.session import create_engine, session_factory
from viesett.domain.types import DocumentKind

STATE = Path(".local/m71-migration-sentinel.json")


async def expect_guard(db: AsyncSession, reason: bytes) -> None:
    await db.commit()
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "alembic",
        "downgrade",
        "89d0ad10c954",
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    _, error = await process.communicate()
    assert process.returncode != 0 and reason in error
    assert await db.scalar(text("SELECT version_num FROM alembic_version")) == "91ae45b912ef"


async def run() -> None:
    _, did, _ = map(UUID, json.loads(await asyncio.to_thread(STATE.read_text)))
    engine = create_engine(Settings())
    try:
        async with session_factory(engine)() as db:
            doc = await db.get(PropertyDocument, did)
            assert doc and doc.document_kind == DocumentKind.FLOOD_REPORT
            job = await db.scalar(
                select(DocumentProcessingJob).where(DocumentProcessingJob.document_id == did)
            )
            assert job and job.status == "QUEUED" and job.request_data == {}
            reason = b"Retain extraction diagnostics and queued corrections"
            job.request_data = {"manual_kind": "PROPERTY_INFORMATION"}
            await expect_guard(db, reason)
            job.request_data = {}
            doc.document_kind = DocumentKind.PROPERTY_INFORMATION
            await expect_guard(db, b"Retain informational documents")
            doc.document_kind = DocumentKind.FLOOD_REPORT
            analysis = DocumentAnalysis(
                workspace_id=doc.workspace_id,
                document_id=did,
                generation=1,
                status="READY",
                automated_classification={},
                correction_recorded=False,
                effective_classification="FLOOD_REPORT",
                association={},
                fields=[],
                field_coverage={"document.flood.p_score": "EXTRACTED"},
                evidence_ids=[],
                page_count=1,
                parser_version="synthetic",
                source_sha256=doc.sha256,
                retry_eligible=False,
            )
            db.add(analysis)
            await expect_guard(db, reason)
            await db.delete(analysis)
            await db.commit()
            print("M9.1A retains queued corrections, informational documents and field coverage")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run())
