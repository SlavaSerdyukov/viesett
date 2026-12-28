"""Bounded, owner-scoped creation receipts and deletion tombstones."""

import sqlalchemy as sa

from alembic import op

revision = "f82d5d4391e0"
down_revision = "ba510a104be2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dossier_creations",
        sa.Column(
            "owner_user_id",
            sa.Uuid(),
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("attempt", sa.Uuid(), primary_key=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("property_workspaces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_dossier_creations_expires_at", "dossier_creations", ["expires_at"])


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM dossier_creations WHERE expires_at > now())")
    ):
        raise RuntimeError("Wait for active creation receipts to expire before downgrade")
    op.drop_table("dossier_creations")
