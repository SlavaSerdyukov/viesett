from uuid import UUID

from fastapi import APIRouter

from viesett.api.dependencies import Db, UserId
from viesett.domain.journey import HandoffItem, PurchaseJourney
from viesett.domain.workflow import WorkflowChange
from viesett.services.dossier import dossier
from viesett.services.journey import Board, board

router = APIRouter(prefix="/api/v1/workspaces/{wid}/journey")


async def locked(wid: UUID, db: Db, user: UserId) -> Board:
    return await board(db, await dossier(db, user, wid, keep_lock=True))


@router.get("")
async def read(wid: UUID, db: Db, user: UserId) -> PurchaseJourney:
    result = (await locked(wid, db, user)).view()
    await db.commit()
    return result


@router.post("")
async def update(wid: UUID, change: WorkflowChange, db: Db, user: UserId) -> PurchaseJourney:
    model = await locked(wid, db, user)
    model.apply(change)
    model.save(db)
    result = model.view()
    await db.commit()
    return result


@router.get("/handoff")
async def handoff(wid: UUID, db: Db, user: UserId) -> list[HandoffItem]:
    model = await locked(wid, db, user)
    result = [
        HandoffItem(
            key=a.key,
            question=a.request,
            question_nl=a.request_nl,
            recipient=a.recipient,
            status=a.status,
        )
        for a in model.view().actions
        if a.request
        and a.request_nl
        and a.options
        and a.kind != "PERSONAL"
        and a.status != "DISMISSED"
    ]
    await db.commit()
    return result
