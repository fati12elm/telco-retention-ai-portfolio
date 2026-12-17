"""SMTP delivery. Authentication material is never logged."""
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from functools import lru_cache
from html import escape
import logging
import os
import re
import smtplib
import ssl

from branding import DEEP, RED, SILVER_LIGHT, ROOT, SLOGAN

MESSAGES = {
    'verify': ('Vérifiez votre adresse', 'Votre code de vérification est {code}. Il expire dans 10 minutes.'),
    'reset': ('Réinitialisez votre mot de passe', 'Votre code de réinitialisation est {code}. Il expire dans 10 minutes.'),
    'welcome': ('Bienvenue', 'Votre compte est vérifié. Vous pouvez vous connecter à TELCO RETENTION AI.'),
    'password': ('Mot de passe modifié', 'Votre mot de passe a été modifié. Les anciennes sessions ont été révoquées.'),
    'security': ('Sécurité de votre compte', 'Les accès ou le statut de votre compte ont été modifiés.'),
}


@lru_cache(maxsize=1)
def mail_logo():
    return (ROOT / 'logo-mail.png').read_bytes()


def build_message(recipient, template, code=None, first_name=None):
    subject, text = MESSAGES[template]
    text = text.format(code=code)
    message = EmailMessage()
    message['Subject'] = f'TELCO RETENTION AI · {subject}'
    configured_sender = (os.getenv('AUTH_GMAIL_FROM', '') if os.getenv('AUTH_MAIL_TRANSPORT') == 'gmail-api'
                         else os.getenv('AUTH_SMTP_FROM', 'no-reply@telco.test'))
    display, address = parseaddr(configured_sender)
    message['From'] = Address(display_name=os.getenv('AUTH_SMTP_DISPLAY_NAME') or display or 'TELCO RETENTION AI', addr_spec=address)
    message['To'] = recipient
    message['Date'] = formatdate(usegmt=True)
    sender_domain = parseaddr(message['From'])[1].rpartition('@')[2]
    message['Message-ID'] = make_msgid(domain=sender_domain)
    caution = 'Ne partagez jamais ce code. Si vous n’êtes pas à l’origine de cette demande, ignorez ce message.'
    greeting = f'Bonjour {first_name},' if first_name else 'Bonjour,'
    body = f'{greeting}\n\n{text}'
    if code:
        body += f'\n\n{caution}'
    message.set_content(f'{body}\n\nTELCO RETENTION AI\n{SLOGAN}')
    logo_id = make_msgid(domain=sender_domain)
    otp = (f'<p style="font-size:26px;letter-spacing:4px;font-weight:bold">{escape(code)}</p>'
           f'<p>Ce code expire dans dix minutes.</p><p>{escape(caution)}</p>') if code else ''
    intro = 'Votre code de vérification' if template == 'verify' else 'Votre code de réinitialisation'
    message.add_alternative(
        f'<html lang="fr"><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        f'<body style="background:{SILVER_LIGHT};margin:0;padding:12px;font-family:sans-serif">'
        f'<div style="max-width:560px;margin:auto">'
        f'<div style="background:{DEEP};color:white;border-bottom:4px solid {RED};padding:18px">'
        f'<img src="cid:{logo_id[1:-1]}" width="44" height="44" alt="" style="vertical-align:middle;margin-right:10px">'
        f'<strong>TELCO RETENTION AI</strong><p style="margin:8px 0 0">{escape(SLOGAN)}</p></div>'
        f'<div style="background:white;padding:18px"><p>{escape(greeting)}</p>'
        f'<h1>{escape(subject)}</h1><p>{escape(intro if code else text)}</p>{otp}</div></div></body></html>',
        subtype='html',
    )
    message.get_payload()[-1].add_related(mail_logo(), maintype='image', subtype='png', cid=logo_id,
                                          disposition='inline', filename='telco.png')
    return message


