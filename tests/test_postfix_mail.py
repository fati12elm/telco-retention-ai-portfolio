import logging
import os
import smtplib
from unittest.mock import MagicMock

import pytest

from api.accounts import mail, routes


@pytest.fixture(autouse=True)
def isolate_smtp_environment(monkeypatch):
    monkeypatch.setattr(logging.getLogger('uvicorn.error'), 'propagate', True)
    monkeypatch.setattr(logging.getLogger('uvicorn'), 'propagate', True)
    for name in tuple(os.environ):
        if name.startswith('AUTH_SMTP_') or name == 'AUTH_ALLOW_TEST_EMAIL':
            monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize('template', ['verify', 'reset'])
def test_otp_email_has_plain_text_html_and_inline_logo(template):
    message = mail.build_message('recipient@example.test', template, '012345', 'Camille & Co')
    assert message['Date'] and message['Message-ID']
    html = message.get_body(preferencelist=('html',))
    plain = message.get_body(preferencelist=('plain',))
    assert 'Camille & Co' in plain.get_content()
    assert 'Camille &amp; Co' in html.get_content()
    assert 'Anticiper. Comprendre. Fidéliser.' in html.get_content()
    assert '012345' in plain.get_content()
    assert '10 minutes' in plain.get_content()
    assert '012345' in html.get_content()
    assert 'dix minutes' in html.get_content()
    image = next(part for part in message.walk() if part.get_content_type() == 'image/png')
    assert image.get_content_disposition() == 'inline'
    assert f'cid:{image["Content-ID"][1:-1]}' in html.get_content()
    assert image.get_payload(decode=True).startswith(b'\x89PNG')


def test_postfix_starttls_verifies_peer_and_uses_explicit_envelope(monkeypatch):
    for name, value in {
        'AUTH_SMTP_PROFILE': 'direct', 'AUTH_SMTP_HOST': 'postfix', 'AUTH_SMTP_PORT': '25', 'AUTH_SMTP_MODE': 'starttls',
        'AUTH_SMTP_FROM': 'contact@example.test', 'AUTH_SMTP_ENVELOPE_FROM': 'bounces@example.test',
        'AUTH_SMTP_CA_FILE': '/private/ca.crt',
    }.items():
        monkeypatch.setenv(name, value)
    for name in ('AUTH_SMTP_USER', 'AUTH_SMTP_PASSWORD', 'AUTH_ALLOW_TEST_EMAIL'):
        monkeypatch.delenv(name, raising=False)
    context = MagicMock()
    create_context = MagicMock(return_value=context)
    monkeypatch.setattr(mail.ssl, 'create_default_context', create_context)
    smtp = MagicMock()
    smtp.__enter__.return_value = smtp
    connect = MagicMock(return_value=smtp)
    monkeypatch.setattr(mail.smtplib, 'SMTP', connect)
    mail.send_mail('recipient@example.test', 'welcome')
    create_context.assert_called_once_with(cafile='/private/ca.crt')
    connect.assert_called_once_with('postfix', 25, timeout=5)
    assert [call[0] for call in smtp.method_calls] == ['starttls', 'send_message']
    smtp.starttls.assert_called_once_with(context=context)
    assert smtp.send_message.call_args.kwargs == {
        'from_addr': 'bounces@example.test', 'to_addrs': ['recipient@example.test'],
    }


def test_refused_submission_does_not_log_smtp_response(monkeypatch, caplog):
    def reject(*args):
        raise smtplib.SMTPDataError(451, b'diagnostic prive contenant 012345')

    monkeypatch.setattr(routes, 'send_mail', reject)
    routes.send_safely('recipient@example.test', 'verify', '012345')
    assert 'rejet temporaire' in caplog.text
    assert '012345' not in caplog.text
    assert 'recipient@example.test' not in caplog.text


@pytest.mark.parametrize(('profile', 'host', 'port', 'mode'), [
    ('direct', 'mailpit', '1025', 'plain'),
    ('direct', 'postfix', '25', 'plain'),
    ('development', 'postfix', '25', 'starttls'),
    ('development', 'smtp.example.test', '25', 'plain'),
    ('', 'mailpit', '1025', 'plain'),
])
def test_inconsistent_profile_is_refused_before_connecting(monkeypatch, profile, host, port, mode):
    for name, value in {
        'AUTH_SMTP_PROFILE': profile, 'AUTH_SMTP_HOST': host,
        'AUTH_SMTP_PORT': port, 'AUTH_SMTP_MODE': mode,
    }.items():
        monkeypatch.setenv(name, value)
    connect = MagicMock()
    monkeypatch.setattr(mail.smtplib, 'SMTP', connect)
    with pytest.raises(ValueError, match='profil SMTP'):
        mail.send_mail('recipient@example.test', 'welcome')
    connect.assert_not_called()


