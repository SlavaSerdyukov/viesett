"""Buyer-only overlay on a locked current dossier. Never writes evidence or findings."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.db.intelligence_models import DocumentAnalysis
from viesett.db.journey import BuyerWorkflow
from viesett.db.models import PropertyDocument, utcnow
from viesett.domain.journey import Action, EarlierAction, PurchaseJourney
from viesett.domain.product import DossierSnapshotResponse, PurchaseIntent
from viesett.domain.workflow import (
    CreateTask,
    Edits,
    Record,
    RemoveTask,
    SetDecision,
    Stage,
    TrackTask,
    WorkflowChange,
)
from viesett.services.journey_actions import (
    CLOSED,
    Suggestion,
    digest,
    identity,
    options,
    suggestions,
)

MAX_PERSONAL = 50
MAX_HISTORY = 100


def personal(row: Record) -> Action:
    title = row.title or ""
    return Action(
        key=row.key,
        kind="PERSONAL",
        stage=row.stage,
        recipient=row.recipient,
        origin="buyer",
        title=title,
        title_nl=title,
        reason="Added by you. Only visible in this private journey.",
        reason_nl="Zelf toegevoegd. Alleen zichtbaar in je privétraject.",
        sources=[],
        finding_ids=[],
        priority=7,
        options=[],
    )


def current_intent(data: DossierSnapshotResponse) -> PurchaseIntent | None:
    for answer in data.context_answers:
        if (
            answer.code == "PURCHASE_INTENT"
            and not answer.review_needed
            and isinstance(answer.value, str)
        ):
            return answer.value
    return None


async def get_edits(db: AsyncSession, wid: UUID) -> BuyerWorkflow | None:
    return await db.get(BuyerWorkflow, wid, populate_existing=True)


async def tracking_version(db: AsyncSession, wid: UUID) -> str:
    """Only journey replies depend on buyer edits. Keep provider inputs unchanged."""
    await db.flush()
    value = await db.scalar(select(BuyerWorkflow.version).where(BuyerWorkflow.workspace_id == wid))
    return str(value) if value else ""


def persist(db: AsyncSession, wid: UUID, row: BuyerWorkflow | None, edits: Edits) -> BuyerWorkflow:
    if row is None:
        row = BuyerWorkflow(workspace_id=wid)
        db.add(row)
    row.edits = edits.model_dump(mode="json")
    row.version = uuid4()
    return row


async def erase_dependencies(db: AsyncSession, wid: UUID, did: UUID) -> None:
    row = await get_edits(db, wid)
    if row:
        edits = Edits.model_validate(row.edits)
        edits.records = [r for r in edits.records if did not in r.dependencies]
        persist(db, wid, row, edits)


@dataclass
class Board:
    data: DossierSnapshotResponse
    row: BuyerWorkflow | None
    edits: Edits
    generated: dict[str, Suggestion]
    revision: str

    def reconcile(self) -> bool:
        history = [r for r in self.edits.records if r.archived]
        retired = []
        pending = self.pending()
        for record in self.edits.records:
            if (
                record.archived
                or record.kind == "PERSONAL"
                or pending.intersection(record.dependencies)
            ):
                continue
            current = self.generated.get(record.key)
            if current is None or record.basis != current.basis:
                record.archived = "INACTIVE" if current is None else "CHANGED"
                retired.append(record)
        if retired:
            # Retirements belong after existing history, even at the retention limit.
            active = [r for r in self.edits.records if not r.archived]
            self.edits.records = active + (history + retired)[-MAX_HISTORY:]
        return bool(retired)

    def pending(self) -> set[UUID]:
        return {
            d.id
            for d in self.data.documents
            if d.status
            in {"QUEUED", "READING", "OCR_READING", "RETRY_SCHEDULED", "PENDING", "EXTRACTING"}
        }

    def trim(self) -> None:
        active = [r for r in self.edits.records if not r.archived]
        history = [r for r in self.edits.records if r.archived]
        self.edits.records = active + history[-MAX_HISTORY:]

    def view(self) -> PurchaseJourney:
        active = {r.key: r for r in self.edits.records if not r.archived}
        previous = [r for r in self.edits.records if r.archived]
        actions = [s.action.model_copy() for s in self.generated.values()]
        pending = self.pending()
        actions.extend(personal(r) for r in active.values() if r.kind == "PERSONAL")
        for a in actions:
            old_record = active.get(a.key)
            source = self.generated.get(a.key)
            if source and (
                pending.intersection(source.dependencies)
                or (old_record and pending.intersection(old_record.dependencies))
            ):
                # Keep the last edit private until reanalysis has a stable result.
                a.options = []
                continue
            if r := old_record:
                a.status = r.status
                a.note = r.note
                a.target_date = r.target_date
                a.completed_at = r.completed_at
            else:
                a.changed = any(old.key == a.key for old in previous)
            a.options = options(a.kind, a.status)
        actions.sort(
            key=lambda a: (
                a.status in CLOSED,
                a.status in {"REQUESTED", "AWAITING"},
                a.priority,
                a.target_date is None,
                a.target_date,
                a.origin,
            )
        )
        focus: Stage = next((a.stage for a in actions if a.status not in CLOSED), "DECISION")
        history = [EarlierAction.model_validate(r) for r in reversed(previous)]
        return PurchaseJourney(
            revision=self.revision,
            focus=focus,
            intent=current_intent(self.data),
            decision=self.edits.decision,
            decision_needs_review=self.edits.decision is not None
            and self.edits.decision_basis != identity(self.data),
            actions=actions,
            history=history,
            limited=self.data.truncated,
        )

    def apply(self, change: WorkflowChange) -> None:
        if self.data.workspace.status != "ACTIVE" or change.revision != self.revision:
            raise HTTPException(409, "Refresh the journey before editing")
        if isinstance(change, SetDecision):
            self.edits.decision = change.decision
            self.edits.decision_basis = identity(self.data) if change.decision else None
            return
        if isinstance(change, CreateTask):
            own = [r for r in self.edits.records if r.kind == "PERSONAL" and not r.archived]
            if len(own) >= MAX_PERSONAL or any(
                " ".join((r.title or "").casefold().split())
                == " ".join(change.title.casefold().split())
                for r in own
            ):
                raise HTTPException(409, "Personal action already exists or limit reached")
            self.edits.records.append(
                Record(
                    key="own_" + uuid4().hex,
                    kind="PERSONAL",
                    stage=change.stage,
                    recipient=change.recipient,
                    title=change.title,
                    origin="buyer",
                    basis="",
                    dependencies=[],
                    target_date=change.target_date,
                    note=change.note,
                )
            )
            return
        task = next((a for a in self.view().actions if a.key == change.key), None)
        if task is None:
            raise HTTPException(404, "Action unavailable")
        if isinstance(change, RemoveTask):
            if task.kind != "PERSONAL":
                raise HTTPException(422, "Only personal actions can be removed")
            self.edits.records = [r for r in self.edits.records if r.key != task.key]
            return
        self.track(task, change)
        self.trim()

    def track(self, task: Action, change: TrackTask) -> None:
        if not task.options:
            raise HTTPException(409, "Wait for document processing")
        if change.status not in task.options:
            raise HTTPException(422, "Reopen the action first")
        r = next((r for r in self.edits.records if r.key == task.key and not r.archived), None)
        if not r:
            source = self.generated[task.key]
            r = Record(
                key=task.key,
                stage=task.stage,
                recipient=task.recipient,
                kind=task.kind,
                origin=task.origin,
                basis=source.basis,
                dependencies=source.dependencies,
            )
            self.edits.records.append(r)
        if r.status in CLOSED and change.status == "OPEN":
            self.edits.records.append(r.model_copy(update={"archived": "REOPENED"}))
        if change.status != r.status:
            r.completed_at = utcnow() if change.status == "COMPLETED" else None
        r.status = change.status
        if "note" in change.model_fields_set:
            r.note = change.note
        if "target_date" in change.model_fields_set:
            r.target_date = change.target_date

    def save(self, db: AsyncSession) -> None:
        self.row = persist(db, self.data.workspace.id, self.row, self.edits)
        self.revision = self.token()

    def token(self) -> str:
        return digest(
            self.data.workspace.id,
            self.row.version if self.row else None,
            self.data.workspace.status,
            current_intent(self.data),
            [(key, x.basis) for key, x in sorted(self.generated.items())],
            [(d.id, d.analysis_id, d.status) for d in self.data.documents],
        )


async def board(db: AsyncSession, data: DossierSnapshotResponse) -> Board:
    """Caller owns the workspace lock returned by dossier(..., keep_lock=True)."""
    wid = data.workspace.id
    row = await get_edits(db, wid)
    edits = Edits.model_validate(row.edits) if row else Edits()
    superseded = {
        x
        for x in await db.scalars(
            select(PropertyDocument.supersedes_document_id).where(
                PropertyDocument.workspace_id == wid,
                PropertyDocument.status == "READY",
                PropertyDocument.supersedes_document_id.is_not(None),
            )
        )
        if x
    }
    # Hash normalized material, never run identifiers, timestamps or raw PDF bytes.
    runs = {
        r.document_id: digest(r.fields, r.co_metadata, r.field_coverage)
        for r in await db.scalars(
            select(DocumentAnalysis).where(
                DocumentAnalysis.workspace_id == wid,
                DocumentAnalysis.id.in_([d.analysis_id for d in data.documents if d.analysis_id]),
            )
        )
    }
    signatures = {
        d.id: digest(
            d.kind, d.association, d.status, d.extraction_quality, d.missing_fields, runs.get(d.id)
        )
        for d in data.documents
    }
    model = Board(data, row, edits, suggestions(data, signatures, superseded), "")
    if model.reconcile():
        model.save(db)
    model.revision = model.token()
    return model
