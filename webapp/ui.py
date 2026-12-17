"""Composants visuels et formatage français du tableau de bord."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

from branding import (
    BLUE, BLUE_LIGHT, DARK_RED, DEEP, FONT, INK, LOGO, MUTED, NAME, RED, RED_LIGHT,
    SECONDARY, SILVER, SILVER_LIGHT, SLOGAN,
)

RISK_COLORS = {'Faible': BLUE, 'Intermédiaire': MUTED, 'Élevé': RED}
RISK_STYLES = {
    'Faible': f'background-color:{BLUE_LIGHT};color:{BLUE}',
    'Intermédiaire': f'background-color:{SILVER_LIGHT};color:{INK}',
    'Élevé': f'background-color:{RED_LIGHT};color:{DARK_RED}',
}

ICONS = {
    'support': '<path d="M4 13v-2a8 8 0 0 1 16 0v5a4 4 0 0 1-4 4h-4M4 13h3v5H4a2 2 0 0 1-2-2v-1a2 2 0 0 1 2-2Zm16 0h-3v5h3a2 2 0 0 0 2-2v-1a2 2 0 0 0-2-2Z"/>',
    'activity': '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    'people': '<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2m2-15a3 3 0 0 1 0 6m1 3a4 4 0 0 1 3 4v2"/>',
    'alert': '<path d="M12 3 2 20h20L12 3Zm0 6v4m0 3v.5"/>',
    'wallet': '<rect x="3" y="6" width="18" height="14" rx="3"/><path d="M5 6V4h13m3 7h-6v4h6"/>',
    'trend': '<path d="m3 17 6-6 4 4 8-9m-6 0h6v6"/>',
    'target': '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    'pie': '<path d="M12 3v9h9A9 9 0 0 0 12 3Zm-3 1a9 9 0 1 0 11 11H9Z"/>',
    'distribution': '<path d="M3 20h18M5 17v-4h3v4m3 0V7h3v10m3 0v-7h3v7"/>',
    'segments': '<path d="M3 6h18M3 12h13M3 18h8"/><circle cx="20" cy="12" r="1"/><circle cx="15" cy="18" r="1"/>',
    'layers': '<path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/>',
}

KPI_ICONS = {
    'Average Precision': 'target', 'F1-score': 'distribution', 'ROC AUC': 'trend',
    'Clients dans le test': 'people',
    'Clients analysés': 'people', 'Clients affichés': 'people', 'Risque élevé': 'alert',
    'Variables en alerte': 'alert', 'Budget de campagne': 'wallet', 'Budget consommé': 'wallet',
    'Budget disponible': 'wallet', 'Coût des offres': 'wallet', 'Gain net estimé': 'trend',
    'Clients ciblés': 'target', 'Part à risque élevé': 'pie', 'Version active': 'layers',
    'Latence API p50': 'activity', 'Latence API p95': 'trend', 'Requêtes réussies': 'target',
}

HERO_ART = """<svg class="tr-hero-art" viewBox="0 0 500 220" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
<g fill="none" stroke="var(--silver)" stroke-width="1.2" opacity=".65">
  <path d="M0 190 135 158 227 184 298 101 390 147 488 75M135 158 199 85 298 101 365 45 488 75"/>
  <circle cx="135" cy="158" r="4"/><circle cx="199" cy="85" r="4"/><circle cx="227" cy="184" r="4"/>
  <circle cx="298" cy="101" r="6"/><circle cx="390" cy="147" r="4"/><circle cx="488" cy="75" r="5"/>
  <circle cx="365" cy="45" r="21"/><circle cx="365" cy="45" r="35"/>
