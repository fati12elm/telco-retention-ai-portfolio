"""Optional OIDC login with pinned providers and single-use browser-bound flows."""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from urllib.parse import urlencode
from urllib.request import Request as HTTPRequest, urlopen
from uuid import uuid4

import jwt
from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import and_, delete, insert, select, update

from api.accounts.routes import Confirm, WRITE, client_ip, configured_origin, send_safely, service, session_user, set_session_cookie
from api.accounts.service import COOKIE, HASHER, now
from api.accounts.store import oidc_flows, oidc_identities, sessions, users
from argon2.exceptions import VerifyMismatchError

FLOW_COOKIE = 'telco_oidc'
GOOGLE = 'google'
GOOGLE_ISSUER = 'https://accounts.google.com'


class BrowserOIDCRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def wrapped(request):
            try:
                response = await handle(request)
            except HTTPException as error:
                response = self.error(request, error.status_code, error.detail)
            except RequestValidationError:
                response = self.error(request, 422, 'Vérifiez les champs du formulaire puis réessayez.')
            except Exception as error:
                logging.getLogger('uvicorn.error').error('Échec OIDC interne (%s).', type(error).__name__)
                response = self.error(request, 503, 'La connexion Google est temporairement indisponible.')
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            return response
        return wrapped

    @staticmethod
    def error(request, status, message):
        if 'text/html' in request.headers.get('accept', '').lower():
            from api.accounts.portal import oidc_error
            return oidc_error(message, status)
        return JSONResponse({'detail': message}, status_code=status)


router = APIRouter(prefix='/auth/oidc', include_in_schema=False, route_class=BrowserOIDCRoute)


def provider():
    client = os.getenv('AUTH_OIDC_GOOGLE_CLIENT_ID')
    secret = os.getenv('AUTH_OIDC_GOOGLE_CLIENT_SECRET')
    if client and secret:
        return (client, secret, GOOGLE_ISSUER, 'https://accounts.google.com/o/oauth2/v2/auth',
                'https://oauth2.googleapis.com/token', 'https://www.googleapis.com/oauth2/v3/certs')


def redirect_uri():
    return f'{configured_origin()}/auth/oidc/google/callback'


def save_flow(account, payload):
    token = secrets.token_urlsafe(32)
    stamp = now()
    with account.engine.begin() as conn:
        conn.execute(delete(oidc_flows).where(oidc_flows.c.expires_at <= stamp))
        conn.execute(insert(oidc_flows).values(digest=account.digest('oidc', token),
                     payload=json.dumps(payload), expires_at=stamp + 600))
    return token


def consume_flow(account, token, conn):
    if not token or len(token) != 43:
        raise HTTPException(400, 'Session de connexion externe expirée.')
    payload = conn.execute(delete(oidc_flows).where(
        oidc_flows.c.digest == account.digest('oidc', token),
        oidc_flows.c.expires_at > now()).returning(oidc_flows.c.payload)).scalar_one_or_none()
    if payload is None:
        raise HTTPException(400, 'Session de connexion externe expirée.')
    return json.loads(payload)


def pending_flow(account, token):
    if not token or len(token) != 43:
        return None
    with account.engine.connect() as conn:
        payload = conn.execute(select(oidc_flows.c.payload).where(
            oidc_flows.c.digest == account.digest('oidc', token),
            oidc_flows.c.expires_at > now())).scalar_one_or_none()
    return json.loads(payload).get('pending') if payload else None


def with_flow(response, token):
    response.set_cookie(FLOW_COOKIE, token, max_age=600, httponly=True, samesite='lax',
                        secure=configured_origin().startswith('https://'), path='/')
    return response


def exchange(settings, code, flow):
    client, secret, issuer, _, token_url, keys_url = settings
    data = urlencode(dict(grant_type='authorization_code', code=code, client_id=client, client_secret=secret,
                          redirect_uri=redirect_uri(), code_verifier=flow['verifier'])).encode()
    with urlopen(HTTPRequest(token_url, data=data), timeout=8) as response:
        token = json.load(response)['id_token']
    key = jwt.PyJWKClient(keys_url, timeout=8).get_signing_key_from_jwt(token).key
    claims = jwt.decode(token, key, algorithms=['RS256'], audience=client, issuer=issuer,
                        options={'require': ['iss', 'sub', 'aud', 'exp', 'iat', 'nonce']})
    if (claims['nonce'] != flow['nonce'] or ('azp' in claims and claims['azp'] != client)
            or (isinstance(claims['aud'], list) and len(claims['aud']) > 1 and claims.get('azp') != client)):
        raise ValueError('Jeton OIDC invalide.')
    return claims


def identity_filter(payload):
    return and_(oidc_identities.c.provider == GOOGLE, oidc_identities.c.issuer == payload['issuer'],
                oidc_identities.c.subject == payload['subject'])


