"""Create companies table."""
from alembic import op
import sqlalchemy as sa

revision = '0001_create_companies'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table('companies', sa.Column('id', sa.Uuid(), nullable=False), sa.Column('tenant_id', sa.Uuid(), nullable=False), sa.Column('name', sa.String(length=255), nullable=False), sa.Column('industry', sa.String(length=160), nullable=True), sa.Column('country', sa.String(length=2), nullable=True), sa.Column('website', sa.String(length=2048), nullable=True), sa.Column('profile_status', sa.String(length=32), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False), sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_companies_tenant_id', 'companies', ['tenant_id'])
    op.create_index('ix_companies_tenant_created', 'companies', ['tenant_id', 'created_at'])
    op.create_index('ix_companies_tenant_name', 'companies', ['tenant_id', 'name'])

def downgrade() -> None:
    op.drop_index('ix_companies_tenant_name', table_name='companies')
    op.drop_index('ix_companies_tenant_created', table_name='companies')
    op.drop_index('ix_companies_tenant_id', table_name='companies')
    op.drop_table('companies')
