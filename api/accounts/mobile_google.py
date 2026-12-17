"""Redeem a one-use Google Android server authorization code."""
import json
import os
import secrets
from urllib.parse import urlencode
from urllib.request import Request as HTTPRequest, urlopen
from uuid import uuid4

import jwt
from argon2.exceptions import VerifyMismatchError
from fastapi import BackgroundTasks, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import Field
from sqlalchemy import insert, select

from api.accounts.mobile import router
from api.accounts.oidc import GOOGLE_ISSUER, identity_filter, normalize_email, sign_in
from api.accounts.routes import StrictBody, WRITE, client_ip, send_safely, service
from api.accounts.service import HASHER, now
from api.accounts.store import oidc_identities, users


class GoogleCode(StrictBody):
    code: str = Field(min_length=1, max_length=4096)
    password: str = Field(default='', max_length=128)
    accepted_terms: bool = False


def verified_claims(code, client, secret):
    data = urlencode({'code': code, 'client_id': client, 'client_secret': secret,
                      'redirect_uri': '', 'grant_type': 'authorization_code'}).encode()
    with urlopen(HTTPRequest('https://oauth2.googleapis.com/token', data=data), timeout=8) as response:
        token = json.load(response)['id_token']
    keys = jwt.PyJWKClient('https://www.googleapis.com/oauth2/v3/certs', timeout=8)
    claims = jwt.decode(token, keys.get_signing_key_from_jwt(token).key, algorithms=['RS256'],
                        audience=client, issuer=GOOGLE_ISSUER,
                        options={'require': ['iss', 'sub', 'aud', 'exp', 'iat']})
    authorized_parties = {client, os.getenv('AUTH_MOBILE_GOOGLE_ANDROID_CLIENT_ID', client)}
    if claims.get('azp', client) not in authorized_parties or not 1 <= len(claims['sub']) <= 256:
        raise ValueError('Identité Google non conforme.')
    return claims


@router.post('/google', dependencies=WRITE)
def google_login(body: GoogleCode, request: Request, tasks: BackgroundTasks):
    client = os.getenv('AUTH_MOBILE_GOOGLE_CLIENT_ID')
    secret = os.getenv('AUTH_MOBILE_GOOGLE_CLIENT_SECRET')
    if not client or not secret:
        raise HTTPException(404, 'Connexion Google mobile non configurée.')
    account = service(request)
    account.quota('mobile-google', client_ip(request), 'google', address_limit=300, ip_limit=20)
    try:
        claims = verified_claims(body.code, client, secret)
        email = normalize_email(claims.get('email', ''))
    except (OSError, ValueError, KeyError, TypeError, jwt.PyJWTError):
        raise HTTPException(400, 'Connexion Google refusée. Relancez la connexion.') from None
    identity = {'subject': claims['sub'], 'issuer': GOOGLE_ISSUER}
    trusted = claims.get('email_verified') is True and (
        email.endswith('@gmail.com') or claims.get('hd') == email.rpartition('@')[2])
    account.quota('mobile-google-identity', client_ip(request), claims['sub'], address_limit=5, ip_limit=20)
    with account.engine.begin() as conn:
        account.lock(conn)
        linked = conn.execute(select(users).join(oidc_identities).where(identity_filter(identity))).mappings().first()
        if linked:
            if not linked['verified'] and not linked['suspended']:
                return JSONResponse({'verification_required': True, 'email': linked['email']}, status_code=202)
            return sign_in(account, conn, linked, request, JSONResponse({'message': 'Connexion réussie.'}))
        current = account.find(conn, email)
        if current:
            if not body.password:
                raise HTTPException(409, 'Confirmez l’association avec votre mot de passe TELCO.')
            if not current['has_password'] or current['suspended'] or not current['verified']:
                raise HTTPException(403, 'Ce compte ne peut pas être associé.')
            try:
                HASHER.verify(current['password_hash'], body.password)
            except VerifyMismatchError:
                raise HTTPException(403, 'Mot de passe TELCO incorrect.') from None
            if conn.execute(select(oidc_identities.c.subject).where(
                oidc_identities.c.provider == 'google', oidc_identities.c.user_id == current['id']
            )).first():
                raise HTTPException(409, 'Une identité Google est déjà associée à ce compte.')
            user = current
        else:
            if not body.accepted_terms:
                raise HTTPException(422, 'Acceptez les conditions pour créer un compte.')
            stamp = now()
            user = dict(id=str(uuid4()), email=email, first_name=str(claims.get('given_name') or 'Utilisateur')[:80],
                        last_name=str(claims.get('family_name') or 'Google')[:80], company='', role='standard',
                        verified=trusted, suspended=False, created_at=stamp, updated_at=stamp,
                        has_password=False, password_hash=HASHER.hash(secrets.token_urlsafe(48)))
            conn.execute(insert(users).values(**user))
        conn.execute(insert(oidc_identities).values(provider='google', issuer=GOOGLE_ISSUER,
                     subject=claims['sub'], user_id=user['id']))
        if user['verified']:
            return sign_in(account, conn, user, request, JSONResponse({'message': 'Connexion réussie.'}))
        otp = account.issue(conn, user, 'verify', initial=True)
    tasks.add_task(send_safely, email, 'verify', otp, user['first_name'], account=account)
    return JSONResponse({'verification_required': True, 'email': email}, status_code=202)
