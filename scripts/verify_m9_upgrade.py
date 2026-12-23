"""Extend the disposable M7.1 probe with a live job, finding and old acknowledgement."""

import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentProcessingJob
from viesett.db.models import (
    Account,
    EvidenceItem,
    Finding,
    PolicyVersion,
    PropertyDocument,
    PropertyWorkspace,
    UserPolicyAcknowledgement,
)
from viesett.db.session import create_engine, session_factory
from viesett.domain.jobs import JobStatus
from viesett.domain.types import Severity

STATE = Path(".local/m71-migration-sentinel.json")


async def run(mode: str) -> None:
    account, document, fact = map(UUID, json.loads(await asyncio.to_thread(STATE.read_text)))
    engine = create_engine(Settings())
    try:
        async with session_factory(engine)() as db:
            doc = await db.get(PropertyDocument, document)
            assert doc
            assert await db.get(Account, account) is not None
            workspace = await db.get(PropertyWorkspace, doc.workspace_id)
            assert workspace and workspace.owner_user_id == account
            item = await db.get(EvidenceItem, fact)
            assert item and item.document_id == doc.id and item.typed_value["value"] == "B"
            old = await db.scalar(
                select(PolicyVersion).where(
                    PolicyVersion.policy_type == "PRIVACY_NOTICE",
                    PolicyVersion.version == "2026-11-12-m4",
                )
            )
            assert old
            if mode == "seed":
                assert old.current
                db.add_all(
                    [
                        DocumentProcessingJob(
                            workspace_id=doc.workspace_id,
                            document_id=doc.id,
                            request_data={},
                            status=JobStatus.QUEUED,
                        ),
                        Finding(
                            workspace_id=workspace.id,
                            code="SYNTHETIC",
                            summary="Review report",
                            severity=Severity.REVIEW,
                            provenance={},
                        ),
                        UserPolicyAcknowledgement(user_id=account, policy_version_id=old.id),
                    ]
                )
                await db.commit()
                return
            assert not old.current
            expected = "2026-12-23-m91b" if mode == "verify-context" else "2026-12-20-m9"
            previous = await db.scalar(
                select(PolicyVersion).where(PolicyVersion.version == "2026-12-20-m9")
            )
            assert previous and previous.current == (mode != "verify-context")
            assert "Contextual explanations" not in previous.text
            assert await db.scalar(
                select(PolicyVersion.id).where(
                    PolicyVersion.version == expected, PolicyVersion.current.is_(True)
                )
            )
            assert await db.scalar(
                select(UserPolicyAcknowledgement.id).where(
                    UserPolicyAcknowledgement.user_id == account,
                    UserPolicyAcknowledgement.policy_version_id == old.id,
                )
            )
            assert (
                await db.scalar(select(Finding.code).where(Finding.workspace_id == workspace.id))
                == "SYNTHETIC"
            )
            job = await db.scalar(
                select(DocumentProcessingJob).where(DocumentProcessingJob.document_id == document)
            )
            assert job and job.status == JobStatus.QUEUED and job.attempt_count == 0
            print("M9 preserves the synthetic dossier, evidence, finding, acknowledgement and job")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
