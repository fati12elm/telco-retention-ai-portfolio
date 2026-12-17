"""Account operations. Secrets are digested before storage."""
from hashlib import sha256
import hmac
import secrets
import time
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException
from sqlalchemy import delete, func, insert, select, update

from api.accounts.store import audit, challenges, guard, iso, rates, sessions, users

ROLES = ('standard', 'mlops', 'admin', 'observer')
COOKIE = 'telco_session'
OTP_TTL = 600
RESEND = 60
HASHER = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=2)
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(24))


def now():
    return int(time.time())


def public_user(row):
    return {
        'id': row['id'], 'email': row['email'], 'first_name': row['first_name'], 'last_name': row['last_name'],
        'company': row['company'], 'role': row['role'], 'verified': row['verified'], 'suspended': row['suspended'],
        **{key: iso(row[key]) for key in ('created_at', 'updated_at', 'last_login')},
    }


class Accounts:
    def __init__(self, engine, secret):
        if len(secret) < 32 or secret.startswith('REPLACE-WITH-'):
            raise ValueError('AUTH_OTP_SECRET doit comporter au moins 32 caractères.')
        self.engine = engine
        self.secret = secret.encode()

    def digest(self, *values):
        return hmac.new(self.secret, '\x00'.join(values).encode(), sha256).hexdigest()

    @staticmethod
    def lock(connection):
        connection.execute(select(guard.c.id).where(guard.c.id == 1).with_for_update()).scalar_one()

    @staticmethod
    def record(connection, event, actor=None, subject=None):
        connection.execute(insert(audit).values(event=event, actor=actor, subject=subject, created_at=now()))

    def quota(self, action, ip, address, *, address_limit, ip_limit, seconds=3600):
        stamp = now()
        exceeded = False
        with self.engine.begin() as connection:
            self.lock(connection)
            connection.execute(delete(rates).where(rates.c.expires_at <= stamp))
            for scope, value, limit in [('ip', ip, ip_limit), ('address', address, address_limit)]:
                key = self.digest('quota', action, scope, str(seconds), value)
                row = connection.execute(select(rates).where(rates.c.key == key)).mappings().first()
                if not row:
                    connection.execute(insert(rates).values(key=key, expires_at=stamp + seconds, count=1))
                elif row['count'] < limit:
                    connection.execute(update(rates).where(rates.c.key == key).values(count=row['count'] + 1))
                else:
                    exceeded = True
                    break
        if exceeded:
            raise HTTPException(429, 'Limite atteinte. Réessayez plus tard.')

    @staticmethod
    def find(connection, email):
        return connection.execute(select(users).where(users.c.email == email)).mappings().first()

    def issue(self, connection, user, purpose, *, initial=False):
        if not user or user['suspended'] or user['verified'] != (purpose == 'reset'):
            return None
        condition = (challenges.c.user_id == user['id']) & (challenges.c.purpose == purpose)
        stamp = now()
        last = connection.execute(select(challenges.c.issued_at).where(condition)).scalar_one_or_none()
        if not initial and last is not None and stamp - last < RESEND:
            return None
        code = f'{secrets.randbelow(1_000_000):06}'
        nonce = secrets.token_hex(16)
        connection.execute(delete(challenges).where(condition))
        connection.execute(insert(challenges).values(user_id=user['id'], purpose=purpose, nonce=nonce,
                           digest=self.digest('otp', user['id'], purpose, nonce, code), issued_at=stamp, attempts=0))
        return code

    def register(self, fields):
        password = HASHER.hash(fields['password'])
        with self.engine.begin() as connection:
            self.lock(connection)
            if self.find(connection, fields['email']):
                return None
            stamp = now()
            row = {**fields, 'id': str(uuid4()), 'password_hash': password, 'role': 'standard',
                   'verified': False, 'suspended': False, 'created_at': stamp, 'updated_at': stamp}
            del row['password']
            connection.execute(insert(users).values(**row))
            self.record(connection, 'registered', subject=row['id'])
            return self.issue(connection, row, 'verify', initial=True)

    def resend(self, email, purpose):
        with self.engine.begin() as connection:
            self.lock(connection)
            user = self.find(connection, email)
            code = self.issue(connection, user, purpose)
            return (code, user['first_name']) if code else None

    def redeem(self, email, purpose, code, password=None):
        hashed = HASHER.hash(password) if password else None
        with self.engine.begin() as connection:
            self.lock(connection)
            user = self.find(connection, email)
            if not user or user['suspended'] or user['verified'] != (purpose == 'reset'):
                return False
            subject = user['id']
            condition = (challenges.c.user_id == subject) & (challenges.c.purpose == purpose)
            otp = connection.execute(select(challenges).where(condition)).mappings().first()
            if otp is None or now() - otp['issued_at'] >= OTP_TTL or otp['attempts'] >= 5:
                return False
            digest = self.digest('otp', subject, purpose, otp['nonce'], code)
            if not hmac.compare_digest(digest, otp['digest']):
                connection.execute(update(challenges).where(condition).values(attempts=otp['attempts'] + 1))
                return False
            connection.execute(delete(challenges).where(condition))
            fields = {'password_hash': hashed, 'has_password': True} if hashed else {'verified': True}
            connection.execute(update(users).where(users.c.id == subject).values(updated_at=now(), **fields))
            if hashed:
                connection.execute(delete(sessions).where(sessions.c.user_id == subject))
            self.record(connection, 'password_reset' if hashed else 'verified', subject=subject)
            return True

    def login(self, email, password, remember):
        with self.engine.connect() as connection:
            user = self.find(connection, email)
        try:
            HASHER.verify(user['password_hash'] if user else DUMMY_HASH, password)
        except VerifyMismatchError:
            raise HTTPException(401, 'Identifiants invalides.') from None
        if not user:
            raise HTTPException(401, 'Identifiants invalides.')
        with self.engine.begin() as connection:
            self.lock(connection)
            current = self.find(connection, email)
            if not current or current['password_hash'] != user['password_hash']:
                raise HTTPException(401, 'Identifiants invalides.')
            if current['suspended'] or not current['verified']:
                raise HTTPException(403, 'Compte suspendu.' if current['suspended'] else 'Vérifiez votre adresse e-mail.')
            token, stamp = secrets.token_urlsafe(32), now()
            ttl = 7 * 86400 if remember else 8 * 3600
            connection.execute(delete(sessions).where(sessions.c.expires_at <= stamp))
            connection.execute(insert(sessions).values(id=str(uuid4()), user_id=user['id'],
                               token_digest=self.digest('session', token), created_at=stamp, expires_at=stamp + ttl))
            connection.execute(update(users).where(users.c.id == user['id']).values(last_login=stamp))
            self.record(connection, 'login', user['id'])
        return token, ttl

    def session(self, token):
        if not token or len(token) > 100:
            return None
        with self.engine.connect() as connection:
            return connection.execute(select(users, sessions.c.id.label('session_id')).join(
                sessions, sessions.c.user_id == users.c.id,
            ).where(sessions.c.token_digest == self.digest('session', token), sessions.c.expires_at > now(),
                    users.c.verified.is_(True), users.c.suspended.is_(False))).mappings().first()

    def change_password(self, user, current, password):
        try:
            HASHER.verify(user['password_hash'], current)
        except VerifyMismatchError:
            raise HTTPException(403, 'Mot de passe actuel incorrect.') from None
        hashed = HASHER.hash(password)
        with self.engine.begin() as connection:
            self.lock(connection)
            changed = connection.execute(update(users).where(users.c.id == user['id'],
                       users.c.password_hash == user['password_hash']).values(password_hash=hashed, updated_at=now()))
            if changed.rowcount != 1:
                raise HTTPException(409, 'Le compte a changé. Reconnectez-vous.')
            connection.execute(delete(sessions).where(sessions.c.user_id == user['id']))
            connection.execute(delete(challenges).where(challenges.c.user_id == user['id']))
            self.record(connection, 'password_changed', user['id'])

    def protect_last_admin(self, connection, subject):
        if subject['role'] == 'admin' and subject['verified'] and not subject['suspended']:
            count = connection.scalar(select(func.count()).select_from(users).where(
                users.c.role == 'admin', users.c.verified.is_(True), users.c.suspended.is_(False)))
            if count <= 1:
                raise HTTPException(409, 'Le dernier administrateur actif doit être conservé.')
