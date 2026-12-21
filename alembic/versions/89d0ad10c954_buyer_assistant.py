"""Private assistant conversations, account budgets and scoped notice."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "89d0ad10c954"
down_revision = "a6c2749d3e51"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "buyer_conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("property_workspaces.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("turns", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )
    op.create_table(
        "assistant_usage",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("reserved", sa.Integer(), nullable=False),
        sa.Column("tokens", sa.Integer()),
        sa.Column("busy_until", sa.DateTime(timezone=True)),
    )
    bind = op.get_bind()
    bind.execute(
        sa.text("""
        INSERT INTO policy_versions (id,policy_type,version,text,current,created_at)
        SELECT :id, policy_type,'2026-12-20-m9',text || :extra,false,now()
        FROM policy_versions WHERE policy_type='PRIVACY_NOTICE' AND version='2026-11-12-m4'
        ON CONFLICT (policy_type,version) DO NOTHING
    """),
        {
            "id": uuid4(),
            "extra": "\nOptional Buyer Assistant: questions and grounded answers are "
            "kept privately for the displayed inactivity period, available for export "
            "and deletion. "
            "When you request external assistance, the named reviewed processor receives selected "
            "structured observations and question topics for explanation. No PDFs or full text. "
            "Provider retention may apply. Account usage counters limit requests. Avoid personal "
            "and financial details. Acknowledgement does not grant consent for third parties.",
        },
    )
    current("2026-12-20-m9")


def current(version: str) -> None:
    op.execute("UPDATE policy_versions SET current=false WHERE policy_type='PRIVACY_NOTICE'")
    op.get_bind().execute(
        sa.text(
            "UPDATE policy_versions SET current=true "
            "WHERE policy_type='PRIVACY_NOTICE' AND version=:version"
        ),
        {"version": version},
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT FROM buyer_conversations) OR EXISTS(SELECT FROM assistant_usage)"
        )
    ):
        raise RuntimeError("Clear assistant history and usage before downgrade")
    current("2026-11-12-m4")
    op.drop_table("assistant_usage")
    op.drop_table("buyer_conversations")
