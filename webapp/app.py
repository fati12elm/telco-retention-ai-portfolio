"""Point d’entrée du tableau de bord Streamlit."""
from pathlib import Path

from branding import CSS_TOKENS, LOGO, NAME

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from webapp.account_access import AUTH_ENABLED, require_account
from webapp.data import api_health, demo_scores
from webapp.ui import brand, status
from webapp.performance import performance_page
from webapp.pages import about_page, analysis_page, campaign_page, dashboard, monitoring_page, prediction_page

st.set_page_config(page_title=NAME, page_icon=LOGO,
                   layout='wide', initial_sidebar_state='auto')
st.markdown(f"<style>{CSS_TOKENS}{Path(__file__).with_name('theme.css').read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True)

PAGES = {
    'Tableau de bord': ('dashboard', dashboard),
    'Prédiction individuelle': ('person_search', prediction_page),
    'Analyse des clients': ('groups', analysis_page),
    'Campagnes': ('campaign', campaign_page),
    'Surveillance MLOps': ('monitoring', monitoring_page),
    'Performance et explicabilité': ('query_stats', performance_page),
    'À propos': ('info', about_page),
}

account = require_account() if AUTH_ENABLED else None
if account:
    role = account['role']
    st.session_state['_role'] = role
    restricted = {
        'mlops': {'Prédiction individuelle', 'Analyse des clients', 'Campagnes'},
        'observer': {'Prédiction individuelle', 'Analyse des clients', 'Campagnes', 'Performance et explicabilité'},
    }.get(role, set())
else:
    restricted = set()

with st.sidebar:
    brand()
    if account:
        labels = {'standard': 'Standard', 'observer': 'Observateur', 'mlops': 'Ingénieur MLOps', 'admin': 'Administrateur'}
        st.text(f"{account['first_name']} {account['last_name']}")
        st.caption(labels[role])
        st.link_button('Mon profil', '/compte/profil')
        st.link_button('Déconnexion', '/compte/deconnexion')
        if role == 'admin':
            st.link_button('Administration', '/compte/administration')
    page = st.radio('Navigation', list(PAGES), format_func=lambda name: f':material/{PAGES[name][0]}: {name}',
                    key='navigation', label_visibility='collapsed')
    if st.button('Vérifier la connexion', use_container_width=True):
        api_health.clear()
        demo_scores.clear()
    health = api_health()
    if health:
        status('API en ligne', f"Modèle v{health['model_version']}", online=True)
    else:
        status('API indisponible', 'Derniers rapports locaux accessibles', online=False)

if page in restricted:
    st.info('Cette page nécessite un rôle autorisé. Votre accès est en lecture seule.')
else:
    PAGES[page][1](health)
