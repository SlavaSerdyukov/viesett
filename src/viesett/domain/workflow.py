"""Only buyer edits and opaque dependency handles are persisted or privately exported."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, field_validator

from viesett.domain.base import Schema

Stage = Literal["DISCOVERY", "COLLECTION", "REVIEW", "CLARIFICATIONS", "DECISION", "NOTARY"]
Recipient = Literal["SELLER", "AGENT", "NOTARY", "SYNDIC", "SPECIALIST", "BUYER"]
Status = Literal["OPEN", "IN_PROGRESS", "REQUESTED", "AWAITING", "COMPLETED", "DISMISSED"]
Kind = Literal[
    "IDENTITY",
    "CONTEXT",
    "REQUEST",
    "COPY",
    "ASSOCIATION",
    "ISSUE",
    "CONFLICT",
    "QUESTION",
    "REVIEW",
    "HANDOFF",
    "PERSONAL",
]
Decision = Literal["REVIEWING", "PAUSED", "STOPPED"]
Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=140, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
]
Note = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=600, pattern=r"^[^\x00-\x08\x0b-\x1f\x7f]*$"
    ),
]
Key = Annotated[str, StringConstraints(pattern=r"^(sys|own)_[a-f0-9]{32}$")]


class Tracking(Schema):
    status: Status = "OPEN"
    target_date: date | None = None
    note: Note = ""
    completed_at: datetime | None = None


class Record(Tracking):
    key: Key
    kind: Kind
    stage: Stage
    recipient: Recipient
    title: Title | None = None  # Only personal tasks
    origin: str
    basis: str
    dependencies: list[UUID]
    archived: Literal["CHANGED", "INACTIVE", "REOPENED"] | None = None


class Edits(Schema):
    records: list[Record] = Field(default_factory=list)
    decision: Decision | None = None
    decision_basis: str | None = None


class WorkflowExport(Schema):
    workspace_id: UUID
    edits: Edits


class Change(Schema):
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")


class DatedChange(Change):
    target_date: date | None = None
    note: Note = ""

    @field_validator("target_date", mode="before")
    @classmethod
    def calendar_day(cls, value: object) -> object:
        if (
            value is not None
            and not isinstance(value, date)
            and (
                not isinstance(value, str)
                or len(value) != 10
                or value[4:5] != "-"
                or value[7:8] != "-"
            )
        ):
            raise ValueError("Use a calendar date")
        return value


class CreateTask(DatedChange):
    operation: Literal["create"]
    title: Title
    stage: Stage
    recipient: Recipient = "BUYER"


class TrackTask(DatedChange):
    operation: Literal["track"]
    key: Key
    status: Status


class RemoveTask(Change):
    operation: Literal["remove"]
    key: Key


class SetDecision(Change):
    operation: Literal["decide"]
    decision: Decision | None


WorkflowChange = Annotated[
    CreateTask | TrackTask | RemoveTask | SetDecision, Field(discriminator="operation")
]
