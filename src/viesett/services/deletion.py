from datetime import datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.db.assistant_models import BuyerConversation
from viesett.db.coownership_models import CoOwnershipEvaluation
from viesett.db.intelligence_models import (
    DocumentAnalysis,
    DocumentTextArtifact,
    DueDiligenceEvaluation,
)
from viesett.db.models import (
    Account,
    DocumentRequestDraft,
    EvidenceItem,
    Finding,
    FindingEvidence,
    ObjectDeletionTask,
    PropertyDocument,
    PropertyWorkspace,
    utcnow,
)
from viesett.domain.types import WorkspaceStatus
from viesett.services.journey import erase_dependencies
from viesett.services.ownership import owned_document, owned_workspace
from viesett.storage.private import PrivateObjectStorage


async def queue_objects(db: AsyncSession, documents: list[PropertyDocument]) -> set[str]:
    keys = {document.storage_key for document in documents}
    keys.update(
        key
        for key in (
            await db.scalars(
                select(DocumentAnalysis.artifact_storage_key).where(
                    DocumentAnalysis.document_id.in_([d.id for d in documents]),
                )
            )
        ).all()
        if key is not None
    )
    keys.update(
        (
            await db.scalars(
                select(DocumentTextArtifact.storage_key).where(
                    DocumentTextArtifact.document_id.in_([d.id for d in documents]),
                )
            )
        ).all()
    )
    for key in keys:
        await db.execute(
            insert(ObjectDeletionTask)
            .values(
                storage_key=key,
            )
            .on_conflict_do_update(index_elements=["storage_key"], set_={"not_before": utcnow()})
        )
    return keys


async def purge_objects(db: AsyncSession, storage: PrivateObjectStorage) -> int:
    tasks = (
        await db.scalars(
            select(ObjectDeletionTask)
            .where(
                ObjectDeletionTask.not_before <= utcnow(),
            )
            .with_for_update(skip_locked=True)
        )
    ).all()
    count = 0
    for task in tasks:
        try:
            storage.delete(task.storage_key)
        except OSError:
            continue
        await db.delete(task)
        count += 1
    await db.commit()
    return count


async def finish_deletion(
    db: AsyncSession,
    storage: PrivateObjectStorage,
    keys: set[str],
) -> None:
    # Commit logical removal and cleanup tasks atomically before touching storage.
    await db.commit()
    await purge_objects(db, storage)
    pending = await db.scalar(
        select(ObjectDeletionTask.id)
        .where(
            ObjectDeletionTask.storage_key.in_(keys),
        )
        .limit(1)
    )
    if pending is not None:
        raise HTTPException(503, "Data is inaccessible; private object deletion pending retry")


async def delete_document(
    db: AsyncSession,
    user_id: UUID,
    workspace_id: UUID,
    document_id: UUID,
    storage: PrivateObjectStorage,
) -> None:
    await owned_workspace(db, user_id, workspace_id, lock=True)
    document = await owned_document(db, user_id, workspace_id, document_id)
    await erase_dependencies(db, workspace_id, document_id)
    await db.execute(
        delete(BuyerConversation).where(BuyerConversation.workspace_id == workspace_id)
    )
    keys = await queue_objects(db, [document])
    # Shared rule predicates can depend indirectly on a removed source. Resolve
    # all managed current conclusions before erasing their private input snapshots;
    # the next findings/requirements read recomputes against remaining sources.
    for finding in (
        await db.scalars(
            select(Finding).where(
                Finding.workspace_id == workspace_id,
                Finding.resolved_at.is_(None),
            )
        )
    ).all():
        if finding.provenance.get("source") in {"viesett.rules", "viesett.coownership"}:
            finding.resolved_at = utcnow()
    # Evaluation inputs contain private derived facts. Erase these snapshots on
    # source deletion; findings linked to the source are already removed below.
    await db.execute(
        delete(DueDiligenceEvaluation).where(
            DueDiligenceEvaluation.workspace_id == workspace_id,
        )
    )
    await db.execute(
        delete(CoOwnershipEvaluation).where(CoOwnershipEvaluation.workspace_id == workspace_id)
    )
    evidence_ids = select(EvidenceItem.id).where(EvidenceItem.document_id == document_id)
    finding_ids = select(FindingEvidence.finding_id).where(
        FindingEvidence.evidence_id.in_(evidence_ids),
    )
    await db.execute(delete(Finding).where(Finding.id.in_(finding_ids)))
    await db.execute(delete(EvidenceItem).where(EvidenceItem.document_id == document_id))
    # Drafts could have been based on the removed evidence: regenerate explicitly.
    await db.execute(
        delete(DocumentRequestDraft).where(
            DocumentRequestDraft.workspace_id == workspace_id,
        )
    )
    await db.execute(
        update(PropertyDocument)
        .where(
            PropertyDocument.workspace_id == workspace_id,
            PropertyDocument.supersedes_document_id == document_id,
        )
        .values(supersedes_document_id=None)
    )
    await db.execute(delete(PropertyDocument).where(PropertyDocument.id == document_id))
    await finish_deletion(db, storage, keys)

    from viesett.services.coownership import refresh_if_present

    await refresh_if_present(db, user_id, workspace_id)


async def delete_workspace(
    db: AsyncSession,
    user_id: UUID,
    workspace_id: UUID,
    storage: PrivateObjectStorage,
    *,
    archived_before: datetime | None = None,
) -> bool:
    workspace = await owned_workspace(db, user_id, workspace_id, lock=True)
    if archived_before is not None and (
        workspace.status != WorkspaceStatus.ARCHIVED
        or workspace.archived_at is None
        or workspace.archived_at >= archived_before
    ):
        # Revalidate scheduler candidates under the same lock used for deletion.
        await db.commit()
        return False
    documents = list(
        (
            await db.scalars(
                select(PropertyDocument).where(
                    PropertyDocument.workspace_id == workspace_id,
                )
            )
        ).all()
    )
    keys = await queue_objects(db, documents)
    await db.delete(workspace)
    await finish_deletion(db, storage, keys)
    return True


async def delete_account(
    db: AsyncSession,
    user_id: UUID,
    storage: PrivateObjectStorage,
) -> None:
    account = await db.scalar(select(Account).where(Account.id == user_id).with_for_update())
    if account is None:
        raise HTTPException(404, "Not found")
    documents = list(
        (
            await db.scalars(
                select(PropertyDocument)
                .join(PropertyWorkspace)
                .where(
                    PropertyWorkspace.owner_user_id == user_id,
                )
            )
        ).all()
    )
    keys = await queue_objects(db, documents)
    await db.delete(account)
    await finish_deletion(db, storage, keys)


async def purge_archived(
    db: AsyncSession,
    storage: PrivateObjectStorage,
    retention_days: int | None,
) -> int:
    if retention_days is None:
        return 0
    cutoff = utcnow() - timedelta(days=retention_days)
    workspaces = (
        await db.scalars(
            select(PropertyWorkspace).where(
                PropertyWorkspace.status == WorkspaceStatus.ARCHIVED,
                PropertyWorkspace.archived_at < cutoff,
            )
        )
    ).all()
    count = 0
    for workspace in workspaces:
        try:
            if await delete_workspace(
                db,
                workspace.owner_user_id,
                workspace.id,
                storage,
                archived_before=cutoff,
            ):
                count += 1
        except HTTPException as error:
            if error.status_code != 404:
                raise
            await db.rollback()
    return count
