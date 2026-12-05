"""Add source ingestion and parse artifact tables.

Revision ID: 0002_sources_parse_artifacts
Revises: 0001_create_companies
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_sources_parse_artifacts"
down_revision = "0001_create_companies"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=255), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), nullable=False),
        sa.Column("processing_status", sa.String(length=32), server_default="queued", nullable=False),
        sa.Column("processing_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "company_id", "sha256", name="uq_sources_tenant_company_sha256"
        ),
    )
    op.create_index("ix_sources_tenant_id", "sources", ["tenant_id"])
    op.create_index(
        "ix_sources_tenant_company_created",
        "sources",
        ["tenant_id", "company_id", "created_at"],
    )
    op.create_index(
        "ix_sources_tenant_status", "sources", ["tenant_id", "processing_status"]
    )

    op.create_table(
        "parse_artifacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("parser_name", sa.String(length=80), server_default="docling", nullable=False),
        sa.Column("parser_version", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="succeeded", nullable=False),
        sa.Column("markdown_key", sa.String(length=1024), nullable=True),
        sa.Column("json_key", sa.String(length=1024), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_parse_artifacts_tenant_id", "parse_artifacts", ["tenant_id"])
    op.create_index(
        "ix_parse_artifacts_tenant_source_created",
        "parse_artifacts",
        ["tenant_id", "source_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_parse_artifacts_tenant_source_created", table_name="parse_artifacts")
    op.drop_index("ix_parse_artifacts_tenant_id", table_name="parse_artifacts")
    op.drop_table("parse_artifacts")
    op.drop_index("ix_sources_tenant_status", table_name="sources")
    op.drop_index("ix_sources_tenant_company_created", table_name="sources")
    op.drop_index("ix_sources_tenant_id", table_name="sources")
    op.drop_table("sources")
