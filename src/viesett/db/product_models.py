from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from viesett.db.models import Base


class DemoWorkspace(Base):
    """Persistent synthetic-data label; cannot be submitted through workspace DTOs."""

    __tablename__ = "demo_workspaces"
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("property_workspaces.id", ondelete="CASCADE"), primary_key=True
    )


class DossierCreation(Base):
    """Short-lived per-account receipts. Deletion leaves a tombstone until expiry."""

    __tablename__ = "dossier_creations"
    owner_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    attempt: Mapped[UUID] = mapped_column(primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("property_workspaces.id", ondelete="SET NULL")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
