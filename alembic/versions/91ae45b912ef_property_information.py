"""Separate informational extracts from certificates and track field coverage."""

import sqlalchemy as sa

from alembic import op

revision = "91ae45b912ef"
down_revision = "89d0ad10c954"
branch_labels = None
depends_on = None

DOCUMENT_KINDS = (
    "UNKNOWN",
    "LISTING",
    "EPC",
    "ASBESTOS_CERTIFICATE",
    "ELECTRICAL_INSPECTION",
    "SOIL_CERTIFICATE",
    "FLOOD_REPORT",
    "URBAN_PLANNING",
    "SYNDIC_MINUTES",
    "CO_OWNERSHIP_STATUTES",
    "RESERVE_FUND",
    "OTHER_PROPERTY_DOCUMENT",
    "SYNDIC_INFORMATION",
    "AGM_MINUTES",
    "EXTRAORDINARY_AGM_MINUTES",
    "BASIS_DEED",
    "CO_OWNERSHIP_REGULATIONS",
    "INTERNAL_RULES",
    "PERIODIC_CHARGE_STATEMENT",
    "BALANCE_SHEET",
    "CAPITAL_CALL",
    "RESERVE_FUND_STATEMENT",
    "OTHER_CO_OWNERSHIP_DOCUMENT",
)
ANALYSIS_KINDS = (
    "UNKNOWN",
    "EPC",
    "ASBESTOS_CERTIFICATE",
    "ELECTRICAL_INSPECTION",
    "SOIL_CERTIFICATE",
    "FLOOD_REPORT",
    "SYNDIC_INFORMATION",
    "AGM_MINUTES",
    "EXTRAORDINARY_AGM_MINUTES",
    "BASIS_DEED",
    "CO_OWNERSHIP_REGULATIONS",
    "INTERNAL_RULES",
    "PERIODIC_CHARGE_STATEMENT",
    "BALANCE_SHEET",
    "CAPITAL_CALL",
    "RESERVE_FUND_STATEMENT",
    "OTHER_CO_OWNERSHIP_DOCUMENT",
)


COLUMNS = (
    ("property_documents", "document_kind", "documentkind", DOCUMENT_KINDS),
    ("document_analyses", "effective_classification", "analysiskind", ANALYSIS_KINDS),
    ("document_analyses", "manual_classification", "manualclassification", ANALYSIS_KINDS),
)


def replace_kinds(add: bool) -> None:
    for table, column, enum, kinds in COLUMNS:
        values = kinds + ("PROPERTY_INFORMATION",) if add else kinds
        constraint = op.f(f"ck_{table}_{enum}")
        op.drop_constraint(constraint, table, type_="check")
        op.create_check_constraint(
            constraint, table, f"{column} IN (" + ", ".join(map(repr, values)) + ")"
        )


def upgrade() -> None:
    replace_kinds(True)
    op.add_column("document_analyses", sa.Column("field_coverage", sa.JSON(), nullable=True))


def downgrade() -> None:
    for table, column, _, _ in COLUMNS:
        if op.get_bind().scalar(
            sa.text(f"SELECT 1 FROM {table} WHERE {column} = 'PROPERTY_INFORMATION' LIMIT 1")
        ):
            raise RuntimeError("Retain informational documents and their analysis history")
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT FROM document_analyses WHERE field_coverage IS NOT NULL "
            "OR automated_classification->>'predicted_kind' = 'PROPERTY_INFORMATION') "
            "OR EXISTS(SELECT FROM document_processing_jobs WHERE "
            "request_data->>'manual_kind' = 'PROPERTY_INFORMATION')"
        )
    ):
        raise RuntimeError("Retain extraction diagnostics and queued corrections")
    op.drop_column("document_analyses", "field_coverage")
    replace_kinds(False)
