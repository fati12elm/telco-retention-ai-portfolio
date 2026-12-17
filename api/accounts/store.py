"""Persistent account data, independent from the model registry."""
import os
from datetime import datetime, timezone

from sqlalchemy import URL, BigInteger, Boolean, CheckConstraint, Column, ForeignKey, Integer, MetaData, String, Table, create_engine, event
from sqlalchemy.engine import make_url

metadata = MetaData()
users = Table(
    'users', metadata,
    Column('id', String(36), primary_key=True),
    Column('email', String(254), nullable=False, unique=True),
    Column('first_name', String(80), nullable=False),
    Column('last_name', String(80), nullable=False),
    Column('company', String(100), nullable=False),
    Column('password_hash', String(256), nullable=False),
    Column('has_password', Boolean, nullable=False, server_default='true'),
    Column('role', String(16), nullable=False),
    Column('verified', Boolean, nullable=False),
    Column('suspended', Boolean, nullable=False),
    Column('created_at', BigInteger, nullable=False),
    Column('updated_at', BigInteger, nullable=False),
    Column('last_login', BigInteger),
    CheckConstraint("role IN ('standard', 'mlops', 'admin', 'observer')", name='account_role'),
)
challenges = Table(
    'email_challenges', metadata,
    Column('user_id', ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    Column('purpose', String(12), primary_key=True),
    Column('digest', String(64), nullable=False),
    Column('nonce', String(32), nullable=False),
    Column('issued_at', BigInteger, nullable=False),
    Column('attempts', Integer, nullable=False),
)
sessions = Table(
    'user_sessions', metadata,
    Column('id', String(36), primary_key=True),
    Column('user_id', ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
    Column('token_digest', String(64), nullable=False, unique=True),
    Column('created_at', BigInteger, nullable=False),
    Column('expires_at', BigInteger, nullable=False, index=True),
)
rates = Table(
    'account_rate_limits', metadata,
    Column('key', String(64), primary_key=True),
    Column('expires_at', BigInteger, nullable=False, index=True),
    Column('count', Integer, nullable=False),
)
audit = Table(
    'account_audit', metadata,
    Column('id', Integer, primary_key=True),
    Column('event', String(40), nullable=False),
    Column('actor', String(36)),
    Column('subject', String(36)),
    Column('created_at', BigInteger, nullable=False),
)
guard = Table('account_write_guard', metadata, Column('id', Integer, primary_key=True))

oidc_flows = Table(
    'oidc_flows', metadata,
    Column('digest', String(64), primary_key=True),
    Column('payload', String(4096), nullable=False),
    Column('expires_at', BigInteger, nullable=False),
)
oidc_identities = Table(
    'oidc_identities', metadata,
    Column('provider', String(12), primary_key=True),
    Column('issuer', String(256), primary_key=True),
    Column('subject', String(256), primary_key=True),
    Column('user_id', ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
)


def database_url():
    if value := os.getenv('AUTH_DATABASE_URL'):
        return value
    return URL.create('postgresql+psycopg', username='telco', password=os.environ['AUTH_DB_PASSWORD'],
                      host=os.getenv('AUTH_DB_HOST', 'accounts-db'), database='telco_accounts')


def make_engine(url=None):
    target = make_url(url or database_url())
    options = {}
    if os.getenv('TELCO_CLOUD') == '1':
        import certifi
        if target.get_backend_name() != 'postgresql' or not (target.host or '').endswith('.neon.tech'):
            raise ValueError('Un hôte PostgreSQL Neon est requis en mode Cloud.')
        target = target.set(drivername='postgresql+psycopg').update_query_dict({
            'sslmode': 'verify-full', 'sslrootcert': certifi.where(), 'connect_timeout': '10',
        })
        options = dict(pool_size=2, max_overflow=0, pool_timeout=10, pool_recycle=240)
    engine = create_engine(target, pool_pre_ping=True, hide_parameters=True, **options)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def enable_foreign_keys(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
    return engine


def iso(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat() if value is not None else None
