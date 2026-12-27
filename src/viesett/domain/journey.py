from typing import Literal
from uuid import UUID

from viesett.domain.base import Schema
from viesett.domain.product import CitationResponse, PurchaseIntent
from viesett.domain.workflow import Decision, Key, Kind, Recipient, Stage, Status, Tracking


class Action(Tracking):
    key: Key
    kind: Kind
    stage: Stage
    recipient: Recipient
    origin: str
    title: str
    title_nl: str
    reason: str
    reason_nl: str
    request: str | None = None
    request_nl: str | None = None
    question_key: str | None = None
    finding_ids: list[UUID]
    sources: list[CitationResponse]
    options: list[Status]
    priority: int
    changed: bool = False


class EarlierAction(Tracking):
    kind: Kind
    origin: str
    stage: Stage
    recipient: Recipient
    title: str | None
    archived: Literal["CHANGED", "INACTIVE", "REOPENED"]


class PurchaseJourney(Schema):
    revision: str
    focus: Stage
    intent: PurchaseIntent | None
    decision: Decision | None
    decision_needs_review: bool
    actions: list[Action]
    history: list[EarlierAction]
    limited: bool


class HandoffItem(Schema):
    key: str
    question: str
    question_nl: str
    recipient: Recipient
    status: Status
