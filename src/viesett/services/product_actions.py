import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.api.dependencies import Runtime
from viesett.db.models import Account, PropertyWorkspace, utcnow
from viesett.db.product_models import DemoWorkspace, DossierCreation
from viesett.db.property_models import PropertyResolution
from viesett.domain.intelligence import AnalyzeRequest
from viesett.domain.property import ResolutionRequest, ResolutionStatus
from viesett.domain.types import DocumentKind
from viesett.services.document_analysis import analyze_document
from viesett.services.document_jobs import enqueue
from viesett.services.documents import upload_document
from viesett.services.property_resolution import resolve_property
from viesett.services.public_enrichment import refresh_enrichment


async def purge_creations(db: AsyncSession) -> None:
    await db.execute(delete(DossierCreation).where(DossierCreation.expires_at <= utcnow()))


def creation_expiry(attempt: UUID) -> datetime:
    # A time-bound UUID prevents replays after the last tombstone has been purged.
    now = utcnow()
    issued_ms = attempt.int >> 80
    if attempt.version != 7 or issued_ms > int((now + timedelta(minutes=5)).timestamp() * 1000):
        raise HTTPException(422, "Use a current UUIDv7 creation key")
    expires = datetime.fromtimestamp(issued_ms / 1000, UTC) + timedelta(hours=24)
    if expires <= now:
        raise HTTPException(410, "Creation attempt expired")
    return expires


async def create_dossier(
    db: AsyncSession,
    user: UUID,
    data: ResolutionRequest,
    context: Runtime,
    attempt: UUID | None = None,
) -> UUID:
    if attempt is not None:
        # Serialize only the reservation. resolve_property commits before any network I/O.
        await db.execute(select(Account.id).where(Account.id == user).with_for_update())
        expiry = creation_expiry(attempt)
        digest = sha256(attempt.bytes + data.model_dump_json().encode()).hexdigest()
        receipt = await db.get(DossierCreation, (user, attempt))
        if receipt:
            if receipt.payload_hash != digest:
                raise HTTPException(409, "Creation key already used for another request")
            if receipt.workspace_id is None:
                raise HTTPException(410, "Dossier deleted")
            wid = receipt.workspace_id
            await db.commit()
            # A concurrent replay can see the reservation during official I/O.
            # Poll without holding a connection, bounded by one source operation.
            loop = asyncio.get_running_loop()
            deadline = loop.time() + context.settings.source_operation_timeout
            delay = 0.05
            while loop.time() < deadline:
                status = await db.scalar(
                    select(PropertyResolution.status).where(
                        PropertyResolution.workspace_id == wid, PropertyResolution.generation == 1
                    )
                )
                await db.commit()
                if status != ResolutionStatus.IN_PROGRESS:
                    break
                await asyncio.sleep(min(delay, max(0, deadline - loop.time())))
                delay = min(delay * 2, 0.5)
            return wid
        await purge_creations(db)
    workspace = PropertyWorkspace(owner_user_id=user)
    db.add(workspace)
    await db.flush()
    if context.settings.demo_mode:
        db.add(DemoWorkspace(workspace_id=workspace.id))
    if attempt is not None:
        db.add(
            DossierCreation(
                owner_user_id=user,
                attempt=attempt,
                workspace_id=workspace.id,
                payload_hash=digest,
                expires_at=expiry,
            )
        )
    # Independent official relationship validation; no client result is trusted.
    await resolve_property(db, user, workspace.id, data, context.sources, context.settings)
    return workspace.id


async def intake(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    content: bytes,
    filename: str,
    media: str,
    context: Runtime,
    *,
    inline_demo: bool = False,
) -> UUID:
    background = context.settings.document_background_processing and not inline_demo
    document, _ = await upload_document(
        db,
        user,
        wid,
        content,
        filename,
        media,
        DocumentKind.UNKNOWN,
        context.settings.max_upload_bytes,
        context.storage,
        context.pipeline,
        defer_commit=background,
    )
    if document.status == "READY" and background:
        await enqueue(db, user, wid, document.id, AnalyzeRequest(), explicit=False)
    elif document.status == "READY":
        settings = context.settings.model_copy(
            update={"ocr_executable": None, "ocr_portable": False}
        )
        await analyze_document(
            db, user, wid, document.id, AnalyzeRequest(), settings, context.storage
        )
    elif background:
        await db.commit()
    return document.id