def smtp_configuration():
    """Validate the selected profile without opening a network connection."""
    profile = os.getenv('AUTH_SMTP_PROFILE')
    host = os.getenv('AUTH_SMTP_HOST')
    port = os.getenv('AUTH_SMTP_PORT')
    mode = os.getenv('AUTH_SMTP_MODE')
    if profile == 'gmail' and (host, port, mode) == ('smtp.gmail.com', '587', 'starttls'):
        user = os.getenv('AUTH_SMTP_USER', '')
        sender = parseaddr(os.getenv('AUTH_SMTP_FROM', ''))[1]
        if (not re.fullmatch(r'[a-zA-Z0-9._+\-]+@gmail\.com', user, re.IGNORECASE)
                or sender.lower() != user.lower()
                or (os.getenv('AUTH_SMTP_ENVELOPE_FROM') or user).lower() != user.lower()
                or os.getenv('AUTH_ALLOW_TEST_EMAIL') == '1'):
            raise ValueError('Le profil Gmail exige un expéditeur Gmail identique au compte authentifié.')
        gmail_password()
        smtp_timeout()
        return host, int(port), ssl.create_default_context()
    if os.getenv('AUTH_SMTP_USER') or os.getenv('AUTH_SMTP_PASSWORD'):
        raise ValueError('Ce déploiement utilise uniquement le transport SMTP interne.')
    if profile == 'development' and (host, port, mode) == ('mailpit', '1025', 'plain'):
        return host, int(port), None
    direct = profile == 'direct' and (host, port, mode) == ('postfix', '25', 'starttls')
    remote = profile == 'remote' and port == '587' and mode == 'starttls' and re.fullmatch(
        r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}', host or '')
    if direct or remote:
        if os.getenv('AUTH_ALLOW_TEST_EMAIL') == '1':
            raise ValueError('Les adresses fictives sont réservées au mode de développement.')
        ca = os.getenv('AUTH_SMTP_CA_FILE')
        sender = parseaddr(os.getenv('AUTH_SMTP_FROM', ''))[1]
        envelope = os.getenv('AUTH_SMTP_ENVELOPE_FROM', '')
        domain = sender.rpartition('@')[2]
        if not ca or not domain or not envelope.rpartition('@')[0] or envelope.rpartition('@')[2] != domain:
            raise ValueError('Le profil direct exige une CA et deux adresses du même domaine.')
        if remote and not host.lower().endswith('.' + domain.lower()):
            raise ValueError('Le nom SMTP distant doit appartenir au domaine expéditeur.')
        context = ssl.create_default_context(cafile=ca)
        if remote:
            cert = os.getenv('AUTH_SMTP_CLIENT_CERT_FILE')
            key = os.getenv('AUTH_SMTP_CLIENT_KEY_FILE')
            if not cert or not key:
                raise ValueError('Le profil distant exige un certificat client et sa clé.')
            context.load_cert_chain(certfile=cert, keyfile=key)
        smtp_timeout()
        return host, int(port), context
    raise ValueError('Sélectionner un profil SMTP cohérent, development, gmail, direct ou remote.')


def gmail_password():
    password = ''.join(os.getenv('AUTH_SMTP_PASSWORD', '').split())
    if not re.fullmatch(r'[a-zA-Z0-9]{16}', password):
        raise ValueError('Le profil Gmail exige un mot de passe d’application Google.')
    return password


def smtp_timeout():
    try:
        timeout = float(os.getenv('AUTH_SMTP_TIMEOUT', '5'))
    except ValueError:
        timeout = 0
    if not 0 < timeout <= 30:
        raise ValueError('Le délai SMTP doit être compris entre 0 et 30 secondes.')
    return timeout


def gmail_api_configuration():
    from api.accounts.gmail_api import configuration
    sender = os.getenv('AUTH_GMAIL_FROM', '')
    if os.getenv('AUTH_ALLOW_TEST_EMAIL') == '1' or not re.fullmatch(r'[a-zA-Z0-9._+\-]+@gmail\.com', sender, re.IGNORECASE):
        raise ValueError('Gmail API exige un expéditeur Gmail configuré.')
    configuration()


def validate_mail_configuration():
    transport = os.getenv('AUTH_MAIL_TRANSPORT', 'smtp')
    if transport == 'gmail-api':
        gmail_api_configuration()
    elif transport == 'smtp':
        smtp_configuration()
    else:
        raise ValueError('Transport de courrier non reconnu.')


def send_mail(recipient, template, code=None, first_name=None):
    """Submit to the selected transport. Acceptance does not prove delivery."""
    if os.getenv('AUTH_MAIL_TRANSPORT') == 'gmail-api':
        from api.accounts.gmail_api import submit
        gmail_api_configuration()
        submit(build_message(recipient, template, code, first_name))
        return
    if os.getenv('AUTH_MAIL_TRANSPORT', 'smtp') != 'smtp':
        raise ValueError('Transport de courrier non reconnu.')
    host, port, context = smtp_configuration()
    message = build_message(recipient, template, code, first_name)
    envelope = os.getenv('AUTH_SMTP_ENVELOPE_FROM') or parseaddr(message['From'])[1]
    with smtplib.SMTP(host, port, timeout=smtp_timeout()) as smtp:
        if context:
            smtp.starttls(context=context)
        if host == 'smtp.gmail.com':
            smtp.login(os.environ['AUTH_SMTP_USER'], gmail_password())
        smtp.send_message(message, from_addr=envelope, to_addrs=[recipient])
        logging.getLogger('uvicorn.error').info('Message accepté par le serveur de soumission SMTP (%s).', template)
