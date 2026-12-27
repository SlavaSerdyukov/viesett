from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func, select

from viesett.api.dependencies import Db, UserId, runtime
from viesett.assistant.answers import suggestions
from viesett.assistant.context import snapshot
from viesett.assistant.contracts import (
    Ask,
    AssistantHome,
    ContextReview,
    Conversation,
    Language,
    NewConversation,
)
from viesett.assistant.service import access, active, ask, conversation, find, info, preview
from viesett.db.assistant_models import BuyerConversation
from viesett.db.product_models import DemoWorkspace
from viesett.services.journey import tracking_version
from viesett.services.ownership import owned_workspace

router = APIRouter(prefix="/api/v1/workspaces/{wid}/assistant")


@router.get("")
async def home(
    wid: UUID, request: Request, db: Db, user: UserId, language: Language = "en"
) -> AssistantHome:
    config = runtime(request).settings
    await owned_workspace(db, user, wid, lock=True)
    gate = await access(db, config, await db.get(DemoWorkspace, wid) is not None)
    prompts = []
    if gate.mode != "disabled":
        view = await snapshot(db, user, wid)
        prompts = suggestions(view, language)
    rows = await db.scalars(
        active(config)
        .where(BuyerConversation.workspace_id == wid)
        .order_by(BuyerConversation.updated_at.desc())
        .limit(50)
    )
    return AssistantHome(
        mode=gate.mode,
        notice=gate.notice,
        processor=gate.processor,
        region=gate.region,
        retention_days=config.assistant_retention_days,
        question_limit=config.assistant_question_limit,
        suggestions=prompts,
        conversations=[info(row) for row in rows],
    )


@router.post("/conversations", status_code=201)
async def create(
    wid: UUID, data: NewConversation, request: Request, db: Db, user: UserId
) -> Conversation:
    config = runtime(request).settings
    workspace = await owned_workspace(db, user, wid, lock=True)
    gate = await access(db, config, await db.get(DemoWorkspace, wid) is not None)
    if gate.mode == "disabled":
        raise HTTPException(503, "Assistant disabled")
    count = await db.scalar(
        select(func.count()).select_from(
            active(config).where(BuyerConversation.workspace_id == wid).subquery()
        )
    )
    if (count or 0) >= 50 or workspace.status != "ACTIVE":
        raise HTTPException(409, "Conversation limit or archived dossier")
    row = BuyerConversation(workspace_id=wid, language=data.language)
    db.add(row)
    await db.flush()
    result = conversation(row)
    await db.commit()
    return result


@router.get("/conversations/{cid}")
async def read(wid: UUID, cid: UUID, request: Request, db: Db, user: UserId) -> Conversation:
    config = runtime(request).settings
    await owned_workspace(db, user, wid)
    await find(db, config, wid, cid)
    await db.commit()
    view = await snapshot(db, user, wid)
    return conversation(
        await find(db, config, wid, cid), view.revision, await tracking_version(db, wid)
    )


@router.post("/conversations/{cid}/preview")
async def review(
    wid: UUID, cid: UUID, data: Ask, request: Request, db: Db, user: UserId
) -> ContextReview:
    app = runtime(request)
    return await preview(db, user, wid, cid, data, app.settings, app.storage)


@router.post("/conversations/{cid}/messages")
async def send(
    wid: UUID, cid: UUID, data: Ask, request: Request, db: Db, user: UserId
) -> Conversation:
    return await ask(
        db,
        user,
        wid,
        cid,
        data,
        runtime(request).settings,
        getattr(request.app.state, "assistant_provider", None),
        getattr(request.app.state, "contextual_provider", None),
        runtime(request).storage,
        getattr(request.app.state, "local_planner", None),
    )


@router.delete("/conversations/{cid}", status_code=204)
async def remove(wid: UUID, cid: UUID, request: Request, db: Db, user: UserId) -> None:
    await owned_workspace(db, user, wid, lock=True)
    await db.delete(await find(db, runtime(request).settings, wid, cid))
    await db.commit()
