import json
from pathlib import Path
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, update

from api.accounts import routes, service
from api.accounts.store import challenges, guard, make_engine, metadata, sessions, users
from api.main import create_app

ORIGIN = {'Origin': 'http://127.0.0.1:8501', 'X-Telco-Request': '1'}
PROFILE = {'first_name': 'Camille', 'last_name': 'Telco', 'company': ''}
PASSWORD = f"Test!Aa9{secrets.token_hex(16)}"


@pytest.fixture
def account_app(tmp_path, monkeypatch):
    for suffix in ('ID', 'SECRET'):
        monkeypatch.delenv('AUTH_OIDC_GOOGLE_CLIENT_' + suffix, raising=False)
    monkeypatch.setenv('AUTH_ALLOW_TEST_EMAIL', '1')
    monkeypatch.delenv('AUTH_ORIGIN', raising=False)
    mail = []
    monkeypatch.setattr(routes, 'send_mail', lambda *args: mail.append(args))
    engine = make_engine(f'sqlite:///{tmp_path / "accounts.db"}')
    metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(insert(guard).values(id=1))
    store = service.Accounts(engine, secrets.token_urlsafe(32))
    monitor = tmp_path / 'monitor.json'
    report = json.loads(Path('artifacts/monitor.json').read_text())
    monitor.write_text(json.dumps({**report, 'internal_field': 'operator-only'}))
    app = create_app('artifacts/active.joblib', 'integration-tests-key', monitor_path=monitor, accounts=store)
    with TestClient(app) as client:
        yield client, mail, store
    engine.dispose()


def register(client, email, **fields):
    return client.post('/auth/register', headers=ORIGIN, json={
        **PROFILE, 'email': email, 'password': PASSWORD, 'confirmation': PASSWORD,
        'accepted_terms': True, **fields,
    })


def code_for(mail, template='verify'):
    return next(code for _, kind, code, _ in reversed(mail) if kind == template)


def verify(client, email, code):
    return client.post('/auth/verify-email', headers=ORIGIN, json={'email': email, 'code': code})


def login(client, email, password=PASSWORD, remember=False):
    return client.post('/auth/login', headers=ORIGIN, json={'email': email, 'password': password, 'remember': remember})


def user_ready(client, mail, email):
    assert register(client, email).status_code == 202
    assert verify(client, email, code_for(mail)).status_code == 200


def test_registration_login_and_logout(account_app):
    client, mail, store = account_app
    landing = client.get('/')
    assert landing.status_code == 200
    nav = landing.text.split('</nav>', 1)[0]
    assert '/#fonctionnalites' not in nav and 'Se connecter' in nav and 'Créer un compte' in nav
    assert 'id="fonctionnalites"' in landing.text
    assert client.get('/auth/me').status_code == 401
    assert client.get('/compte/profil', follow_redirects=False).status_code == 303
    assert client.post('/auth/logout').status_code == 403
    email = 'camille@example.test'
    response = register(client, email)
    assert response.status_code == 202 and code_for(mail) not in response.text
    assert register(client, email.upper()).json() == response.json()
    assert len(mail) == 1 and mail[0][3] == PROFILE['first_name']
    assert login(client, email).status_code == 403
    with store.engine.connect() as connection:
        otp = connection.execute(select(challenges)).mappings().one()
        account = connection.execute(select(users)).mappings().one()
    assert otp['digest'] != code_for(mail) and len(otp['digest']) == 64
    assert account['password_hash'].startswith('$argon2id$')
    assert verify(client, email, code_for(mail)).status_code == 200
    assert verify(client, email, code_for(mail)).status_code == 400
    assert login(client, email, 'incorrect').status_code == 401
    response = login(client, email, remember=True)
    assert response.status_code == 200
    assert all(part in response.headers['set-cookie'] for part in ('HttpOnly', 'SameSite=lax', 'Max-Age=604800'))
    assert client.get('/auth/me').json()['role'] == 'standard'
    assert client.get('/admin/users').status_code == 403
    assert client.get('/v1/model-info').status_code == 200
    report = client.get('/v1/monitoring')
    assert report.status_code == 200
    assert report.json()['features'] and 'internal_field' not in report.json()
    nav = client.get('/').text.split('</nav>', 1)[0]
    assert all(text in nav for text in ('Accéder à mon espace', 'Mon profil', 'Déconnexion'))
    assert 'Créer un compte' not in nav
    assert client.post('/auth/logout', headers=ORIGIN).status_code == 204
    assert client.get('/auth/me').status_code == 401


