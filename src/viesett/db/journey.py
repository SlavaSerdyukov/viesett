"""One owner-scoped set of buyer edits. No replicated dossier facts."""

from uuid import UUID

from pydantic import JsonValue
from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from viesett.db.models import Base


class BuyerWorkflow(Base):
    __tablename__ = "buyer_workflows"
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("property_workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    version: Mapped[UUID]
    edits: Mapped[dict[str, JsonValue]] = mapped_column(JSON)
