"""Persist document jobs and safe page readability metadata.

Revision ID: a6c2749d3e51
Revises: f83201349a10
"""

import sqlalchemy as sa

from alembic import op

revision = "a6c2749d3e51"
down_revision = "f83201349a10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("document_analyses", sa.Column("processing_version", sa.String(80)))
    op.add_column("document_analyses", sa.Column("page_readability", sa.JSON()))
    op.create_table(
        "document_processing_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "QUEUED",
                "RUNNING",
                "SUCCEEDED",
                "FAILED_RETRYABLE",
                "FAILED_TERMINAL",
                "CANCELLED",
                name="jobstatus",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("request_data", sa.JSON(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("failure_code", sa.String(80)),
        sa.CheckConstraint("attempt_count >= 0 AND attempt_count <= 3", name="attempt_bounds"),
        sa.UniqueConstraint("document_id"),
        sa.ForeignKeyConstraint(
            ["document_id", "workspace_id"],
            ["property_documents.id", "property_documents.workspace_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_document_processing_jobs_workspace_id", "document_processing_jobs", ["workspace_id"]
    )
    op.create_index(
        "ix_document_processing_jobs_claim",
        "document_processing_jobs",
        ["status", "available_at"],
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT 1 FROM document_processing_jobs "
            "WHERE status IN ('QUEUED', 'RUNNING', 'FAILED_RETRYABLE') LIMIT 1"
        )
    ):
        raise RuntimeError("Drain active document processing jobs before downgrade")
    op.drop_table("document_processing_jobs")
    op.drop_column("document_analyses", "page_readability")
    op.drop_column("document_analyses", "processing_version")