def sign_in(account, conn, user, request, response=None):
    if user['suspended'] or not user['verified']:
        raise HTTPException(403, 'Compte indisponible ou adresse non vérifiée. Vérifiez votre adresse puis réessayez.')
    stamp = now()
    token = secrets.token_urlsafe(32)
    previous = request.cookies.get(COOKIE)
    if previous:
        conn.execute(delete(sessions).where(sessions.c.token_digest == account.digest('session', previous)))
    conn.execute(insert(sessions).values(id=str(uuid4()), user_id=user['id'],
                 token_digest=account.digest('session', token), created_at=stamp, expires_at=stamp + 8 * 3600))
    conn.execute(update(users).where(users.c.id == user['id']).values(last_login=stamp))
    account.record(conn, 'oidc_login', user['id'])
    if response is None:
        response = RedirectResponse('/espace/', status_code=303)
    response.delete_cookie(FLOW_COOKIE)
    set_session_cookie(response, token, None)
    return response


@router.get('/google/start')
def start(request: Request):
    settings = provider()
    if not settings:
        raise HTTPException(404, 'La connexion Google n’est pas configurée.')
    account = service(request)
    account.quota('oidc-start', client_ip(request), GOOGLE, address_limit=1000, ip_limit=30)
    state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
    flow = save_flow(account, dict(provider=GOOGLE, state=state, nonce=nonce, verifier=verifier))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    query = urlencode(dict(client_id=settings[0], redirect_uri=redirect_uri(), response_type='code',
                           scope='openid email profile', state=state, nonce=nonce, code_challenge=challenge,
                           code_challenge_method='S256'))
    return with_flow(RedirectResponse(settings[3] + '?' + query, status_code=303), flow)


def normalize_email(value):
    return validate_email(value, check_deliverability=False).normalized.lower()


@router.get('/google/callback')
def callback(request: Request, state: str = '', code: str = '', error: str = ''):
    settings = provider()
    if not settings:
        raise HTTPException(404, 'La connexion Google n’est pas configurée.')
    account = service(request)
    with account.engine.begin() as conn:
        flow = consume_flow(account, request.cookies.get(FLOW_COOKIE), conn)
    if flow.get('provider') != GOOGLE or not hmac.compare_digest(state.encode(), flow.get('state', '').encode()):
        raise HTTPException(400, 'Cette demande de connexion est invalide. Recommencez depuis la page de connexion.')
    if error == 'access_denied':
        raise HTTPException(400, 'Vous avez annulé la connexion Google ou refusé le consentement.')
    if error or not code:
        raise HTTPException(400, 'La connexion Google a été interrompue. Vous pouvez réessayer.')
    try:
        claims = exchange(settings, code, flow)
        subject = claims['sub']
        if not isinstance(subject, str) or not 1 <= len(subject) <= 256:
            raise ValueError('Identifiant invalide.')
    except (OSError, jwt.PyJWKClientConnectionError):
        raise HTTPException(503, 'Google est temporairement inaccessible. Réessayez dans un instant.') from None
    except (ValueError, TypeError, KeyError, jwt.PyJWTError):
        raise HTTPException(400, 'Google n’a pas pu confirmer votre identité. Vous pouvez réessayer.') from None
    try:
        email = normalize_email(str(claims.get('email') or ''))
    except EmailNotValidError:
        email = ''
    trusted = bool(email and claims.get('email_verified') is True and
                   (email.endswith('@gmail.com') or claims.get('hd') == email.rpartition('@')[2]))
    payload = dict(provider=GOOGLE, issuer=settings[2], subject=subject, email=email, trusted=trusted,
                   first=str(claims.get('given_name') or '')[:80], last=str(claims.get('family_name') or '')[:80])
    with account.engine.begin() as conn:
        account.lock(conn)
        linked = conn.execute(select(users).join(oidc_identities).where(identity_filter(payload))).mappings().first()
        if linked and (linked['verified'] or linked['suspended']):
            return sign_in(account, conn, linked, request)
        current = account.find(conn, email) if email and not linked else None
        if current:
            payload['link_id'] = current['id']
    if linked:
        return verification_redirect(account, linked)
    pending = save_flow(account, {'pending': payload})
    return with_flow(RedirectResponse('/compte/connexion-externe', status_code=303), pending)


