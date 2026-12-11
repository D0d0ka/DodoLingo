"""Add durable spaced-repetition state to learned vocabulary.

Revision ID: 2c7d91e5a804
Revises: 1b85490435e3
"""
from alembic import op
import sqlalchemy as sa

revision = '2c7d91e5a804'
down_revision = '1b85490435e3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user_vocabulary') as batch:
        batch.add_column(sa.Column('review_due_at', sa.DateTime(), nullable=False,
                                   server_default=sa.text('CURRENT_TIMESTAMP')))
        batch.add_column(sa.Column('last_reviewed_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('review_streak', sa.Integer(), nullable=False, server_default='0'))
        batch.add_column(sa.Column('review_count', sa.Integer(), nullable=False, server_default='0'))
        batch.create_index('ix_user_vocabulary_review_due_at', ['review_due_at'])


def downgrade():
    with op.batch_alter_table('user_vocabulary') as batch:
        batch.drop_index('ix_user_vocabulary_review_due_at')
        batch.drop_column('review_count')
        batch.drop_column('review_streak')
        batch.drop_column('last_reviewed_at')
        batch.drop_column('review_due_at')