async def seed_demo(db: AsyncSession, user: UUID, context: Runtime) -> UUID:
    from viesett.db.models import EvidenceItem, utcnow
    from viesett.demo_documents import AGM_NL, DEED_NL, ELECTRICAL, EPC, SYNDIC_NL, text_pdf
    from viesett.domain.types import Authority, SourceType
    from viesett.domain.workflow import CreateTask, TrackTask
    from viesett.services.dossier import dossier
    from viesett.services.journey import board

    wid = await create_dossier(
        db, user, ResolutionRequest(query="Teststraat 42, 9000 Gent"), context
    )
    await refresh_enrichment(db, user, wid, context.sources, context.settings)
    extra = []
    if context.settings.assistant_provider == "simulated":
        from viesett.demo_documents import ASBESTOS

        extra.append(("Asbestos demo.pdf", ASBESTOS))
    for filename, text in [
        *extra,
        (
            "Waterinfo demo.pdf",
            "Overstromingsrapport 12/11/2026\nIdentificatie perceel en gebouwen\n"
            "Perceelscore (P-score): B\nGebouwenscore (G-score): C\nwaterinfo.be\n",
        ),
        ("EPC demo.pdf", EPC),
        ("Electrical demo.pdf", ELECTRICAL),
        ("Basis deed demo.pdf", DEED_NL),
        ("AGM 2026 demo.pdf", AGM_NL),
        ("Syndic demo.pdf", SYNDIC_NL),
    ]:
        if filename.startswith("EPC"):
            text += (
                "\nDEMO transaction context: qualifying transfer = true; "
                "EPC exemption = false; ground transfer = true.\n"
                "DEMO: renovation exemption = false; inherited renovation obligation = false.\n"
            )
        await intake(
            db, user, wid, text_pdf(text), filename, "application/pdf", context, inline_demo=True
        )
    # Fictional explicit transaction facts, never asserted as real official data.
    epc = await db.scalar(
        __import__("sqlalchemy")
        .select(EvidenceItem)
        .where(EvidenceItem.workspace_id == wid, EvidenceItem.key == "document.epc.label")
    )
    assert epc and epc.document_id
    for key, value, kind in [
        ("transaction.qualifying_transfer", True, "boolean"),
        ("transaction.epc_exemption", False, "boolean"),
        ("transaction.ground_transfer", True, "boolean"),
        ("transaction.renovation_exemption", False, "boolean"),
        ("transaction.existing_renovation_obligation", False, "boolean"),
    ]:
        db.add(
            EvidenceItem(
                workspace_id=wid,
                document_id=epc.document_id,
                key=key,
                typed_value={"kind": kind, "value": value},
                source_type=SourceType.DOCUMENT,
                authority=Authority.DOCUMENTED,
                source_locator={
                    "document_id": str(epc.document_id),
                    "page": 1,
                    "section": "Explicit synthetic transaction context — DEMO ONLY",
                },
                confidence=1,
                observed_at=utcnow(),
            )
        )
    await db.commit()
    model = await board(db, await dossier(db, user, wid, keep_lock=True))
    for action in model.view().actions:
        if action.origin == "FL_SOIL_REQUIRED":
            model.apply(
                TrackTask(
                    operation="track", revision=model.revision, key=action.key, status="AWAITING"
                )
            )
    model.apply(
        CreateTask(
            operation="create",
            revision=model.revision,
            title="Visit the property · Plaatsbezoek",
            stage="DISCOVERY",
        )
    )
    model.apply(
        TrackTask(
            operation="track",
            revision=model.revision,
            key=model.edits.records[-1].key,
            status="COMPLETED",
        )
    )
    model.save(db)
    await db.commit()
    return wid