@router.post('/complete')
def complete(request: Request, tasks: BackgroundTasks, email: str = Form('', max_length=254),
             accepted_terms: bool = Form(False), password: str = Form('', max_length=128),
             confirm_link: bool = Form(False)):
    if request.headers.get('origin') != configured_origin():
        raise HTTPException(403, 'Reprenez la connexion depuis TELCO RETENTION AI.')
    account = service(request)
    cookie = request.cookies.get(FLOW_COOKIE)
    flow = pending_flow(account, cookie)
    if not flow or flow.get('provider') != GOOGLE or not provider():
        raise HTTPException(400, 'Cette demande a expiré ou a déjà été utilisée.')
    link_id = flow.get('link_id')
    if (link_id and not confirm_link) or (not link_id and not accepted_terms):
        raise HTTPException(403, 'Confirmez l’association ou acceptez les conditions pour continuer.')
    try:
        address = normalize_email(flow['email'] if link_id or flow['trusted'] else email)
    except EmailNotValidError:
        raise HTTPException(422, 'Saisissez une adresse e-mail valide.') from None
    account.quota('oidc-complete', client_ip(request), address, address_limit=5, ip_limit=25)
    with account.engine.begin() as conn:
        account.lock(conn)
        consume_flow(account, cookie, conn)
        if conn.execute(select(oidc_identities.c.user_id).where(identity_filter(flow))).first():
            raise HTTPException(409, 'Cette identité est déjà associée. Reconnectez-vous avec Google.')
        current = account.find(conn, address)
        if link_id:
            if not current or current['id'] != link_id or current['suspended'] or not current['verified']:
                raise HTTPException(403, 'Ce compte est indisponible ou son adresse doit d’abord être vérifiée.')
            if not current['has_password']:
                raise HTTPException(403, 'Définissez un mot de passe local par la procédure de récupération.')
            try:
                HASHER.verify(current['password_hash'], password)
            except VerifyMismatchError:
                raise HTTPException(403, 'Mot de passe TELCO RETENTION AI incorrect.') from None
            if conn.execute(select(oidc_identities.c.subject).where(
                oidc_identities.c.provider == GOOGLE, oidc_identities.c.user_id == current['id']
            )).first():
                raise HTTPException(409, 'Un compte Google est déjà associé. Connectez-vous pour le gérer.')
            user = current
            account.record(conn, 'oidc_linked', subject=user['id'])
        elif current:
            raise HTTPException(409, 'Cette adresse est déjà utilisée. Réessayez avec le compte Google correspondant ou connectez-vous avec votre mot de passe.')
        else:
            stamp = now()
            user = dict(id=str(uuid4()), email=address, first_name=flow['first'] or 'Utilisateur',
                        last_name=flow['last'] or 'Google', company='', role='standard', verified=flow['trusted'],
                        suspended=False, created_at=stamp, updated_at=stamp, has_password=False,
                        password_hash=HASHER.hash(secrets.token_urlsafe(48)))
            conn.execute(insert(users).values(**user))
            account.record(conn, 'oidc_registered', subject=user['id'])
        conn.execute(insert(oidc_identities).values(provider=GOOGLE, issuer=flow['issuer'],
                     subject=flow['subject'], user_id=user['id']))
        if user['verified']:
            return sign_in(account, conn, user, request)
        code = account.issue(conn, user, 'verify', initial=True)
    tasks.add_task(send_safely, address, 'verify', code, user['first_name'], account=account)
    return verification_redirect(account, user)


def verification_redirect(account, user):
    token = save_flow(account, {'pending': {'verification_id': user['id'], 'email': user['email']}})
    return with_flow(RedirectResponse('/compte/verification', status_code=303), token)


def sign_in_after_verification(account, request, response, email):
    cookie = request.cookies.get(FLOW_COOKIE)
    flow = pending_flow(account, cookie)
    if not provider() or not flow or not flow.get('verification_id') or flow.get('email') != email:
        return False
    with account.engine.begin() as conn:
        account.lock(conn)
        user = account.find(conn, email)
        if not user or user['id'] != flow['verification_id'] or user['suspended'] or not user['verified']:
            return False
        try:
            consume_flow(account, cookie, conn)
        except HTTPException:
            return False
        sign_in(account, conn, user, request, response)
    return True


@router.post('/google/unlink', dependencies=WRITE)
def unlink(body: Confirm, request: Request, user=Depends(session_user)):
    account = service(request)
    account.quota('oidc-unlink', client_ip(request), user['id'], address_limit=5, ip_limit=25)
    with account.engine.begin() as conn:
        account.lock(conn)
        current = account.find(conn, user['email'])
        if not current or not current['has_password'] or current['suspended'] or not current['verified']:
            raise HTTPException(403, 'Définissez et vérifiez un mot de passe local avant la dissociation.')
        try:
            HASHER.verify(current['password_hash'], body.current)
        except VerifyMismatchError:
            raise HTTPException(403, 'Mot de passe TELCO RETENTION AI incorrect.') from None
        conn.execute(delete(oidc_identities).where(
            oidc_identities.c.provider == GOOGLE, oidc_identities.c.user_id == current['id']))
        account.record(conn, 'oidc_unlinked', subject=current['id'])
    return {'message': 'Compte Google dissocié.'}