@pytest.mark.parametrize('overrides', [
    {'email': 'invalid'}, {'password': 'short', 'confirmation': 'short'},
    {'confirmation': 'different-password'}, {'role': 'admin'}, {'accepted_terms': False},
])
def test_invalid_registration_fields_do_not_create_accounts(account_app, overrides):
    client, mail, store = account_app
    fields = {'email': 'person@example.test', **overrides}
    response = register(client, **fields)
    assert response.status_code == 422
    assert PASSWORD not in response.text and not mail


def test_otp_rate_limit_expiry_resend_and_attempts(account_app, monkeypatch):
    client, mail, _ = account_app
    clock = service.now()
    monkeypatch.setattr(service, 'now', lambda: clock)
    email = 'otp@example.test'
    assert register(client, email).status_code == 202
    original = code_for(mail)
    path = '/auth/resend-code'
    assert client.post(path, headers=ORIGIN, json={'email': email}).status_code == 202
    assert len(mail) == 1
    wrong = '000000' if original != '000000' else '111111'
    for _ in range(5):
        assert verify(client, email, wrong).status_code == 400
    assert verify(client, email, original).status_code == 400
    clock += 61
    monkeypatch.setattr(service.secrets, 'randbelow', lambda n: int(wrong))
    assert client.post(path, headers=ORIGIN, json={'email': email}).status_code == 202
    assert len(mail) == 2 and code_for(mail) != original
    assert verify(client, email, original).status_code == 400
    clock += 601
    assert verify(client, email, code_for(mail)).status_code == 400
    for expected in (202, 202, 429):
        clock += 61
        assert client.post(path, headers=ORIGIN, json={'email': email}).status_code == expected


def test_reset_revokes_old_cookie_and_unknown_account_is_neutral(account_app):
    client, mail, _ = account_app
    email = 'reset@example.test'
    user_ready(client, mail, email)
    assert login(client, email).status_code == 200
    endpoint = '/auth/forgot-password'
    known = client.post(endpoint, headers=ORIGIN, json={'email': email})
    unknown = client.post(endpoint, headers=ORIGIN, json={'email':'unknown@example.test'})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert sum(kind == 'reset' for _, kind, _, _ in mail) == 1
    new = 'Une-autre-phrase-robuste!'
    body = {'email':email, 'code':code_for(mail, 'reset'), 'password':new, 'confirmation':new}
    assert client.post('/auth/reset-password', headers=ORIGIN, json=body).status_code == 200
    assert client.get('/auth/me').status_code == 401
    assert client.post('/auth/reset-password', headers=ORIGIN, json=body).status_code == 400
    assert login(client,email,new).status_code == 200


def test_admin_role_suspension_last_admin_and_cross_user_exports(account_app):
    client, mail, store = account_app
    admin = 'admin@example.test'
    employee = 'worker@example.test'
    user_ready(client, mail, admin)
    user_ready(client, mail, employee)
    with store.engine.begin() as connection:
        connection.execute(update(users).where(users.c.email == admin).values(role='admin'))
    assert login(client, employee).status_code == 200
    worker = client.get('/auth/me').json()
    assert client.patch('/auth/profile', headers=ORIGIN, json={**PROFILE, 'company':'Telco'}).status_code == 200
    assert client.get('/auth/me').json()['company'] == 'Telco'
    own = client.get('/auth/sessions').json()[0]['id']
    exported = client.post('/internal/exports', params={'name':'private.csv','media':'text/csv'}, content='private').json()
    assert client.get(exported['path']).text.strip() == '"private"'
    assert login(client, admin).status_code == 200
    assert client.get(exported['path']).status_code == 404
    assert client.delete('/auth/sessions/' + own, headers=ORIGIN).status_code == 404
    assert client.get('/admin/users').json()['total'] == 2
    me = client.get('/auth/me').json()
    change = {'role':'standard','suspended':True,'confirmed':True}
    assert client.patch('/admin/users/' + me['id'], json=change, headers=ORIGIN).status_code == 409
    assert client.patch('/admin/users/' + worker['id'], json=change, headers=ORIGIN).status_code == 204
    assert login(client, employee).status_code == 403
    assert client.get('/admin/overview').json()['counts']['suspended'] == 1
    with store.engine.begin() as connection:
        connection.execute(update(sessions).values(expires_at=0))
    assert client.get('/auth/me').status_code == 401


