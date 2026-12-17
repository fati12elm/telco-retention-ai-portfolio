"""Public landing and same-origin account UI."""
from html import escape
import os
import re

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from branding import CSS_TOKENS, NAME, SLOGAN
from api.accounts.service import COOKIE
from api.accounts.oidc import FLOW_COOKIE, pending_flow, provider

portal = APIRouter(include_in_schema=False)
VIEWS = {
    'connexion-externe': ('Finaliser la connexion', 'Vérifiez votre adresse et acceptez les conditions.'),
    'connexion': ('Connexion', 'Accédez à votre espace de fidélisation.'),
    'inscription': ('Créer un compte', 'Vérifiez votre adresse e-mail pour activer votre compte.'),
    'verification': ('Vérifier votre adresse', 'Saisissez le code reçu par e-mail. Si aucun code n’arrive, vérifiez vos indésirables et utilisez le renvoi.'),
    'mot-de-passe-oublie': ('Mot de passe oublié', 'Demandez un code de réinitialisation.'),
    'reinitialisation': ('Réinitialiser le mot de passe', 'Saisissez le code reçu et choisissez un nouveau mot de passe.'),
    'deconnexion': ('Déconnexion', 'Fermez votre session sur cet appareil.'),
    'profil': ('Mon profil', 'Gérez vos coordonnées, votre mot de passe et vos sessions.'),
    'administration': ('Administration', 'Gérez les comptes, rôles et événements de sécurité.'),
    'confidentialite': ('Confidentialité', 'Conditions de la démonstration locale.'),
    'conditions': ('Conditions d’utilisation', 'Conditions de la démonstration locale.'),
}


def account_for(request):
    return request.app.state.accounts.session(request.cookies.get(COOKIE))


def shell(body, title=NAME, *, account=None):
    verification = os.getenv('GOOGLE_SITE_VERIFICATION', '') if os.getenv('TELCO_CLOUD') == '1' else ''
    verification_meta = (f'<meta name="google-site-verification" content="{verification}">'
                         if re.fullmatch(r'[A-Za-z0-9_-]{1,256}', verification) else '')
    nav = ('<a href="/espace/">Accéder à mon espace</a><a href="/compte/profil">Mon profil</a>'
           '<a class="button" href="/compte/deconnexion">Déconnexion</a>') if account else (
           '<a href="/compte/connexion">Se connecter</a>'
           '<a class="button" href="/compte/inscription">Créer un compte</a>')
    return HTMLResponse(f'''<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{verification_meta}
<title>{escape(title)}</title><link rel="icon" href="/compte-assets/logo.svg"><style>{CSS_TOKENS}</style>
<link rel="stylesheet" href="/compte-assets/portal.css"><script src="/compte-assets/portal.js" defer></script></head>
<body><header><nav aria-label="Navigation principale"><a class="brand" href="/"><img src="/compte-assets/logo.svg" alt="" width="40" height="40">{NAME}</a>
<div>{nav}</div></nav></header>
{body}<footer><span>{NAME}</span><a href="/compte/confidentialite">Confidentialité</a><a href="/compte/conditions">Conditions d’utilisation</a></footer></body></html>''',
                        headers={
                            'Cache-Control': 'no-store',
                            'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                                       "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
                            'X-Content-Type-Options': 'nosniff',
                        })


@portal.get('/')
def landing(request: Request):
    account = account_for(request)
    cta = '/espace/' if account else '/compte/inscription'
    label = 'Accéder à mon espace' if account else 'Créer un compte'
    return shell(f'''<main><section class="hero"><div><p class="eyebrow">Pilotage de la fidélisation</p>
<h1>{SLOGAN}</h1><p>Repérez les signaux de résiliation, comprenez les facteurs du score et simulez vos campagnes sous contrainte de budget.</p>
<div class="actions"><a class="button priority" href="{cta}">{label}</a></div></div>
<svg viewBox="0 0 320 240" aria-hidden="true"><g fill="none" stroke="var(--silver)" stroke-width="2">
<path d="M24 173 80 96l66 38 62-80 82 53M80 96l110 100 100-89"/><circle cx="208" cy="54" r="20"/><circle cx="208" cy="54" r="33"/>
<circle cx="80" cy="96" r="8"/><circle cx="146" cy="134" r="12"/><circle cx="190" cy="196" r="8"/><circle cx="290" cy="107" r="8"/></g>
<circle cx="208" cy="54" r="8" fill="var(--red)"/><path d="M44 213v-18m19 18v-28m19 28v-39m19 39v-50" stroke="white" stroke-linecap="round" stroke-width="5"/></svg></section>
<section id="fonctionnalites"><h2>Du score à la décision</h2><div class="grid">
<article><h3>Analyser</h3><p>Explorez le lot IBM ou importez un CSV pseudonymisé. Filtrez les clients et exportez votre sélection.</p></article>
<article><h3>Comprendre</h3><p>Consultez les métriques sur le test indépendant, les facteurs explicatifs et les écarts entre groupes.</p></article>
<article><h3>Simuler</h3><p>Testez un ciblage budgété et comparez les gains estimés selon vos hypothèses.</p></article></div></section>
<section class="grid"><article><h2>Performance et limites</h2><p>Les scores viennent d’un modèle entraîné sur le jeu de démonstration IBM. Une probabilité de résiliation ne mesure pas l’effet d’une offre.</p></article>
<article><h2>Accès individuel</h2><p>Chaque compte est vérifié par e-mail. Les résultats des imports sont limités à votre session. Les outils internes restent séparés de cet espace.</p></article></section>
<section><h2>Questions fréquentes</h2><details><summary>Le gain simulé est-il un résultat commercial observé ?</summary><p>Le calcul combine des hypothèses de coût, de marge et d’efficacité. Une mesure de l’effet réel exige une évaluation distincte.</p></details>
<details><summary>Quelles données puis-je utiliser ?</summary><p>Pour cette démonstration, utilisez le lot IBM fourni ou des données de test pseudonymisées.</p></details>
<details><summary>Comment accéder à l’espace ?</summary><p>Créez un compte, vérifiez votre e-mail puis connectez-vous.</p></details>
<p><a class="button" href="{cta}">Essayer la plateforme</a></p></section></main>''', account=account)


