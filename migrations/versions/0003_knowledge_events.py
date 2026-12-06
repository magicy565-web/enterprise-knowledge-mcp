"""Store immutable company knowledge revisions."""

import sqlalchemy as sa
from alembic import op

revision = "0003_knowledge_events"
down_revision = "0002_sources_parse_artifacts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "company_id",
            sa.Uuid(),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("field_id", sa.String(100), nullable=False),
        sa.Column("pack_version", sa.String(32), nullable=False),
        sa.Column("scope", sa.JSON(), nullable=False),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.Column("dedup_key", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "company_id", "revision", name="uq_knowledge_revision"),
        sa.UniqueConstraint("company_id", "dedup_key", name="uq_knowledge_dedup"),
    )


def downgrade() -> None:
    op.drop_table("knowledge_events")
