"""Validate the gateway session on every protected Streamlit rerun."""
from os import getenv

import requests
import streamlit as st

from src.spreadsheet_csv import spreadsheet_csv

COOKIE = 'telco_session'
API = getenv('API_URL', 'http://127.0.0.1:8000').rstrip('/')
AUTH_ENABLED = getenv('TELCO_ACCOUNTS') == '1'


def account_request(method, path, **kwargs):
    return requests.request(method, API + path, cookies={COOKIE: st.context.cookies.get(COOKIE, '')},
                            timeout=(2, 10), **kwargs)


def require_account():
    try:
        response = account_request('GET', '/auth/me')
        if response.ok:
            user = response.json()
            identity = (user['id'], st.context.cookies.get(COOKIE))
            if st.session_state.get('_account_binding') not in (None, identity):
                st.session_state.clear()
            st.session_state['_account_binding'] = identity
            return user
        unavailable = response.status_code >= 500
    except (requests.RequestException, ValueError):
        unavailable = True
    st.session_state.clear()
    st.error('Service de comptes indisponible.' if unavailable else 'Votre session a expiré.')
    st.link_button('Se connecter', '/compte/connexion')
    st.stop()


def download(label, data, *, file_name, mime, icon):
    if not AUTH_ENABLED:
        if mime == 'text/csv':
            data = spreadsheet_csv(data)
        return st.download_button(label, data, file_name=file_name, mime=mime, icon=icon)
    try:
        content = data.encode() if isinstance(data, str) else data
        response = account_request('POST', '/internal/exports', data=content,
                                   params={'name': file_name, 'media': mime})
        response.raise_for_status()
        st.link_button(label, response.json()['path'], icon=icon)
    except (requests.RequestException, ValueError, KeyError):
        st.caption('Export momentanément indisponible.')
