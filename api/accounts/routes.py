"""Auth endpoints, session cookies and server-side role enforcement."""
from collections import Counter
import logging
import smtplib
import ssl
from os import getenv
from typing import Annotated, Literal
from urllib.parse import urlsplit

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, Security
from fastapi.security import APIKeyCookie
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import SQLAlchemyError

from api.accounts.mail import send_mail
from api.accounts.service import COOKIE, HASHER, ROLES, public_user, now
from api.accounts.store import audit, iso, sessions, users

router = APIRouter(prefix='/auth', tags=['Compte et sessions'], responses={
    403: {'description': 'Origine, identifiants ou rôle incompatibles avec l’opération.'},
    429: {'description': 'Limite de tentatives ou d’envois atteinte.'},
})
admin_router = APIRouter(prefix='/admin', tags=['Administration'])
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Code = Annotated[str, StringConstraints(pattern=r'^[0-9]{6}$')]


class StrictBody(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Address(StrictBody):
    email: str = Field(max_length=254)

    @field_validator('email')
    @classmethod
    def normalized_email(cls, value):
        try:
            return validate_email(value.strip(), check_deliverability=False,
                                  test_environment=getenv('AUTH_ALLOW_TEST_EMAIL') == '1').normalized.casefold()
        except EmailNotValidError:
            raise ValueError('Adresse e-mail invalide.') from None


class Profile(StrictBody):
    first_name: ShortText
    last_name: ShortText
    company: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ''


class NewPassword(StrictBody):
    password: Password
    confirmation: Password

    @model_validator(mode='after')
    def matching(self):
        if self.password != self.confirmation:
            raise ValueError('Les mots de passe doivent être identiques.')
        if self.password.isspace() or len(set(self.password)) < 5:
            raise ValueError('Choisissez un mot de passe moins prévisible.')
        return self


class Registration(Address, Profile, NewPassword):
    accepted_terms: Literal[True]


class Login(Address):
    password: str = Field(min_length=1, max_length=128)
    remember: bool = False


class Verification(Address):
    code: Code


class Reset(Verification, NewPassword):
    pass


class PasswordChange(NewPassword):
    current: str = Field(min_length=1, max_length=128)


class Confirm(StrictBody):
    current: str = Field(min_length=1, max_length=128)


class AdminChange(StrictBody):
    role: Literal['standard', 'mlops', 'admin', 'observer']
    suspended: bool
    confirmed: Literal[True]


def service(request):
    account = getattr(request.app.state, 'accounts', None)
    if account is None:
        raise HTTPException(503, 'Service de comptes indisponible.')
    return account


def configured_origin():
    origin = getenv('AUTH_ORIGIN', 'http://127.0.0.1:8501')
    parsed = urlsplit(origin)
    loopback = parsed.hostname in ('127.0.0.1', 'localhost', '::1')
    if (not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query
            or parsed.fragment or (parsed.scheme != 'https' and not (loopback and parsed.scheme == 'http'))):
        raise ValueError('AUTH_ORIGIN doit être une origine HTTPS, sauf en local sur la boucle de retour.')
    return origin


def csrf(request: Request):
    origin = request.headers.get('origin')
    trusted = configured_origin()
    if origin != trusted or request.headers.get('X-Telco-Request') != '1':
        raise HTTPException(403, 'Origine de la requête refusée.')


session_cookie = APIKeyCookie(name=COOKIE, scheme_name='TelcoSession', auto_error=False,
                              description='Cookie de session HttpOnly émis par le portail de connexion.')


def session_user(request: Request, token=Security(session_cookie)):
    try:
        user = service(request).session(token)
    except SQLAlchemyError:
        raise HTTPException(503, 'Service de comptes indisponible.') from None
    if not user:
        raise HTTPException(401, 'Session absente ou expirée.')
    return user


def admin_user(user=Depends(session_user)):
    if user['role'] != 'admin':
        raise HTTPException(403, 'Accès administrateur requis.')
    return user


def client_ip(request):
    return request.client.host if request.client else 'unknown'


def send_safely(email, template, code=None, first_name=None, *, account=None):
    if account is not None and (getenv('AUTH_SMTP_PROFILE') == 'gmail' or getenv('AUTH_MAIL_TRANSPORT') == 'gmail-api'):
        # A shared application ceiling, independent of Gmail’s account-wide limits.
        try:
            account.quota('gmail-submission', 'all', 'all', address_limit=120, ip_limit=120, seconds=86400)
        except HTTPException:
            logging.getLogger('uvicorn.error').warning('Plafond local des soumissions Gmail atteint.')
            return
    if code:
        logging.getLogger('uvicorn.error').info('Code à usage unique généré (%s).', template)
    try:
        send_mail(email, template, code, first_name)
    except (OSError, ValueError, smtplib.SMTPException) as error:
        if isinstance(error, ssl.SSLError):
            reason = 'tls'
        elif isinstance(error, smtplib.SMTPResponseException):
            reason = 'rejet temporaire' if 400 <= error.smtp_code < 500 else 'rejet SMTP'
        elif isinstance(error, smtplib.SMTPRecipientsRefused):
            reason = 'destinataire refusé'
        elif isinstance(error, OSError):
            reason = 'transport indisponible'
        else:
            reason = 'configuration'
        logging.getLogger('uvicorn.error').warning('Soumission SMTP impossible (%s).', reason)


def set_session_cookie(response, token, max_age):
    response.set_cookie(COOKIE, token, max_age=max_age, httponly=True, samesite='lax',
                        secure=urlsplit(configured_origin()).scheme == 'https', path='/')


def clear_cookie(response):
    set_session_cookie(response, '', 0)


ACCEPTED = {'message': 'Demande reçue. Consultez vos e-mails et vos indésirables. Si aucun code n’arrive, '
                       'demandez un nouveau code après une minute.'}
WRITE = [Depends(csrf)]


@router.post('/register', status_code=202, dependencies=WRITE)
def register(body: Registration, request: Request, tasks: BackgroundTasks):
    account = service(request)
    account.quota('verify-email', client_ip(request), body.email, address_limit=5, ip_limit=28)
    code = account.register(body.model_dump(exclude={'confirmation', 'accepted_terms'}))
    if code:
        tasks.add_task(send_safely, body.email, 'verify', code, body.first_name, account=account)
    return ACCEPTED


@router.post('/resend-code', status_code=202, dependencies=WRITE)
@router.post('/forgot-password', status_code=202, dependencies=WRITE)
def send_code(body: Address, request: Request, tasks: BackgroundTasks):
    account = service(request)
    purpose = 'reset' if request.url.path.endswith('forgot-password') else 'verify'
    account.quota(f'{purpose}-email', client_ip(request), body.email, address_limit=5, ip_limit=28)
    challenge = account.resend(body.email, purpose)
    if challenge:
        code, first_name = challenge
        tasks.add_task(send_safely, body.email, purpose, code, first_name, account=account)
    return ACCEPTED


def redeem(request, body, purpose, tasks, password=None):
    account = service(request)
    account.quota(f'{purpose}-redeem', client_ip(request), body.email, address_limit=15, ip_limit=80)
    if not account.redeem(body.email, purpose, body.code, password):
        raise HTTPException(400, 'Code incorrect ou expiré. Demandez un nouveau code si nécessaire.')
    logging.getLogger('uvicorn.error').info('Code à usage unique vérifié (%s).', purpose)
    tasks.add_task(send_safely, body.email, 'welcome' if purpose == 'verify' else 'password', account=account)
    return {'message': 'Vous pouvez maintenant vous connecter.'}


@router.post('/verify-email', dependencies=WRITE)
def verify_email(body: Verification, request: Request, response: Response, tasks: BackgroundTasks):
    from api.accounts.oidc import sign_in_after_verification
    result = redeem(request, body, 'verify', tasks)
    if sign_in_after_verification(service(request), request, response, body.email):
        return {'message': 'Votre adresse est vérifiée.', 'next': '/espace/'}
    return result


@router.post('/reset-password', dependencies=WRITE)
def reset_password(body: Reset, request: Request, tasks: BackgroundTasks):
    return redeem(request, body, 'reset', tasks, body.password)


@router.post('/login', dependencies=WRITE)
def login(body: Login, request: Request, response: Response):
    account = service(request)
    account.quota('login', client_ip(request), body.email, address_limit=10, ip_limit=65, seconds=900)
    token, ttl = account.login(body.email, body.password, body.remember)
    old = account.session(request.cookies.get(COOKIE))
    if old:
        with account.engine.begin() as connection:
            connection.execute(delete(sessions).where(sessions.c.id == old['session_id']))
    set_session_cookie(response, token, ttl if body.remember else None)
    return {'message': 'Connexion réussie.'}


@router.post('/logout', status_code=204, dependencies=WRITE)
def logout(request: Request, response: Response):
    account = service(request)
    user = account.session(request.cookies.get(COOKIE))
    if user:
        with account.engine.begin() as connection:
            connection.execute(delete(sessions).where(sessions.c.id == user['session_id']))
            account.record(connection, 'logout', user['id'])
    clear_cookie(response)


@router.get('/me')
def me(request: Request, user=Depends(session_user)):
    from api.accounts.store import oidc_identities
    with service(request).engine.connect() as conn:
        methods = conn.execute(select(oidc_identities.c.provider).where(
            oidc_identities.c.user_id == user['id'], oidc_identities.c.provider == 'google').distinct()).scalars().all()
    return {**public_user(user), 'has_password': user['has_password'], 'identity_providers': sorted(methods), 'google_available': all(
        getenv('AUTH_OIDC_GOOGLE_CLIENT_' + suffix) for suffix in ('ID', 'SECRET'))}


@router.get('/session-check', status_code=204, include_in_schema=False)
def check_session(_user=Depends(session_user)):
    return Response(status_code=204)


@router.patch('/profile', dependencies=WRITE)
def profile(body: Profile, request: Request, user=Depends(session_user)):
    with service(request).engine.begin() as connection:
        connection.execute(update(users).where(users.c.id == user['id']).values(**body.model_dump(), updated_at=now()))
    return {'message': 'Profil enregistré.'}


@router.post('/change-password', status_code=204, dependencies=WRITE)
def change_password(body: PasswordChange, request: Request, response: Response, tasks: BackgroundTasks,
                    user=Depends(session_user)):
    account = service(request)
    account.quota('password-change', client_ip(request), user['id'], address_limit=10, ip_limit=40, seconds=900)
    account.change_password(user, body.current, body.password)
    tasks.add_task(send_safely, user['email'], 'password', account=account)
    clear_cookie(response)


@router.get('/sessions')
def active_sessions(request: Request, user=Depends(session_user)):
    with service(request).engine.connect() as connection:
        rows = connection.execute(select(sessions.c.id, sessions.c.created_at, sessions.c.expires_at).where(
            sessions.c.user_id == user['id'], sessions.c.expires_at > now(),
        ).order_by(sessions.c.created_at.desc())).mappings()
        return [{'id': row['id'], 'created_at': iso(row['created_at']), 'expires_at': iso(row['expires_at']),
                 'current': row['id'] == user['session_id']} for row in rows]


@router.delete('/sessions/{session_id}', status_code=204, dependencies=WRITE)
def revoke_session(session_id: str, request: Request, response: Response, user=Depends(session_user)):
    account = service(request)
    with account.engine.begin() as connection:
        removed = connection.execute(delete(sessions).where(sessions.c.user_id == user['id'],
                                                             sessions.c.id == session_id))
        if removed.rowcount != 1:
            raise HTTPException(404, 'Session introuvable.')
        account.record(connection, 'session_revoked', user['id'])
    if session_id == user['session_id']:
        clear_cookie(response)


@router.delete('/account', status_code=204, dependencies=WRITE)
def delete_account(body: Confirm, request: Request, response: Response, user=Depends(session_user)):
    account = service(request)
    account.quota('account-delete', client_ip(request), user['id'], address_limit=5, ip_limit=20)
    from argon2.exceptions import VerifyMismatchError
    try:
        HASHER.verify(user['password_hash'], body.current)
    except VerifyMismatchError:
        raise HTTPException(403, 'Mot de passe actuel incorrect.') from None
    with account.engine.begin() as connection:
        account.lock(connection)
        current = account.find(connection, user['email'])
        if not current or current['password_hash'] != user['password_hash']:
            raise HTTPException(409, 'Le compte a changé.')
        account.protect_last_admin(connection, current)
        connection.execute(delete(users).where(users.c.id == user['id']))
        account.record(connection, 'account_deleted', user['id'])
    clear_cookie(response)


@admin_router.get('/users')
def list_users(request: Request, page: int = 1, search: str = '', role: str = '', state: str = '',
               _admin=Depends(admin_user)):
    if not 1 <= page <= 10000 or len(search) > 100 or role not in ('', *ROLES) or state not in ('', 'active', 'pending', 'suspended'):
        raise HTTPException(422, 'Filtres non valides.')
    query = select(users)
    if search.strip():
        query = query.where(users.c.email.icontains(search.strip(), autoescape=True))
    if role:
        query = query.where(users.c.role == role)
    if state:
        query = query.where(users.c.suspended.is_(state == 'suspended'))
        if state != 'suspended':
            query = query.where(users.c.verified.is_(state == 'active'))
    with service(request).engine.connect() as connection:
        total = connection.scalar(select(func.count()).select_from(query.subquery()))
        rows = connection.execute(query.order_by(users.c.created_at.desc(), users.c.id).offset((page - 1) * 20)
                                  .limit(20)).mappings()
        return {'total': total, 'page': page, 'items': [public_user(row) for row in rows]}


@admin_router.get('/overview')
def admin_overview(request: Request, _admin=Depends(admin_user)):
    with service(request).engine.connect() as connection:
        grouped = connection.execute(select(users.c.role, users.c.verified, users.c.suspended, func.count())
                                     .group_by(users.c.role, users.c.verified, users.c.suspended))
        counts, roles = Counter(), Counter()
        for role, verified, suspended, count in grouped:
            roles[role] += count
            counts['total'] += count
            counts['verified' if verified else 'pending'] += count
            if suspended:
                counts['suspended'] += count
            elif verified:
                counts['active'] += count
        events = connection.execute(select(audit).order_by(audit.c.id.desc()).limit(25)).mappings()
        return {'counts': dict(counts), 'roles': dict(roles),
                'events': [{**row, 'created_at': iso(row['created_at'])} for row in events]}


def admin_action(account, admin, user_id, change=None):
    with account.engine.begin() as connection:
        account.lock(connection)
        current = account.find(connection, admin['email'])
        if not current or current['role'] != 'admin' or current['suspended'] or not current['verified']:
            raise HTTPException(403, 'Accès administrateur requis.')
        subject = connection.execute(select(users).where(users.c.id == user_id)).mappings().first()
        if not subject:
            raise HTTPException(404, 'Compte introuvable.')
        if change:
            if change.role != 'admin' or change.suspended:
                account.protect_last_admin(connection, subject)
            connection.execute(update(users).where(users.c.id == user_id)
                               .values(role=change.role, suspended=change.suspended, updated_at=now()))
        connection.execute(delete(sessions).where(sessions.c.user_id == user_id))
        account.record(connection, 'access_changed' if change else 'sessions_revoked', admin['id'], user_id)
        return subject['email']


@admin_router.patch('/users/{user_id}', status_code=204, dependencies=WRITE)
def edit_user(user_id: str, body: AdminChange, request: Request, tasks: BackgroundTasks, admin=Depends(admin_user)):
    email = admin_action(service(request), admin, user_id, body)
    tasks.add_task(send_safely, email, 'security', account=service(request))


@admin_router.delete('/users/{user_id}/sessions', status_code=204, dependencies=WRITE)
def revoke_all(user_id: str, request: Request, admin=Depends(admin_user)):
    admin_action(service(request), admin, user_id)
