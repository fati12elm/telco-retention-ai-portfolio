"""Add single-use OIDC flows and linked identities."""
from alembic import op
from sqlalchemy import Boolean, Column, true
from api.accounts.store import oidc_flows, oidc_identities

revision = '20261210_02'
down_revision = '20261210_01'


def upgrade():
    op.add_column('users', Column('has_password', Boolean, nullable=False, server_default=true()))
    oidc_flows.create(op.get_bind())
    oidc_identities.create(op.get_bind())


def downgrade():
    oidc_identities.drop(op.get_bind())
    oidc_flows.drop(op.get_bind())
    op.drop_column('users', 'has_password')
