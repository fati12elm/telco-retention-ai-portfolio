"""Gmail HTTP transport with a fixed endpoint and redacted failures."""
from base64 import urlsafe_b64encode
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

TOKEN_URL = 'https://oauth2.googleapis.com/token'
SEND_URL = 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def post(url, data, headers):
    try:
        with build_opener(NoRedirect()).open(Request(url, data=data, headers=headers), timeout=12) as response:
            return json.loads(response.read(65536))
    except HTTPError as error:
        reason = 'quota ou accès refusé' if error.code in (403, 429) else 'soumission refusée'
        error.close()
        raise OSError(f'Gmail API : {reason}.') from None
    except (URLError, ValueError):
        raise OSError('Gmail API indisponible.') from None


def configuration():
    fields = {key: os.getenv('AUTH_GMAIL_' + key.upper()) for key in ('client_id', 'client_secret', 'refresh_token')}
    if not all(fields.values()):
        raise ValueError('Configuration Gmail API incomplète.')
    return fields


def submit(message):
    fields = configuration()
    response = post(TOKEN_URL, urlencode({**fields, 'grant_type': 'refresh_token'}).encode(),
                    {'Content-Type': 'application/x-www-form-urlencoded'})
    token = response.get('access_token') if isinstance(response, dict) else None
    if not isinstance(token, str) or not token or not token.isascii() or any(c.isspace() for c in token):
        raise OSError('Autorisation Gmail API invalide.')
    accepted = post(SEND_URL, json.dumps({'raw': urlsafe_b64encode(message.as_bytes()).decode('ascii')}).encode(),
                    {'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'})
    if not isinstance(accepted, dict) or not accepted.get('id'):
        raise OSError('Acceptation Gmail API non confirmée.')