@portal.get('/compte/{page}')
def account_page(page: str, request: Request):
    if page not in VIEWS:
        return HTMLResponse('Page introuvable', status_code=404)
    title, subtitle = VIEWS[page]
    account = account_for(request)
    if page in ('profil', 'administration'):
        if not account:
            return RedirectResponse('/compte/connexion', status_code=303)
        if page == 'administration' and account['role'] != 'admin':
            return HTMLResponse('Accès administrateur requis.', status_code=403)
    legal = {
        'confidentialite': '<p>Le compte stocke votre identité, votre adresse et les événements de sécurité. Les imports sont traités pour la session. Utilisez la suppression du compte dans votre profil. Les événements de sécurité pseudonymisés peuvent être conservés. Cette politique de démonstration reste à valider avant publication.</p>',
        'conditions': '<p>La plateforme fournit une démonstration d’analyse et de simulation. Utilisez uniquement des données que vous êtes autorisé à traiter. Les résultats nécessitent une revue humaine. Conditions à valider avant toute ouverture publique.</p>',
    }
    if os.getenv('TELCO_CLOUD') == '1' and page in legal:
        subtitle = 'Démonstration hébergée'
        if page == 'confidentialite':
            legal[page] = (
                '<p>Les données du compte et les événements de sécurité sont stockés dans PostgreSQL chez Neon. '
                'Render héberge l’application. Google intervient pour la connexion facultative et la messagerie de vérification. '
                'Les lots importés sont traités dans votre session. Utilisez des données de démonstration ou pseudonymisées. '
                'La politique et ses modalités de contact restent à valider avant ouverture.</p>'
            )
    content = legal.get(page, '<div id="account-panel"><noscript>Activez JavaScript pour utiliser les formulaires.</noscript></div>')
    if page in ('connexion', 'inscription') and provider():
        content = f'''<div class="oidc-options">
<a class="oidc-button oidc-google" href="/auth/oidc/google/start">
<img src="/compte-assets/google-logo.png" alt="" width="20" height="20">Continuer avec Google</a>
<p>ou</p></div>{content}'''
    if page == 'connexion-externe':
        flow = pending_flow(request.app.state.accounts, request.cookies.get(FLOW_COOKIE))
        if not flow or flow.get('provider') != 'google' or not provider():
            return oidc_error('Cette demande a expiré ou a déjà été utilisée.', 400)
        email = escape(flow['email'], quote=True)
        if flow.get('link_id'):
            title = 'Associer votre compte Google'
            subtitle = ('Un compte TELCO RETENTION AI existe déjà avec cette adresse e-mail. '
                        'Pour sécuriser votre compte, confirmez votre identité afin d’associer votre compte Google. '
                        'Cette opération ne sera nécessaire qu’une seule fois.')
            content = f'''<form class="oidc-form" method="post" action="/auth/oidc/complete">
<label>Adresse e-mail<input type="email" value="{email}" readonly></label>
<label>Mot de passe TELCO RETENTION AI<input type="password" name="password" maxlength="128"
autocomplete="current-password" required></label>
<button type="submit" name="confirm_link" value="true">Associer mon compte</button></form>
<p class="context-links"><a href="/compte/mot-de-passe-oublie">Mot de passe oublié</a>
<a href="/compte/verification">Vérifier mon adresse</a></p>'''
        else:
            if not flow['trusted']:
                subtitle = 'Confirmez votre adresse. Un code à six chiffres permettra de la vérifier.'
            content = f'''<form class="oidc-form" method="post" action="/auth/oidc/complete">
<label>Adresse e-mail<input name="email" type="email" maxlength="254" value="{email}" required
{"readonly" if flow["trusted"] else ""}></label>
<label><input type="checkbox" name="accepted_terms" value="true" required>
J’accepte les <a href="/compte/conditions">conditions</a> et la <a href="/compte/confidentialite">politique de confidentialité</a>.</label>
<button type="submit">Continuer</button></form>'''
    return account_layout(page, title, subtitle, content, account)


def account_layout(page, title, subtitle, content, account=None):
    return shell(f'''<main class="account-layout" data-page="{page}">
<aside><img src="/compte-assets/logo.svg" alt="" width="64" height="64"><p>{NAME}</p><strong>{SLOGAN}</strong><a href="/">Retour à l’accueil</a></aside>
<section class="account-card"><h1>{title}</h1><p>{subtitle}</p><div id="feedback" role="status" aria-live="polite"></div>{content}</section></main>''', f'{title} — {NAME}', account=account)


def oidc_error(message, status):
    retry = '<a href="/auth/oidc/google/start">Réessayer avec Google</a>' if provider() else ''
    resume = ('<a href="/compte/connexion-externe">Reprendre l’association</a>'
              if message == 'Mot de passe TELCO RETENTION AI incorrect.' else '')
    content = f'''<p class="context-links">{resume}{retry}<a href="/compte/connexion">Se connecter</a>
<a href="/compte/mot-de-passe-oublie">Mot de passe oublié</a><a href="/">Retour à l’accueil</a></p>'''
    response = account_layout('connexion-externe', 'Connexion avec Google', escape(message), content)
    response.status_code = status
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response
