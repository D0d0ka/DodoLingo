"""Link local learning profiles to shared account IDs without claiming legacy users."""
from alembic import op
import sqlalchemy as sa

revision = '35df6e42b019'
down_revision = '2c7d91e5a804'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('dodo_profile_links',
        sa.Column('account_id', sa.Integer(), primary_key=True),
        sa.Column('profile_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), unique=True))


def downgrade():
    op.drop_table('dodo_profile_links')
