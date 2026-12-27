from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from viesett.api.dependencies import Runtime
from viesett.db.models import PropertyWorkspace
from viesett.db.product_models import DemoWorkspace
from viesett.domain.intelligence import AnalyzeRequest
from viesett.domain.property import ResolutionRequest
from viesett.domain.types import DocumentKind
from viesett.services.document_analysis import analyze_document
from viesett.services.document_jobs import enqueue
from viesett.services.documents import upload_document
from viesett.services.property_resolution import resolve_property
from viesett.services.public_enrichment import refresh_enrichment


async def create_dossier(
    db: AsyncSession, user: UUID, data: ResolutionRequest, context: Runtime
) -> UUID:
    workspace = PropertyWorkspace(owner_user_id=user)
    db.add(workspace)
    await db.flush()
    if context.settings.demo_mode:
        db.add(DemoWorkspace(workspace_id=workspace.id))
    await db.commit()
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