</g>
<path d="M300 178h188" stroke="var(--white)" opacity=".35"/>
<path d="M338 177v-20m25 20v-32m25 32v-48m25 48v-70" stroke="var(--white)" stroke-width="8" stroke-linecap="round" opacity=".75"/>
<path d="M438 177V83" stroke="var(--red)" stroke-width="8" stroke-linecap="round"/>
<circle cx="365" cy="45" r="6" fill="var(--red)"/>
</svg>"""


def icon(name):
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[name] + '</svg>')


def brand():
    st.markdown(f'<div class="tr-brand"><div class="tr-mark">{LOGO.read_text(encoding="utf-8")}</div>'
                f'<div><strong>{NAME}</strong><small>{SLOGAN}</small></div></div>', unsafe_allow_html=True)


def status(label, detail, online):
    tone = '' if online else ' offline'
    st.markdown(f'<div class="tr-status" role="status"><span class="tr-dot{tone}"></span>'
                f'<strong>{escape(label)}</strong><small>{escape(detail)}</small></div>', unsafe_allow_html=True)


def number(value, digits=0):
    if value is None:
        return '—'
    return f'{value:,.{digits}f}'.replace(',', ' ').replace('.', ',')


def percent(value, digits=1):
    return '—' if value is None else f'{number(100 * value, digits)} %'


def money(value, digits=0):
    return '—' if value is None else f'{number(value, digits)} MAD'


def title(heading, description, hero=False, *, tagline=None, heading_suffix=None):
    variant = 'tr-hero tr-hero-featured' if hero else 'tr-hero'
    slogan = f'<p class="tr-about-slogan">{escape(tagline)}</p>' if tagline else ''
    heading_html = escape(heading)
    if heading_suffix and heading.endswith(heading_suffix):
        prefix = heading[:-len(heading_suffix)]
        heading_html = f'{escape(prefix)}<span class="tr-hero-brand-name">{escape(heading_suffix)}</span>'
    st.markdown(f'<section class="{variant}">{HERO_ART}<div class="tr-hero-copy">'
                f'<h1>{heading_html}</h1>{slogan}<p>{escape(description)}</p></div></section>',
                unsafe_allow_html=True)


def pills(*items):
    if items:
        blocks = ''.join(f'<span class="tr-pill {style}">{escape(str(text))}</span>' for text, style in items)
        st.markdown(f'<div class="tr-pills">{blocks}</div>', unsafe_allow_html=True)


def kpis(*entries):
    cards = []
    for label, value, detail in entries:
        tone = {'Risque élevé': 'risk', 'Part à risque élevé': 'risk', 'Variables en alerte': 'risk',
                'Gain net estimé': 'accent'}.get(label, 'blue')
        cards.append(f'<article class="tr-kpi {tone}"><span class="tr-kpi-icon">{icon(KPI_ICONS.get(label, "activity"))}</span>'
                     f'<div class="tr-kpi-copy"><span class="tr-kpi-label">{escape(label)}</span>'
                     f'<strong>{escape(str(value))}</strong><small>{escape(detail)}</small></div></article>')
    grid = ' tr-kpis-dashboard' if len(cards) == 7 else ''
    st.markdown(f'<div class="tr-kpis{grid}" style="--kpi-count:{len(cards)}">{"".join(cards)}</div>',
                unsafe_allow_html=True)


def budget_meter(budget, spent):
    usage = min(100, max(0, spent / budget * 100)) if budget > 0 else 0
    with st.container(border=True):
        st.subheader('Utilisation du budget')
        st.markdown(
            f'<div class="tr-budget"><div><strong>{money(spent, 2)}</strong>'
            f'<span>sur {money(budget, 2)}</span></div><progress aria-label="Budget consommé" '
            f'value="{usage}" max="100"></progress><small>{money(budget - spent, 2)} disponibles · '
            f'{number(usage, 1)} % consommés</small></div>', unsafe_allow_html=True)


def chart_heading(label, symbol):
    st.html(
        f'<h3 class="tr-chart-heading">'
        f'<span class="tr-heading-icon" aria-hidden="true">{icon(symbol)}</span>'
        f'<span class="tr-heading-label">{escape(label)}</span></h3>'
    )


def display(figure, key, height=285, *, font_size=12, background='white'):
    figure.update_layout(
        height=height, margin=dict(l=28, r=20, t=22, b=32), template='plotly_white',
        font=dict(family=FONT, size=font_size, color=INK),
        separators=', ', colorway=[BLUE, RED, SECONDARY, DEEP, SILVER], paper_bgcolor=background, plot_bgcolor=background, hoverlabel=dict(bgcolor=INK, font_color='white'),
        legend=dict(orientation='h', y=-.2),
    )
    figure.update_xaxes(gridcolor=SILVER_LIGHT, zerolinecolor=SILVER, automargin=True, tickfont=dict(color=MUTED, size=font_size))
    figure.update_yaxes(gridcolor=SILVER_LIGHT, zerolinecolor=SILVER, automargin=True, tickfont=dict(color=MUTED, size=font_size))
    st.plotly_chart(figure, theme=None, use_container_width=True,
                    config={'displaylogo': False, 'displayModeBar': False, 'locale': 'fr'}, key=key)


def prediction_section(label, symbol):
    st.html(
        f'<h4 class="tr-prediction-section">'
        f'<span class="tr-heading-icon" aria-hidden="true">{icon(symbol)}</span>'
        f'<span class="tr-heading-label">{escape(label)}</span></h4>'
    )


def prediction_empty():
    st.markdown(f'<div class="tr-prediction-empty"><span>{icon("activity")}</span>'
                '<strong>En attente d’un profil</strong>'
                '<p>Renseignez les champs et cliquez sur Calculer le risque.</p></div>',
                unsafe_allow_html=True)


def gauge(score, threshold, *, high_risk):
    tone = 'risk' if high_risk else 'accent'
    st.markdown(f'<div class="tr-prediction-value {tone}"><strong>{percent(score)}</strong>'
                '<span>Probabilité estimée de résiliation</span></div>', unsafe_allow_html=True)
    fig = go.Figure(go.Indicator(
        mode='gauge', value=score * 100,
        gauge={'axis': {'range': [0, 100], 'tickvals': [0, 25, 50, 75, 100], 'ticksuffix': ' %',
                        'tickfont': {'size': 12, 'color': MUTED}},
               'borderwidth': 0, 'bgcolor': 'white',
               'bar': {'color': RED if high_risk else BLUE, 'thickness': .32},
               'steps': [{'range': [0, threshold * 100], 'color': BLUE_LIGHT},
                         {'range': [threshold * 100, 100], 'color': RED_LIGHT}],
               'threshold': {'line': {'color': INK, 'width': 3}, 'thickness': .8, 'value': threshold * 100}},
    ))
    display(fig, 'risk-gauge', 185)


def prediction_factors(labels, values):
    def signed(value):
        sign = '+' if value > 0 else '−' if value < 0 else ''
        return sign + number(abs(value), 2)

    text = [signed(value) for value in values]
    colors = [RED if value > 0 else BLUE if value < 0 else MUTED for value in values]
    fig = go.Figure(go.Bar(
        y=labels, x=values, orientation='h', marker_color=colors, text=text, textposition='outside',
        cliponaxis=False, hovertemplate='%{y} · %{text} points<extra></extra>',
    ))
    extent = max(max(map(abs, values)), 1)
    fig.update_xaxes(title='Écart de score (points)',
                     range=[min(min(values), 0) - extent * .26, max(max(values), 0) + extent * .26])
    fig.update_yaxes(autorange='reversed')
    display(fig, 'individual-factors', max(200, 72 + 38 * len(labels)), font_size=13)
    pills(('Rouge · score plus haut qu’à la référence', 'warn'),
          ('Bleu · score plus bas qu’à la référence', 'demo'))


def prediction_suggestions(suggestions):
    items = ''.join(f'<li><span>{icon("target")}</span><span>{escape(tip)}</span></li>' for tip in suggestions)
    st.markdown(f'<ul class="tr-prediction-suggestions">{items}</ul>', unsafe_allow_html=True)


def horizontal(labels, values, key, axis=None, colors=None):
    fig = go.Figure(go.Bar(y=list(labels), x=list(values), orientation='h',
                           marker_color=colors if colors is not None else BLUE, hovertemplate='%{y} · %{x:.3f}<extra></extra>'))
    fig.update_yaxes(autorange='reversed')
    if axis:
        fig.update_xaxes(title=axis)
    display(fig, key, max(235, 45 + 29 * len(labels)))


def table(data, columns=None):
    st.dataframe(data, hide_index=True, use_container_width=True, column_config=columns)
