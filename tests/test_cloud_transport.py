from email import policy
from email.parser import BytesParser
from base64 import urlsafe_b64decode
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import URL

from api.accounts import gmail_api, mail, store
from api.main import create_app


def test_gmail_api_builds_mime_and_refreshes(monkeypatch):
    for key, value in {
        'AUTH_MAIL_TRANSPORT': 'gmail-api', 'AUTH_GMAIL_FROM': 'fixture@gmail.com',
        'AUTH_GMAIL_CLIENT_ID': 'fixture-id', 'AUTH_GMAIL_CLIENT_SECRET': 'fixture-secret',
        'AUTH_GMAIL_REFRESH_TOKEN': 'fixture-refresh',
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv('AUTH_ALLOW_TEST_EMAIL', raising=False)
    sent = []

    def post(url, data, headers):
        sent.append(url)
        if url == gmail_api.TOKEN_URL:
            assert b'grant_type=refresh_token' in data
            return {'access_token': 'fixture-access'}
        assert headers['Authorization'] == 'Bearer fixture-access'
        message = BytesParser(policy=policy.default).parsebytes(urlsafe_b64decode(json.loads(data)['raw']))
        assert message['To'] == 'recipient@example.test'
        assert '123456' in message.get_body(preferencelist=('plain',)).get_content()
        return {'id': 'accepted'}

    monkeypatch.setattr(gmail_api, 'post', post)
    mail.send_mail('recipient@example.test', 'verify', '123456')
    mail.send_mail('recipient@example.test', 'reset', '123456')
    assert sent == [gmail_api.TOKEN_URL, gmail_api.SEND_URL] * 2


def test_cloud_requires_neon_and_capped_tls_pool(monkeypatch):
    monkeypatch.setenv('TELCO_CLOUD', '1')
    with pytest.raises(ValueError, match='Neon'):
        store.make_engine('sqlite://')
    url = URL.create('postgresql', host='fixture.neon.tech', database='fixture', query={'sslmode': 'disable'})
    engine = store.make_engine(url)
    try:
        assert engine.url.drivername == 'postgresql+psycopg'
        assert engine.url.query['sslmode'] == 'verify-full'
        assert engine.url.query['sslrootcert']
        assert engine.pool.size() == 2
        assert engine.pool._max_overflow == 0
    finally:
        engine.dispose()


def test_cloud_serializes_writes_and_keeps_health_available(monkeypatch):
    monkeypatch.setenv('TELCO_CLOUD', '1')
    monkeypatch.setenv('TELCO_ACCOUNTS', '0')
    app = create_app('artifacts/active.joblib', 'fixture-key')
    occupied = Event()
    release = Event()

    @app.post('/fixture/hold')
    def hold():
        occupied.set()
        assert release.wait(15)
        return {'completed': True}

    @app.post('/fixture/write')
    def write():
        return {'completed': True}

    with TestClient(app) as client, ThreadPoolExecutor() as pool:
        first = pool.submit(client.post, '/fixture/hold')
        try:
            assert occupied.wait(5)
            assert client.get('/health').status_code == 200
            second = client.post('/fixture/write')
            assert second.status_code == 503
            assert second.headers['Retry-After'] == '5'
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200
        assert client.post('/fixture/write').status_code == 200
