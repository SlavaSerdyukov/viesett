from datetime import datetime
from uuid import UUID

from pydantic import JsonValue
from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from viesett.db.models import Base, Identity, utcnow


class BuyerConversation(Identity, Base):
    __tablename__ = "buyer_conversations"
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("property_workspaces.id", ondelete="CASCADE"), index=True
    )
    language: Mapped[str] = mapped_column(String(2))
    turns: Mapped[list[dict[str, JsonValue]]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )


class AssistantUsage(Identity, Base):
    __tablename__ = "assistant_usage"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    reserved: Mapped[int]
    tokens: Mapped[int | None]
    busy_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