def test_https_cookie_and_origin_check(account_app, monkeypatch):
    client, mail, _ = account_app
    email = 'secure@example.test'
    user_ready(client, mail, email)
    monkeypatch.setenv('AUTH_ORIGIN', 'https://telco.example.test')
    assert login(client, email).status_code == 403
    response = client.post('/auth/login', headers={**ORIGIN, 'Origin':'https://telco.example.test'},
                           json={'email':email, 'password':PASSWORD})
    assert response.status_code == 200
    assert 'Secure' in response.headers['set-cookie']


@pytest.mark.parametrize('role', ['standard', 'mlops', 'observer', 'admin'])
def test_streamlit_sidebar_lists_pages_for_server_role(monkeypatch, role):
    expected = ['Tableau de bord', 'Prédiction individuelle', 'Analyse des clients', 'Campagnes',
                'Surveillance MLOps', 'Performance et explicabilité', 'À propos']
    from streamlit.testing.v1 import AppTest
    from webapp import account_access, data

    monkeypatch.setattr(account_access, 'AUTH_ENABLED', True)
    monkeypatch.setattr(account_access, 'require_account', lambda: {
        'id': 'integration-user', 'role': role, 'first_name': 'Camille', 'last_name': 'Telco',
    })
    monkeypatch.setattr(data, 'api_health', lambda: None)
    app = AppTest.from_file(Path('webapp/app.py').resolve()).run()
    assert not app.exception
    assert [label.split(': ', 1)[1] for label in app.radio[0].options] == expected


def test_observer_can_read_demo_archive_without_scoring(monkeypatch):
    from webapp import data

    def unexpected_call(*args, **kwargs):
        pytest.fail('Le tableau de bord en lecture seule ne doit pas demander de scoring.')

    monkeypatch.setattr(data, 'api', unexpected_call)
    path = data.demo_file()
    result = data.demo_scores(str(path), path.stat().st_mtime_ns, '2', read_only=True)
    assert result['demo'] and result['version'] == '2'
    assert len(result['table']) == 1409
    assert result['table']['risk'].between(0, 1).all()


