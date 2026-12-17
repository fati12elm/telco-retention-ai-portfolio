import io
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from api.accounts import mobile_google, oidc


@pytest.mark.parametrize('invalid', [None, 'nonce', 'exp', 'iss', 'aud', 'signature'])
def test_exchange_validates_signed_claims(monkeypatch, invalid):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048) if invalid == 'signature' else key
    stamp = int(time.time())
    claims = dict(iss='https://accounts.google.com', aud='local-client', sub='subject', iat=stamp - 30,
                  exp=stamp + 60, nonce='expected')
    changes = {'nonce': 'unexpected', 'exp': stamp - 1, 'iss': 'https://wrong.example', 'aud': 'another-client'}
    if invalid in changes:
        claims[invalid] = changes[invalid]
    token = jwt.encode(claims, signing_key, algorithm='RS256', headers={'kid': 'test'})
    monkeypatch.setattr(oidc, 'urlopen', lambda *args, **kwargs: io.BytesIO(json.dumps({'id_token': token}).encode()))
    monkeypatch.setattr(jwt.PyJWKClient, 'get_signing_key_from_jwt', lambda *args: SimpleNamespace(key=key.public_key()))
    settings = ('local-client', 'secret-placeholder', 'https://accounts.google.com',
                'https://authorize.example', 'https://token.example', 'https://keys.example')
    if invalid:
        with pytest.raises((ValueError, jwt.PyJWTError)):
            oidc.exchange(settings, 'authorization-code', dict(nonce='expected', verifier='pkce'))
    else:
        assert oidc.exchange(settings, 'authorization-code',
                             dict(nonce='expected', verifier='pkce'))['sub'] == 'subject'


@pytest.mark.parametrize('invalid', [None, 'exp', 'iss', 'aud', 'azp', 'signature'])
def test_android_google_validates_signed_server_code_claims(monkeypatch, invalid):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048) if invalid == 'signature' else key
    stamp = int(time.time())
    claims = dict(iss=oidc.GOOGLE_ISSUER, aud='test-web-client', azp='test-android-client',
                  sub='test-subject', iat=stamp - 30, exp=stamp + 60)
    invalid_values = {'exp': stamp - 1, 'iss': 'https://invalid.example',
                      'aud': 'different-web-client', 'azp': 'different-android-client'}
    if invalid in invalid_values:
        claims[invalid] = invalid_values[invalid]
    token = jwt.encode(claims, signing_key, algorithm='RS256', headers={'kid': 'test'})
    monkeypatch.setenv('AUTH_MOBILE_GOOGLE_ANDROID_CLIENT_ID', 'test-android-client')
    monkeypatch.setattr(mobile_google, 'urlopen', lambda *a, **kw: io.BytesIO(json.dumps({'id_token': token}).encode()))
    monkeypatch.setattr(jwt.PyJWKClient, 'get_signing_key_from_jwt', lambda *a: SimpleNamespace(key=key.public_key()))
    if invalid:
        with pytest.raises((ValueError, jwt.PyJWTError)):
            mobile_google.verified_claims('test-code', 'test-web-client', 'test-secret')
    else:
        assert mobile_google.verified_claims('test-code', 'test-web-client', 'test-secret')['sub'] == 'test-subject'
