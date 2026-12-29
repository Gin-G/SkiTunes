"""admin and import rights on the account

Revision ID: c91d5e72b8f3
Revises: b7e3c1f04a2d
Create Date: 2026-12-29

Replaces the email lists that were hardcoded in the views. Accounts on those
lists keep the rights they had.
"""
from alembic import op
import sqlalchemy as sa


revision = 'c91d5e72b8f3'
down_revision = 'b7e3c1f04a2d'
branch_labels = None
depends_on = None

ADMINS = ['nickco7@gmail.com', 'sgmorgan16@gmail.com']
IMPORTERS = ['ncote@ucar.edu']


def upgrade():
    # Server defaults keep the previous release working during a rollout.
    for name in ('is_admin', 'can_import'):
        op.add_column('Users', sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.false()))
    users = sa.table('Users', sa.column('Email', sa.String),
                     sa.column('is_admin', sa.Boolean), sa.column('can_import', sa.Boolean))
    op.execute(users.update().where(users.c.Email.in_(ADMINS)).values(is_admin=True))
    op.execute(users.update().where(users.c.Email.in_(IMPORTERS)).values(can_import=True))


def downgrade():
    with op.batch_alter_table('Users') as batch:
        batch.drop_column('can_import')
        batch.drop_column('is_admin')