def test_optional_oidc_google_provisioning_and_replay(account_app, monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    from api.accounts import oidc

    client, _, _ = account_app
    assert 'Continuer avec Google' not in client.get('/compte/connexion').text
    monkeypatch.setenv('AUTH_OIDC_GOOGLE_CLIENT_ID', 'test-client')
    monkeypatch.setenv('AUTH_OIDC_GOOGLE_CLIENT_SECRET', 'test-secret')
    monkeypatch.setattr(oidc, 'exchange', lambda *args: {
        'sub': 'stable-google-sub', 'email': 'oidc-example@gmail.com', 'email_verified': True,
        'given_name': 'Camille', 'family_name': 'Telco',
    })
    assert 'Continuer avec Google' in client.get('/compte/connexion').text

    def begin():
        start = client.get('/auth/oidc/google/start', follow_redirects=False)
        query = parse_qs(urlsplit(start.headers['location']).query)
        assert query['code_challenge_method'] == ['S256'] and query['nonce']
        return query['state'][0]

    state = begin()
    callback = '/auth/oidc/google/callback'
    assert client.get(callback, params={'state': 'invalid', 'code': 'fake'}).status_code == 400
    assert client.get(callback, params={'state': state, 'code': 'fake'}).status_code == 400
    state = begin()
    response = client.get(callback, params={'state': state, 'code': 'fake'}, follow_redirects=False)
    assert response.headers['location'] == '/compte/connexion-externe'
    assert client.get('/compte/connexion-externe').status_code == 200
    assert client.post('/auth/oidc/complete', data={'email': 'fake@example.com', 'accepted_terms': 'true'}).status_code == 403
    response = client.post('/auth/oidc/complete', data={'email': 'fake@example.com', 'accepted_terms': 'true'},
                           headers=ORIGIN, follow_redirects=False)
    assert response.headers['location'] == '/espace/'
    me = client.get('/auth/me').json()
    assert me['email'] == 'oidc-example@gmail.com' and me['role'] == 'standard'
    assert not me['has_password'] and me['identity_providers'] == ['google']
    assert client.get('/admin/users').status_code == 403
    client.post('/auth/logout', headers=ORIGIN)
    response = client.get(callback, params={'state': begin(), 'code': 'fake'}, follow_redirects=False)
    assert response.headers['location'] == '/espace/' and client.get('/auth/me').status_code == 200


@pytest.fixture
def mocked_google(monkeypatch):
    from api.accounts import oidc
    monkeypatch.setenv('AUTH_OIDC_GOOGLE_CLIENT_ID', 'test-client')
    monkeypatch.setenv('AUTH_OIDC_GOOGLE_CLIENT_SECRET', 'test-secret')
    claims = {'sub': 'google-test-sub', 'email': 'google-test@gmail.com', 'email_verified': True}
    monkeypatch.setattr(oidc, 'exchange', lambda *args: claims)
    return claims


def google_start(client):
    from urllib.parse import parse_qs, urlsplit
    start = client.get('/auth/oidc/google/start', follow_redirects=False)
    return parse_qs(urlsplit(start.headers['location']).query)['state'][0]


def google_callback(client, **params):
    return client.get('/auth/oidc/google/callback', params=params,
                      headers={'Accept': 'text/html'}, follow_redirects=False)


def test_google_links_existing_account_after_password_and_preserves_profile(account_app, mocked_google):
    client, mail, store = account_app
    email = mocked_google['email']
    user_ready(client, mail, email)
    response = google_callback(client, state=google_start(client), code='fake')
    assert response.headers['location'] == '/compte/connexion-externe'
    page = client.get('/compte/connexion-externe')
    assert 'Associer votre compte Google' in page.text and email in page.text
    assert 'Mot de passe oublié' in page.text

    headers = {**ORIGIN, 'Accept': 'text/html'}
    endpoint = '/auth/oidc/complete'
    submission = {'confirm_link': 'true', 'password': 'wrong-password', 'email': 'other@example.com'}
    assert client.post(endpoint, data=submission).status_code == 403
    response = client.post(endpoint, headers=headers, data=submission)
    assert response.status_code == 403 and response.headers['content-type'].startswith('text/html')
    assert 'Reprendre l’association' in response.text and 'wrong-password' not in response.text
    submission['password'] = PASSWORD
    response = client.post(endpoint, headers=headers, data=submission, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/espace/'
    assert client.post(endpoint, headers=headers, data=submission).status_code == 400
    me = client.get('/auth/me').json()
    assert me['email'] == email and me['first_name'] == PROFILE['first_name']
    assert me['identity_providers'] == ['google'] and me['has_password']
    with store.engine.connect() as conn:
        assert len(conn.execute(select(users)).all()) == 1
    client.post('/auth/logout', headers=ORIGIN)
    assert google_callback(client, state=google_start(client), code='fake').headers['location'] == '/espace/'
    assert client.post('/auth/oidc/google/unlink', json={'current': PASSWORD}).status_code == 403
    assert client.post('/auth/oidc/google/unlink', headers=ORIGIN, json={'current': 'incorrect'}).status_code == 403
    assert client.post('/auth/oidc/google/unlink', headers=ORIGIN, json={'current': PASSWORD}).status_code == 200
    assert client.get('/auth/me').json()['identity_providers'] == []
    client.post('/auth/logout', headers=ORIGIN)
    assert login(client, email).status_code == 200


def test_google_untrusted_email_keeps_otp_and_creates_session_after_verification(account_app, mocked_google):
    client, mail, _ = account_app
    email = 'customer@hotmail.com'
    mocked_google['email'] = email
    assert google_callback(client, state=google_start(client), code='fake').status_code == 303
    result = client.post('/auth/oidc/complete', headers=ORIGIN, data={'email': email, 'accepted_terms': 'true'},
                         follow_redirects=False)
    assert result.headers['location'] == '/compte/verification'
    assert client.get('/auth/me').status_code == 401
    verified = verify(client, email, code_for(mail))
    assert verified.status_code == 200 and verified.json()['next'] == '/espace/'
    assert client.get('/auth/me').json()['role'] == 'standard'
    assert client.post('/auth/oidc/google/unlink', headers=ORIGIN, json={'current': PASSWORD}).status_code == 403


def test_google_browser_errors_and_removed_provider(account_app, mocked_google, monkeypatch):
    from api.accounts import oidc

    client, _, _ = account_app
    state = google_start(client)
    response = google_callback(client, state=state, error='access_denied', error_description='private text')
    assert response.status_code == 400 and response.headers['content-type'].startswith('text/html')
    assert 'annulé' in response.text and 'private text' not in response.text
    replay = google_callback(client, state=state, code='fake')
    assert replay.status_code == 400 and 'expirée' in replay.text
    invalid = google_callback(client, state='wrong-state', code='fake')
    assert invalid.status_code == 400 and 'Réessayer avec Google' in invalid.text
    state = google_start(client)
    current = oidc.now()
    monkeypatch.setattr(oidc, 'now', lambda: current + 601)
    assert 'expirée' in google_callback(client, state=state, code='fake').text
    for page in ('connexion', 'inscription'):
        assert 'Continuer avec Microsoft' not in client.get('/compte/' + page).text
    for route in ('start', 'callback'):
        assert client.get('/auth/oidc/microsoft/' + route).status_code == 404


@pytest.mark.parametrize('email', ['customer@outlook.com', 'customer@hotmail.com'])
def test_classic_registration_accepts_outlook_hotmail(account_app, email):
    client, mail, _ = account_app
    user_ready(client, mail, email)
    assert login(client, email).status_code == 200


def test_rotating_auth_secret_invalidates_old_proofs_without_removing_identity(account_app):
    from api.accounts import oidc
    from api.accounts.store import oidc_identities

    client, mail, old = account_app
    verified_email = 'linked-google@example.com'
    user_ready(client, mail, verified_email)
    assert login(client, verified_email).status_code == 200
    token = client.cookies.get(service.COOKIE)
    user = old.session(token)
    with old.engine.begin() as conn:
        conn.execute(insert(oidc_identities).values(provider='google', issuer=oidc.GOOGLE_ISSUER,
                     subject='persistent-google-id', user_id=user['id']))
    flow = oidc.save_flow(old, {'pending': {'subject': 'pending-google-id'}})
    pending = 'rotation-pending@example.test'
    assert register(client, pending).status_code == 202
    previous_code = code_for(mail)

    rotated = service.Accounts(old.engine, secrets.token_urlsafe(48))
    assert rotated.session(token) is None
    assert oidc.pending_flow(rotated, flow) is None
    assert not rotated.redeem(pending, 'verify', previous_code)
    new_token, _ = rotated.login(verified_email, PASSWORD, False)
    assert rotated.session(new_token)['id'] == user['id']
    with rotated.engine.connect() as conn:
        assert conn.execute(select(oidc_identities.c.subject)).scalar_one() == 'persistent-google-id'


def test_authenticated_csv_download_protects_cells_and_leaves_json_unchanged(account_app):
    import csv
    from io import StringIO

    client, mail, _ = account_app
    email = 'safe-csv@example.test'
    user_ready(client, mail, email)
    assert login(client, email).status_code == 200
    def export(content, media, suffix):
        stored = client.post('/internal/exports', params={'name': f'export.{suffix}', 'media': media}, content=content)
        assert stored.status_code == 200
        return client.get(stored.json()['path']).content
    expected_csv = 'customerID,risk\r\n"  ＝1+1",-0.125\r\n'.encode()
    safe = export(expected_csv, 'text/csv', 'csv').decode()
    assert list(csv.reader(StringIO(safe, newline=''))) == [['customerID', 'risk'], ["'  ＝1+1", '-0.125']]
    payload = b'{"customerID":"=1+1","risk":-0.125}'
    assert export(payload, 'application/json', 'json') == payload
    malformed = client.post('/internal/exports', params={'name': 'test.csv', 'media': 'text/csv'},
                            content='a,b\r\n1,2,3')
    assert malformed.status_code == 422


def test_mobile_reads_and_validates_without_exposing_private_reports(account_app, monkeypatch):
    import csv
    from io import StringIO

    client, mail, _ = account_app
    root = '/v1/mobile/data'
    assert client.get(root + '/performance').status_code == 401
    assert client.get(root + '/demo').status_code == 401
    email = 'mobile-recette@example.test'
    user_ready(client, mail, email)
    assert login(client, email).status_code == 200
    schema = client.get(root + '/catalog').json()['schema']
    assert len(schema) == 11
    assert schema['Contract']['enum'] == ['Month-to-month', 'One year', 'Two year']
    demo = client.get(root + '/demo').json()['customers']
    assert len(demo) == 1409
    fixture = Path('examples/csv')
    def upload(name):
        return client.post(root + '/csv', headers=ORIGIN, content=(fixture / name).read_bytes())

    assert upload('clients_test_invalide.csv').status_code == 422
    valid = upload('clients_test_valides.csv').json()['customers']
    secure = upload('clients_test_securite.csv').json()['customers']
    assert len(valid) == 20 and len(secure) == 2 and secure[0]['customerID'] == '=1+1'
    result = client.post('/v1/score-batch', headers=ORIGIN, json={'customers': demo}).json()
    assert result['model_version'] == '2' and result['threshold'] == pytest.approx(.37)
    assert sum(row['risk'] >= result['threshold'] for row in result['customers']) == 470
    candidate = client.post('/v1/campaigns', headers=ORIGIN, json={
        'customers': valid, 'settings': client.get(root + '/catalog').json()['campaign_defaults'],
    })
    assert candidate.status_code == 200
    summary = candidate.json()['summary']
    assert summary['targeted'] == 10 and summary['total_offer_cost_mad'] == 500
    assert summary['expected_net_gain_mad'] == pytest.approx(430.15, abs=.01)
    assert client.post(root + '/csv', content=b'a,b').status_code == 403
    export = client.post(root + '/spreadsheet', headers=ORIGIN, content='customerID,risk\r\n=1+1,-0.125\r\n')
    assert list(csv.reader(StringIO(export.text)))[1] == ["'=1+1", '-0.125']
    assert client.get(root + '/explanations/secret').status_code == 404
    assert client.get(root + '/explanations/shap').headers['content-type'] == 'image/png'
    perf = client.get(root + '/performance').json()
    assert 'metrics' in perf['test'] and 'local_example' not in perf['test']
    assert client.get(root + '/operations').status_code == 200
    monkeypatch.delenv('AUTH_MOBILE_GOOGLE_CLIENT_ID', raising=False)
    monkeypatch.delenv('AUTH_MOBILE_GOOGLE_CLIENT_SECRET', raising=False)
    assert client.get(root + '/google').json() == {'enabled': False}
    monkeypatch.setenv('AUTH_MOBILE_GOOGLE_CLIENT_ID', 'test-client')
    monkeypatch.setenv('AUTH_MOBILE_GOOGLE_CLIENT_SECRET', 'test-secret')
    assert client.get(root + '/google').json() == {'enabled': True}


def test_mobile_google_requires_explicit_password_for_an_existing_account(account_app, monkeypatch):
    from api.accounts import mobile_google

    client, mail, _ = account_app
    email = 'existing-mobile@gmail.com'
    user_ready(client, mail, email)
    monkeypatch.setenv('AUTH_MOBILE_GOOGLE_CLIENT_ID', 'isolated-client')
    monkeypatch.setenv('AUTH_MOBILE_GOOGLE_CLIENT_SECRET', 'isolated-secret')
    monkeypatch.setattr(mobile_google, 'verified_claims', lambda *a: {
        'sub': 'mobile-google-sub', 'email': email, 'email_verified': True,
    })
    endpoint = '/v1/mobile/data/google'
    assert client.post(endpoint, json={'code': 'sample'}).status_code == 403
    assert client.post(endpoint, headers=ORIGIN, json={'code': 'sample'}).status_code == 409
    assert client.post(endpoint, headers=ORIGIN, json={'code': 'sample', 'password': 'incorrect'}).status_code == 403
    accepted = client.post(endpoint, headers=ORIGIN, json={'code': 'sample', 'password': PASSWORD})
    assert accepted.status_code == 200
    assert client.get('/auth/me').json()['identity_providers'] == ['google']
