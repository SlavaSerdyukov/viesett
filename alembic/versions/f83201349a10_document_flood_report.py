"""Add documentary flood reports.

Revision ID: f83201349a10
Revises: c82e16a7b603
"""

import sqlalchemy as sa

from alembic import op

revision = "f83201349a10"
down_revision = "c82e16a7b603"
branch_labels = None
depends_on = None

DOCUMENT_KINDS = (
    "UNKNOWN",
    "LISTING",
    "EPC",
    "ASBESTOS_CERTIFICATE",
    "ELECTRICAL_INSPECTION",
    "SOIL_CERTIFICATE",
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
        values = kinds + ("FLOOD_REPORT",) if add else kinds
        constraint = op.f(f"ck_{table}_{enum}")
        op.drop_constraint(constraint, table, type_="check")
        op.create_check_constraint(
            constraint, table, f"{column} IN (" + ", ".join(map(repr, values)) + ")"
        )


def upgrade() -> None:
    replace_kinds(True)


def downgrade() -> None:
    for table, column, _, _ in COLUMNS:
        # Keep stored files and historical interpretations intact.
        if op.get_bind().scalar(
            sa.text(f"SELECT 1 FROM {table} WHERE {column} = 'FLOOD_REPORT' LIMIT 1")
        ):
            raise RuntimeError("Cannot downgrade while documentary flood reports exist")
    replace_kinds(False)
