"""Private preparation state, initialized lazily on the first edit."""

import sqlalchemy as sa

from alembic import op

revision = "ba510a104be2"
down_revision = "91be4c0a23df"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "buyer_workflows",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("property_workspaces.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("version", sa.Uuid(), nullable=False),
        sa.Column("edits", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM buyer_workflows)")):
        raise RuntimeError("Downgrade would discard private buyer workflow data")
    op.drop_table("buyer_workflows")
