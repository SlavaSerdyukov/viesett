"""Separate version for optional, reviewed contextual explanations."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "91be4c0a23df"
down_revision = "91ae45b912ef"
branch_labels = None
depends_on = None

PREVIOUS = "2026-12-20-m9"
VERSION = "2026-12-23-m91b"


def current(version: str) -> None:
    op.execute("UPDATE policy_versions SET current=false WHERE policy_type='PRIVACY_NOTICE'")
    result = op.get_bind().execute(
        sa.text(
            "UPDATE policy_versions SET current=true WHERE "
            "policy_type='PRIVACY_NOTICE' AND version=:v"
        ),
        {"v": version},
    )
    if result.rowcount != 1:
        raise RuntimeError("Missing privacy notice")


def upgrade() -> None:
    op.get_bind().execute(
        sa.text("""
        INSERT INTO policy_versions (id,policy_type,version,text,current,created_at)
        SELECT :id, policy_type,:version,text || :extra,false,now()
        FROM policy_versions WHERE policy_type='PRIVACY_NOTICE' AND version=:previous
        ON CONFLICT (policy_type,version) DO NOTHING
    """),
        {
            "id": uuid4(),
            "previous": PREVIOUS,
            "version": VERSION,
            "extra": "\nContextual explanations are a separate option. Only after your review and "
            "confirmation for this question, the displayed processor may receive a minimized "
            "question, recent topics, selected facts and limitations and, where shown, short "
            "document excerpts. Retention and transfers may apply. Filtering is imperfect. "
            "Do not include others' personal data. You can use local answers instead. "
            "Explanations and cited passages in answers follow the conversation retention period. "
            "Confirmation is not a legal basis or permission on behalf of others.",
        },
    )
    current(VERSION)


def downgrade() -> None:
    # Preserve the immutable version and its acknowledgements.
    current(PREVIOUS)
