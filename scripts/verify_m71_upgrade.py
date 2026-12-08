"""M7 document and evidence preservation probe for a disposable database."""

import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import text

from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentProcessingJob
from viesett.db.models import Account, EvidenceItem, PropertyDocument, PropertyWorkspace
from viesett.db.session import create_engine, session_factory
from viesett.domain.jobs import JobStatus
from viesett.domain.types import Authority, DocumentKind, DocumentStatus, SourceType
from viesett.services.auth import provision_account

STATE = Path(".local/m71-migration-sentinel.json")


async def run(mode: str) -> None:
    engine = create_engine(Settings())
    try:
        async with session_factory(engine)() as db:
            if mode == "seed":
                account, _ = await provision_account(db)
                workspace = PropertyWorkspace(owner_user_id=account.id)
                db.add(workspace)
                await db.flush()
                document = PropertyDocument(
                    workspace_id=workspace.id,
                    original_filename="synthetic-flood.pdf",
                    media_type="application/pdf",
                    size_bytes=1,
                    sha256="d" * 64,
                    document_kind=DocumentKind.FLOOD_REPORT,
                    status=DocumentStatus.READY,
                    safety_reason="synthetic",
                    storage_key="e" * 64,
                )
                db.add(document)
                await db.flush()
                item = EvidenceItem(
                    workspace_id=workspace.id,
                    document_id=document.id,
                    key="document.flood.p_score",
                    typed_value={"kind": "text", "value": "B"},
                    source_type=SourceType.DOCUMENT,
                    authority=Authority.DOCUMENTED,
                    source_version="document-extractor:waterinfo-report:1.0.0",
                    source_locator={
                        "document_id": str(document.id),
                        "page": 1,
                        "parser_version": "waterinfo-report:1.0.0",
                    },
                )
                db.add(item)
                await db.commit()
                await asyncio.to_thread(STATE.parent.mkdir, parents=True, exist_ok=True)
                await asyncio.to_thread(
                    STATE.write_text, json.dumps([str(account.id), str(document.id), str(item.id)])
                )
                return
            info = json.loads(await asyncio.to_thread(STATE.read_text))
            aid, did, eid = map(UUID, info)
            if mode == "cleanup":
                saved = await db.get(Account, aid)
                assert saved
                await db.delete(saved)
                await db.commit()
                return
            doc, fact = await db.get(PropertyDocument, did), await db.get(EvidenceItem, eid)
            assert doc and doc.document_kind == DocumentKind.FLOOD_REPORT
            assert fact and fact.authority == Authority.DOCUMENTED and fact.document_id == doc.id
            assert fact.source_locator["page"] == 1 and fact.typed_value["value"] == "B"
            if mode == "guard":
                job = DocumentProcessingJob(
                    workspace_id=doc.workspace_id,
                    document_id=doc.id,
                    request_data={},
                    status=JobStatus.QUEUED,
                )
                db.add(job)
                await db.commit()
                process = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-m",
                    "alembic",
                    "downgrade",
                    "f83201349a10",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
                _, error = await process.communicate()
                assert process.returncode != 0 and b"Drain active document processing jobs" in error
                assert (
                    await db.scalar(text("SELECT version_num FROM alembic_version"))
                    == "a6c2749d3e51"
                )
                await db.delete(job)
                await db.commit()
            print("Synthetic M7 flood document and page-backed evidence preserved")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