def test_direct_profile_refuses_missing_ca(monkeypatch):
    for name, value in {
        'AUTH_SMTP_PROFILE': 'direct', 'AUTH_SMTP_HOST': 'postfix', 'AUTH_SMTP_PORT': '25',
        'AUTH_SMTP_MODE': 'starttls', 'AUTH_SMTP_FROM': 'no-reply@example.test',
        'AUTH_SMTP_ENVELOPE_FROM': 'bounces@example.test',
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv('AUTH_SMTP_CA_FILE', raising=False)
    with pytest.raises(ValueError, match='exige une CA'):
        mail.smtp_configuration()


def test_remote_requires_mutual_tls_before_submission(monkeypatch):
    for name, value in {
        'AUTH_SMTP_PROFILE': 'remote', 'AUTH_SMTP_HOST': 'smtp.sender.test',
        'AUTH_SMTP_PORT': '587', 'AUTH_SMTP_MODE': 'starttls', 'AUTH_SMTP_TIMEOUT': '8',
        'AUTH_SMTP_FROM': 'verification@sender.test', 'AUTH_SMTP_ENVELOPE_FROM': 'returns@sender.test',
        'AUTH_SMTP_CA_FILE': '/certs/server-ca.crt',
    }.items():
        monkeypatch.setenv(name, value)
    for name in ('AUTH_SMTP_CLIENT_CERT_FILE', 'AUTH_SMTP_CLIENT_KEY_FILE'):
        monkeypatch.delenv(name, raising=False)
    context = MagicMock()
    monkeypatch.setattr(mail.ssl, 'create_default_context', lambda **kwargs: context)
    smtp = MagicMock()
    smtp.__enter__.return_value = smtp
    connect = MagicMock(return_value=smtp)
    monkeypatch.setattr(mail.smtplib, 'SMTP', connect)
    with pytest.raises(ValueError, match='certificat client'):
        mail.send_mail('recipient@example.test', 'welcome')
    connect.assert_not_called()

    monkeypatch.setenv('AUTH_SMTP_CLIENT_CERT_FILE', '/certs/client.crt')
    monkeypatch.setenv('AUTH_SMTP_CLIENT_KEY_FILE', '/certs/client.key')
    mail.send_mail('recipient@example.test', 'welcome')
    context.load_cert_chain.assert_called_once_with(certfile='/certs/client.crt', keyfile='/certs/client.key')
    connect.assert_called_once_with('smtp.sender.test', 587, timeout=8)
    assert [method[0] for method in smtp.method_calls] == ['starttls', 'send_message']


def test_gmail_uses_verified_starttls_then_auth_and_distinct_recipient(monkeypatch):
    for name, value in {
        'AUTH_SMTP_PROFILE': 'gmail', 'AUTH_SMTP_HOST': 'smtp.gmail.com', 'AUTH_SMTP_PORT': '587',
        'AUTH_SMTP_MODE': 'starttls', 'AUTH_SMTP_USER': 'demo@gmail.com',
        'AUTH_SMTP_FROM': 'demo@gmail.com', 'AUTH_SMTP_ENVELOPE_FROM': 'demo@gmail.com',
        'AUTH_SMTP_PASSWORD': 'aaaa bbbb cccc dddd', 'AUTH_ALLOW_TEST_EMAIL': '0',
    }.items():
        monkeypatch.setenv(name, value)
    smtp = MagicMock()
    smtp.__enter__.return_value = smtp
    monkeypatch.setattr(mail.smtplib, 'SMTP', MagicMock(return_value=smtp))
    mail.send_mail('person@example.org', 'welcome')
    assert [m[0] for m in smtp.method_calls] == ['starttls', 'login', 'send_message']
    context = smtp.starttls.call_args.kwargs['context']
    assert context.check_hostname and context.verify_mode == mail.ssl.CERT_REQUIRED
    assert smtp.send_message.call_args.kwargs == {'from_addr': 'demo@gmail.com', 'to_addrs': ['person@example.org']}
    smtp.reset_mock()
    smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b'dummy secret')
    with pytest.raises(smtplib.SMTPAuthenticationError):
        mail.send_mail('person@example.org', 'welcome')
    smtp.send_message.assert_not_called()
    monkeypatch.setenv('AUTH_SMTP_FROM', 'other@gmail.com')
    with pytest.raises(ValueError, match='identique'):
        mail.smtp_configuration()


def test_gmail_daily_limit_blocks_submission(monkeypatch, caplog):
    from fastapi import HTTPException

    monkeypatch.setenv('AUTH_SMTP_PROFILE', 'gmail')
    send = MagicMock()
    monkeypatch.setattr(routes, 'send_mail', send)
    account = MagicMock()
    account.quota.side_effect = HTTPException(429, 'quota atteint')
    routes.send_safely('recipient@example.test', 'verify', '012345', account=account)
    account.quota.assert_called_once_with('gmail-submission', 'all', 'all', address_limit=120, ip_limit=120, seconds=86400)
    send.assert_not_called()
    assert 'Plafond local' in caplog.text and '012345' not in caplog.text
