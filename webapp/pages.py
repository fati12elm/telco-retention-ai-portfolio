"""Parcours métier de TELCO RETENTION AI."""
from datetime import date, datetime
from html import escape
import os
from pathlib import Path

from src.customer_schema import BatchCustomer
import json
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from webapp.account_access import download
from webapp.data import (
    FEATURES, REPORTS, TARGET_COLUMNS, api, demo_campaign, demo_file, demo_scores,
    format_scores, read_analysis_report, read_lot, report_json, orchestration_status,
    prefect_run_details, prefect_demo_summary,
)
from branding import BLUE, DEEP, GREEN, GREEN_LIGHT, INK, RED, SECONDARY, SLOGAN
from webapp.ui import RISK_COLORS, RISK_STYLES, budget_meter, chart_heading, display, gauge, horizontal, icon, kpis, money, number, percent, pills, prediction_empty, prediction_factors, prediction_section, prediction_suggestions, table, title

CONTRACTS = {'Month-to-month': 'Mensuel', 'One year': 'Un an', 'Two year': 'Deux ans'}
PAYMENTS = {
    'Electronic check': 'Chèque électronique', 'Mailed check': 'Chèque postal',
    'Bank transfer (automatic)': 'Virement automatique', 'Credit card (automatic)': 'Carte automatique',
}
INTERNET = {'DSL': 'DSL', 'Fiber optic': 'Fibre optique', 'No': 'Aucun'}
SERVICES = {'Yes': 'Oui', 'No': 'Non', 'No internet service': 'Sans accès Internet'}
TARGET_LABELS = {
    'customerID': 'Identifiant client', 'risk': 'Risque (%)',
    'expected_net_gain_mad': 'Gain estimé (MAD)', 'offer_cost_mad': 'Coût (MAD)', 'model_version': 'Modèle',
}
SUGGESTIONS = {
    'Contract': 'Vérifier si la durée et les conditions du contrat correspondent aux besoins du client.',
    'MonthlyCharges': 'Examiner les charges mensuelles et les options adaptées à son usage.',
    'TotalCharges': 'Vérifier la lisibilité des charges cumulées et expliquer les postes de facturation.',
    'PaymentMethod': 'Vérifier si le moyen de paiement actuel convient au client.',
    'InternetService': 'Faire le point sur la qualité de l’accès Internet et les besoins de connexion.',
    'TechSupport': 'Proposer un bilan de l’assistance et du suivi des demandes.',
    'OnlineSecurity': 'Présenter les options de sécurité adaptées à son usage.',
    'PaperlessBilling': 'Vérifier la préférence du client pour la remise des factures.',
    'tenure': 'Faire un point sur l’expérience et les besoins actuels du client.',
}


def lot_for_view(health):
    lot = st.session_state.get('scored_lot')
    if lot is not None:
        return lot
    demo = demo_file()
    if health and demo:
        try:
            return demo_scores(str(demo), demo.stat().st_mtime_ns, health['model_version'],
                               read_only=st.session_state.get('_role') in ('observer', 'mlops'))
        except OSError:
            pass
    return None


def show_scope(result, health, *extra):
    items = [(f"Modèle v{result['version']}", 'blue')]
    if result.get('month'):
        items.append((f"Lot {result['month']}", 'blue'))
    if result['demo']:
        items.append(('Démonstration · données IBM', 'demo'))
    if not health:
        items.append(('API indisponible', 'warn'))
    elif str(health['model_version']) != str(result['version']):
        items.append(('Calcul d’une version antérieure', 'warn'))
    pills(*items, *extra)


def segment_chart(frame, key, *, featured=False, integer_counts=False):
    counts = frame['segment'].value_counts().reindex(RISK_COLORS, fill_value=0)
    fig = go.Figure(go.Bar(
        x=list(counts.index), y=counts.to_list(), marker_color=list(RISK_COLORS.values()),
        text=counts.to_list(), textposition='outside',
        hovertemplate='%{y} clients<extra></extra>',
    ))
    fig.update_yaxes(title='Clients', rangemode='tozero', range=[0, max(1, float(counts.max()) * 1.2)])
    if integer_counts:
        fig.update_yaxes(tickformat='d', dtick=1 if counts.max() <= 5 else None)
    if featured:
        display(fig, key, height=335, font_size=14, background='rgba(0,0,0,0)' if integer_counts else 'white')
    else:
        display(fig, key)


def distribution_chart(frame, threshold, key, *, featured=False, integer_counts=False):
    fig = go.Figure(go.Histogram(x=(frame.risk * 100).to_list(), nbinsx=20, marker_color=BLUE,
                                hovertemplate='%{x} % · %{y} clients<extra></extra>'))
    threshold_percent = threshold * 100
    digits = 0 if round(threshold_percent, 6).is_integer() else 2
    threshold_label = f'Seuil : {percent(threshold, digits)}' if featured else 'Seuil'
    fig.add_vline(x=threshold_percent, line_dash='dash', line_color=INK,
                  annotation_text=threshold_label,
                  annotation_position='top left' if threshold_percent > 70 else 'top right')
    fig.update_xaxes(title='Score de résiliation', ticksuffix=' %', range=[0, 100])
    fig.update_yaxes(title='Clients')
    if integer_counts:
        fig.update_yaxes(tickformat='d', dtick=1 if len(frame) <= 5 else None)
    if featured:
        display(fig, key, height=335, font_size=14, background='rgba(0,0,0,0)' if integer_counts else 'white')
    else:
        display(fig, key)


def dashboard(health):
    title('Tableau de bord', 'Suivez le risque de résiliation et le potentiel de vos campagnes.', hero=True)
    lot = lot_for_view(health)
    campaign = st.session_state.get('campaign_result') or demo_campaign()
    # Le budget et le gain doivent correspondre au lot affiché.
    if lot and campaign:
        same_scope = (lot['month'] == campaign['month'] and lot['demo'] == campaign['demo']
                      and str(lot['version']) == str(campaign['summary']['model_version']))
        if not same_scope:
            campaign = None
    summary = campaign['summary'] if campaign else {}
    cards = lot['table'] if lot else None
    total = len(cards) if cards is not None else summary.get('total_customers')
    high_risk = int(cards.segment.eq('Élevé').sum()) if cards is not None else None
    if lot:
        show_scope(lot, health)
    elif campaign:
        show_scope({**campaign, 'version': summary['model_version']}, health)
    kpis(
        ('Clients analysés', number(total), 'Dans le lot affiché'),
        ('Risque élevé', number(high_risk), 'Au-dessus du seuil du modèle'),
        ('Budget de campagne', money(summary.get('assumptions', {}).get('budget_mad')), 'Plafond des offres'),
        ('Gain net estimé', money(summary.get('expected_net_gain_mad'), 2), 'Selon les hypothèses de rétention'),
        ('Clients ciblés', number(summary.get('targeted')), 'Offres sélectionnées'),
        ('Budget consommé', money(summary.get('total_offer_cost_mad'), 2), 'Coût total des offres'),
        ('Part à risque élevé', percent(high_risk / total) if high_risk is not None and total else '—',
         'Part du lot au-dessus du seuil'),
    )
    if lot is None:
        st.info('La distribution apparaîtra après l’analyse d’un lot dans Campagnes. Les scores exigent une connexion à l’API.')
        return
    left, right = st.columns(2)
    with left, st.container(border=True, key='dashboard-distribution-card'):
        chart_heading('Distribution des risques', 'distribution')
        distribution_chart(cards, lot['threshold'], 'dashboard-distribution', featured=True)
    with right, st.container(border=True, key='dashboard-segments-card'):
        chart_heading('Clients par segment', 'segments')
        segment_chart(cards, 'dashboard-segments', featured=True)


def select(label, choices, saved=None):
    options = list(choices)
    return st.selectbox(label, options, index=options.index(saved) if saved in choices else 0,
                        format_func=choices.get)


def prediction_page(health):
    title('Prédiction individuelle', 'Évaluez le risque d’un client et consultez les facteurs qui influencent son score.')
    form, result_box = st.columns([3, 2], gap='large')
    values = st.session_state.get('customer_profile', {})
    with form, st.container(key='prediction-form'), st.form('customer_form'):
        st.subheader('Informations du client')
        left, right = st.columns(2)
        with left:
            prediction_section('Profil client', 'people')
            tenure = st.number_input('Ancienneté (mois)', 0, 120, value=values.get('tenure', 12))
            senior = select('Client senior', {0: 'Non', 1: 'Oui'}, values.get('SeniorCitizen'))
            prediction_section('Facturation', 'wallet')
            monthly = st.number_input('Charges mensuelles', 0., 10000., value=values.get('MonthlyCharges', 75.))
            total = st.number_input('Charges cumulées', 0., 1000000., value=values.get('TotalCharges', 900.))
            payment = select('Mode de paiement', PAYMENTS, values.get('PaymentMethod'))
            paper = select('Facture dématérialisée', {key: SERVICES[key] for key in ('Yes', 'No')}, values.get('PaperlessBilling'))
        with right:
            prediction_section('Abonnement et contrat', 'layers')
            contract = select('Contrat', CONTRACTS, values.get('Contract'))
            internet = select('Accès Internet', INTERNET, values.get('InternetService'))
            prediction_section('Services et assistance', 'support')
            support = select('Assistance technique', SERVICES, values.get('TechSupport'))
            security = select('Sécurité en ligne', SERVICES, values.get('OnlineSecurity'))
        submitted = st.form_submit_button('Calculer le risque', type='primary', icon=':material/calculate:',
                                          use_container_width=True)

    with result_box, st.container(border=True, key='prediction-result'):
        chart_heading('Score de résiliation', 'activity')
        if submitted:
            payload = dict(tenure=tenure, Contract=contract, MonthlyCharges=monthly, TotalCharges=total,
                           PaymentMethod=payment, InternetService=internet, TechSupport=support,
                           OnlineSecurity=security, PaperlessBilling=paper, SeniorCitizen=senior)
            st.session_state.customer_profile = payload
            with st.spinner('Calcul du risque en cours…'):
                response = api('POST', '/v1/predict', json=payload)
            st.session_state.prediction_failed = response is None
            if response:
                st.session_state.last_prediction = response
        result = st.session_state.get('last_prediction')
        if result is None:
            prediction_empty()
            return
        if st.session_state.get('prediction_failed'):
            st.warning('La jauge affiche le dernier calcul réussi.')
        risk_badge = ('Risque élevé', 'warn') if result['high_risk'] else ('Risque sous le seuil', 'demo')
        show_scope({'version': result['model_version'], 'demo': False}, health, risk_badge)
        gauge(result['risk'], result['threshold'], high_risk=result['high_risk'])
        st.caption(f"Seuil de décision {percent(result['threshold'])} · score indicatif")
        chart_heading('Facteurs principaux', 'distribution')
        factors = result.get('explanations', [])
        if factors:
            prediction_factors([FEATURES.get(row['feature'], row['feature']) for row in factors],
                               [row['delta_probability'] * 100 for row in factors])
            st.caption('Variation liée au remplacement d’une variable par sa valeur de référence.')
        else:
            st.info('Aucun facteur individuel disponible.')
        with st.expander('Suggestions de fidélisation'):
            suggestions = list(dict.fromkeys(SUGGESTIONS[row['feature']] for row in factors
                                            if row['feature'] in SUGGESTIONS and row['delta_probability'] > 0))
            prediction_suggestions(suggestions or ['Consulter le contexte client avant de proposer une action.'])
            st.caption("Pistes à examiner avec le client. Leur effet sur la rétention n'a pas été mesuré.")


def reset_analysis_filters():
    st.session_state.analysis_segments = list(RISK_COLORS)
    st.session_state.analysis_contracts = list(CONTRACTS)
    st.session_state.analysis_query = ''


def analysis_counts(counts, key, axis):
    fig = go.Figure(go.Bar(
        x=counts.to_list(), y=counts.index.to_list(), orientation='h', marker_color=BLUE,
        text=[number(count) for count in counts], textposition='outside', cliponaxis=False,
        hovertemplate='%{y} · %{text} clients<extra></extra>',
    ))
    fig.update_xaxes(title=axis, tickformat='d', dtick=1 if counts.max() <= 5 else None,
                     range=[0, max(1.25, counts.max() * 1.22)])
    fig.update_yaxes(autorange='reversed')
    display(fig, key, height=265, font_size=13, background='rgba(0,0,0,0)')


def select_customer_csv(label, key):
    file = st.file_uploader(label, type='csv', key=key,
                            help='Sélectionnez ou glissez un fichier UTF-8 de 8 Mio et 10 000 lignes maximum.')
    if file is None:
        return None, None
    size = file.getbuffer().nbytes
    size_label = f'{number(size)} octets' if size < 1024 else f'{number(size / 1024, 1)} Kio'
    st.caption(f'Fichier sélectionné · {getattr(file, "name", "lot.csv")} · {size_label}')
    try:
        return file, read_lot(file)
    except (OSError, ValueError) as exc:
        st.error(f'CSV invalide · {exc}')
        return file, None


def customer_csv_help():
    with st.popover('Colonnes et formats attendus'):
        for name, definition in BatchCustomer.model_json_schema()['properties'].items():
            if 'enum' in definition:
                detail = ' / '.join(map(str, definition['enum']))
            elif 'minimum' in definition:
                kind = 'Entier' if definition['type'] == 'integer' else 'Nombre décimal avec un point'
                detail = f"{kind}, de {definition['minimum']} à {definition['maximum']}"
            else:
                detail = 'Identifiant pseudonymisé unique, de 1 à 128 caractères'
            st.markdown(f'`{name}` — {detail}')
    template = Path(__file__).resolve().parents[1] / 'examples/csv/clients_test_valides.csv'
    download('Télécharger un modèle CSV', template.read_bytes(),
             file_name='modele_clients.csv', mime='text/csv', icon=':material/download:')


def restore_demo_lot():
    st.session_state.pop('scored_lot', None)
    reset_analysis_filters()


def analysis_page(health):
    title('Analyse des clients', 'Explorez les scores de l’ensemble du lot, par segment et type de contrat.')
    with st.expander('Importer un nouveau lot de clients (facultatif)', expanded=False):
        with st.container(key='analysis-import'):
            st.caption('Sélectionnez ou glissez un lot CSV UTF-8. Limites de 8 Mio et 10 000 lignes.')
            file, source = select_customer_csv('Lot à analyser (CSV)', 'analysis_upload')
            if st.button('Analyser les clients', type='primary', icon=':material/calculate:', disabled=source is None):
                with st.spinner('Analyse des clients en cours…'):
                    result = api('POST', '/v1/score-batch', json={'customers': source.to_dict('records')})
                if result:
                    scored = format_scores(source, result, None)
                    scored['source_name'] = getattr(file, 'name', '')
                    st.session_state.scored_lot = scored
                    st.session_state.pop('campaign_result', None)
                    st.success(f"{number(len(scored['table']))} clients traités.")
            customer_csv_help()
            saved = st.session_state.get('scored_lot')
            if saved and not saved['demo'] and demo_file() is not None:
                st.button('Revenir au lot IBM de démonstration', on_click=restore_demo_lot)
    lot = lot_for_view(health)
    if lot is None:
        st.info('Aucun lot analysé disponible. Importez un CSV pour commencer.')
        return
    source_label = ()
    if not lot['demo']:
        name = lot.get('source_name')
        source_label = ((f'Fichier importé · {name}' if name else 'Fichier importé', 'blue'),)
    show_scope(lot, health, *source_label)
    frame = lot['table']
    with st.container(border=True, key='analysis-filters'):
        chart_heading('Filtres de segmentation', 'segments')
        left, right = st.columns(2)
        segments = left.multiselect('Segments de risque', list(RISK_COLORS), default=list(RISK_COLORS),
                                    key='analysis_segments')
        contracts = right.multiselect('Types de contrat', list(CONTRACTS), default=list(CONTRACTS),
                                      format_func=CONTRACTS.get, key='analysis_contracts')
        query = st.text_input('Rechercher un identifiant dans le lot', key='analysis_query')
        filtered = frame[frame.segment.isin(segments) & frame.Contract.isin(contracts)].sort_values('risk', ascending=False)
        if query:
            filtered = filtered[filtered.customerID.str.contains(query, case=False, regex=False)]
        st.caption(f'{number(len(filtered))} / {number(len(frame))} clients correspondent aux filtres.')
        st.button('Réinitialiser les filtres', icon=':material/restart_alt:', on_click=reset_analysis_filters)
        if filtered.empty:
            st.info('Aucun client ne correspond à ces filtres. Réinitialisez-les pour retrouver le lot complet.')
    if filtered.empty:
        return
    with st.container(key='analysis-kpis'):
        kpis(('Clients affichés', number(len(filtered)), f'{number(len(frame))} dans le lot'),
             ('Risque moyen', percent(filtered.risk.mean()), 'Pour la sélection affichée'),
             ('Risque élevé', number(int(filtered.segment.eq('Élevé').sum())), f"Seuil {percent(lot['threshold'])}"))
    a, b = st.columns(2)
    with a, st.container(border=True, key='analysis-segments-card'):
        chart_heading('Segmentation du lot', 'segments')
        segment_chart(filtered, 'analysis-segments', featured=True, integer_counts=True)
    with b, st.container(border=True, key='analysis-distribution-card'):
        chart_heading('Distribution des scores', 'distribution')
        distribution_chart(filtered, lot['threshold'], 'analysis-risk', featured=True, integer_counts=True)
    with st.container(key='analysis-detail'):
        with st.expander('Contrats, ancienneté, charges et services'):
            contract, charges, services = st.tabs(['Contrats', 'Charges et ancienneté', 'Services'])
            with contract:
                counts = filtered.Contract.map(CONTRACTS).value_counts()
                analysis_counts(counts, 'analysis-contracts', 'Clients')
            with charges:
                fig = go.Figure()
                for segment, subset in filtered.groupby('segment'):
                    fig.add_scatter(x=subset.tenure, y=subset.MonthlyCharges, mode='markers', name=segment,
                                    marker={'color': RISK_COLORS[segment], 'opacity': .72,
                                            'size': 8, 'line': {'color': 'white', 'width': .55}},
                                    hovertemplate='%{x:d} mois · %{y:.2f}<extra>%{fullData.name}</extra>')
                fig.update_xaxes(title='Ancienneté (mois)')
                fig.update_yaxes(title='Charges mensuelles (unités du lot)')
                display(fig, 'analysis-tenure-charges', height=315, font_size=13, background='rgba(0,0,0,0)')
            with services:
                counts = filtered.InternetService.map(INTERNET).value_counts()
                analysis_counts(counts, 'analysis-services', 'Clients par type d’accès Internet')
    with st.container(border=True, key='analysis-clients-table'):
        chart_heading('Clients analysés', 'people')
        rows = filtered.assign(Contract=filtered.Contract.map(CONTRACTS),
                               InternetService=filtered.InternetService.map(INTERNET),
                               TechSupport=filtered.TechSupport.map(SERVICES))
        labels = {'customerID': 'Identifiant client', 'risk': 'Risque (%)', 'segment': 'Segment',
                  'Contract': 'Contrat', 'tenure': 'Ancienneté (mois)', 'MonthlyCharges': 'Charges mensuelles',
                  'InternetService': 'Internet', 'TechSupport': 'Support technique'}
        styled = rows.rename(columns=labels).style.format({
            labels['tenure']: number,
            labels['MonthlyCharges']: lambda value: number(value, 2),
        }).map(RISK_STYLES.get, subset=['Segment'])
        table(styled, {'Risque (%)': st.column_config.ProgressColumn(min_value=0, max_value=1, format='percent')})
        download('Exporter les scores filtrés', filtered.to_csv(index=False, lineterminator='\r\n'),
                           file_name='scores_filtres.csv', mime='text/csv', icon=':material/download:')
        st.caption('Le segment intermédiaire commence à la moitié du seuil de décision. Cette segmentation sert à la lecture du lot.')


CAMPAIGN_FIELDS = {
    'budget_mad': ('Budget (MAD)', 0.0, 1e9, 10000.0, 'Plafond total consacré aux offres.'),
    'offer_cost_mad': ('Coût par offre (MAD)', 0.01, 1e6, 50.0, 'Coût engagé pour chaque client ciblé.'),
    'margin_per_month_mad': ('Marge mensuelle (MAD)', 0.0, 1e6, 100.0, 'Marge supposée pour un client retenu pendant un mois.'),
    'months': ('Horizon de rétention (mois)', 1, 120, 6, 'Durée sur laquelle la marge est projetée.'),
    'assumed_retention_effect': ('Efficacité supposée (%)', 0.0, 100.0, 25.0,
                                 'Hypothèse de rétention. Son effet causal n’a pas été mesuré.'),
}


def reset_campaign_hypotheses():
    for name, (_, _, _, default, _) in CAMPAIGN_FIELDS.items():
        st.session_state[f'campaign_{name}'] = default


def campaign_hypothesis_cards(settings):
    table(pd.DataFrame({
        'Hypothèse': ['Budget', 'Coût par offre', 'Marge mensuelle', 'Horizon de rétention', 'Efficacité supposée'],
        'Appliquée au dernier calcul': [
            money(settings['budget_mad'], 2), money(settings['offer_cost_mad'], 2),
            money(settings['margin_per_month_mad'], 2), f"{settings['months']} mois",
            percent(settings['assumed_retention_effect']),
        ],
    }))


def campaign_page(health):
    title('Campagnes de fidélisation', 'Importez un lot, vérifiez le budget et exportez les clients sélectionnés.')
    demo = demo_file()
    with st.container(border=True, key='campaign-prepare'):
        chart_heading('Préparer une campagne', 'target')
        st.caption('Le lot IBM de démonstration est disponible sans importation. Pour votre propre lot, choisissez un CSV UTF-8 de 8 Mio et 10 000 lignes maximum.')
        first, second = st.columns([2, 1])
        with first:
            file, source = select_customer_csv('Lot mensuel CSV', 'campaign_upload')
        with second:
            selected_month = st.date_input('Mois de campagne', value=date.today(), format='DD/MM/YYYY',
                                           help='Le mois et l’année servent à identifier le lot importé.').strftime('%Y-%m')
        with st.expander('Hypothèses de la campagne'):
            st.caption('Les paramètres saisis s’appliquent au prochain calcul. Les derniers résultats conservent leurs propres hypothèses.')
            columns = [*st.columns(3), *st.columns(2)]
            settings = {}
            for column, (name, (label, minimum, maximum, default, help_text)) in zip(columns, CAMPAIGN_FIELDS.items()):
                key = f'campaign_{name}'
                st.session_state.setdefault(key, default)
                settings[name] = column.number_input(label, minimum, maximum, key=key, help=help_text)
            settings['assumed_retention_effect'] /= 100
            st.button('Réinitialiser les hypothèses', icon=':material/restart_alt:', on_click=reset_campaign_hypotheses)
        primary, example = st.columns([2, 1])
        run = primary.button('Générer le ciblage', type='primary', icon=':material/play_arrow:',
                             disabled=source is None, use_container_width=True)
        demo_run = example.button('Tester avec le lot IBM', icon=':material/science:',
                                  disabled=demo is None, use_container_width=True)
        if file is None:
            st.caption('Importez un CSV pour activer Générer le ciblage.')
        if run or demo_run:
            month = demo.parent.name if demo_run else selected_month
            try:
                lot = read_lot(demo) if demo_run else source
            except (OSError, ValueError) as exc:
                st.error(f'CSV invalide · {exc}')
            else:
                records = lot.to_dict('records')
                with st.spinner('Analyse des clients et application du budget…'):
                    result = api('POST', '/v1/campaigns', json={'customers': records, 'settings': settings})
                if result:
                    st.session_state.scored_lot = format_scores(lot, result, month, demo_run)
                    summary = result['summary']
                    st.session_state.campaign_result = {
                        'month': month, 'demo': demo_run, 'summary': summary,
                        'source_name': None if demo_run else getattr(file, 'name', None),
                        'targets': pd.DataFrame(result['targeting'], columns=TARGET_COLUMNS),
                    }
                    st.success(f"{number(summary['total_customers'])} clients analysés · {number(summary['targeted'])} ciblés.")
    campaign = st.session_state.get('campaign_result') or demo_campaign()
    if campaign is None:
        st.info('Les résultats de campagne apparaîtront après le premier calcul.')
        return
    summary, target = campaign['summary'], campaign['targets']
    assumptions = summary['assumptions']
    source = ()
    if not campaign['demo']:
        name = campaign.get('source_name')
        source = ((f'Fichier importé · {name}' if name else 'Fichier importé', 'blue'),)
    show_scope({**campaign, 'version': summary['model_version']}, health, *source)
    if any(settings[name] != assumptions[name] for name in CAMPAIGN_FIELDS):
        st.warning('Les hypothèses saisies ont changé. Relancez le calcul pour actualiser les résultats et les fichiers.')
    with st.expander('Hypothèses appliquées aux résultats affichés'):
        campaign_hypothesis_cards(assumptions)
    gain = summary['expected_net_gain_mad']
    spent = summary['total_offer_cost_mad']
    with st.container(key='campaign-kpis-loss' if gain < 0 else 'campaign-kpis'):
        kpis(('Clients ciblés', number(summary['targeted']), f"Sur {number(summary['total_customers'])} clients"),
             ('Coût des offres', money(spent, 2), f"Budget {money(assumptions['budget_mad'])}"),
             ('Gain net estimé', money(gain, 2), 'Selon les hypothèses appliquées'),
             ('Marge mensuelle', money(assumptions['margin_per_month_mad']), f"Horizon de {assumptions['months']} mois"))
    with st.container(key='campaign-budget'):
        budget_meter(assumptions['budget_mad'], spent)
        st.caption(f"Gain brut estimé {money(gain + spent, 2)} · gain net estimé {money(gain, 2)}.")
    report = {**summary, 'campaign_month': campaign['month'], 'demo': campaign['demo']}
    download('Télécharger le rapport de campagne (JSON)', json.dumps(report, ensure_ascii=False, indent=2),
                       file_name=f"campagne_{campaign['month']}.json", mime='application/json', icon=':material/download:')
    with st.container(border=True, key='campaign-sensitivity-card'):
        chart_heading('Sensibilité à l’efficacité de l’offre', 'distribution')
        if target.empty:
            if assumptions['budget_mad'] < assumptions['offer_cost_mad']:
                reason = 'Le budget ne permet de financer aucune offre.'
            else:
                reason = 'Aucun client ne présente un gain net estimé positif avec les hypothèses appliquées.'
            st.info(f'{reason} Le budget est intégralement préservé.')
        else:
            rows = summary['sensitivity']
            values = [row['expected_net_gain_same_targets_mad'] for row in rows]
            scenarios = [f"{label}<br>{percent(row['assumed_retention_effect'], 0)}"
                         for label, row in zip(('Pessimiste', 'Central', 'Optimiste'), rows)]
            fig = go.Figure(go.Bar(
                x=scenarios, y=values, text=[money(value, 2) for value in values],
                marker_color=[BLUE if value >= 0 else RED for value in values],
                textposition='outside', cliponaxis=False, hovertemplate='%{x} · %{text}<extra></extra>',
            ))
            fig.add_hline(y=0, line_color=INK, line_width=1)
            fig.update_xaxes(title='Effet de rétention supposé')
            fig.update_yaxes(title='Gain net estimé', ticksuffix=' MAD')
            display(fig, 'campaign-sensitivity', height=320, background='rgba(0,0,0,0)')
        st.caption(f"Coût de l’offre {money(assumptions['offer_cost_mad'], 2)} par client. "
                   'Les scénarios portent sur le même groupe de clients ciblés.')
        st.caption('L’efficacité de rétention est une hypothèse. Les gains estimés ne démontrent aucun effet causal. '
                   'Une revue humaine précède tout contact.')
    with st.container(border=True, key='campaign-targets'):
        chart_heading('Liste de ciblage', 'people')
        view = target.rename(columns=TARGET_LABELS)
        query = st.text_input('Filtrer par identifiant client', placeholder='Saisir tout ou partie de l’identifiant')
        if query:
            view = view[view['Identifiant client'].str.contains(query, case=False, regex=False)]
        st.caption(f'{number(len(view))} / {number(len(target))} clients correspondent à la recherche.')
        if view.empty:
            st.info('Aucun client ne correspond.' if query else 'Aucun client à afficher pour cette campagne.')
        else:
            money_formats = {TARGET_LABELS[name]: lambda value: money(value, 2)
                             for name in ('expected_net_gain_mad', 'offer_cost_mad')}
            table(view.style.format(money_formats),
                  {'Risque (%)': st.column_config.ProgressColumn(min_value=0, max_value=1, format='percent')})
        download('Télécharger le ciblage (CSV)', target.to_csv(index=False, lineterminator='\r\n'),
                           file_name=f"targeting_{campaign['month']}.csv", mime='text/csv', icon=':material/download:')


MONITOR_ZONE = ZoneInfo('Africa/Casablanca')
MONITOR_DEFINITIONS = {
    'PSI': 'Population Stability Index · mesure la variation de la distribution des variables numériques.',
    'TVD': 'Total Variation Distance · mesure la différence entre les distributions des variables catégorielles.',
}


def monitor_timestamp(value):
    if not value:
        return '—'
    try:
        stamp = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    if stamp.tzinfo is None:
        return stamp.strftime('%d/%m/%Y à %H:%M') + ' (fuseau non renseigné)'
    return stamp.astimezone(MONITOR_ZONE).strftime('%d/%m/%Y à %H:%M:%S (Casablanca, %z)')


def monitoring_events(node_red):
    state = (node_red or {}).get('health') or {}
    events = (node_red or {}).get('events') or []
    with st.container(border=True, key='monitor-events'):
        chart_heading('Historique des alertes Node-RED', 'activity')
        if state.get('available') is False:
            st.warning(f"Incident actuellement signalé · {state.get('reason') or '—'}")
        elif state.get('available') is True:
            st.caption('Le dernier état FastAPI observé par Node-RED est normal.')
        else:
            st.caption('L’état FastAPI côté Node-RED n’est pas disponible.')
        if not events:
            st.caption('Aucune transition disponible.')
            return
        timeline = []
        rows = []
        for event in events:
            label = event.get('event') or '—'
            reason = event.get('reason') or '—'
            version = str(event.get('version') or '—')
            date_label = monitor_timestamp(event.get('time'))
            if label == 'retour à la normale':
                tone = 'recovered'
            elif label == 'alerte':
                tone = 'critical' if reason == 'indisponibilité' else 'warning'
            else:
                tone = 'initial'
            timeline.append(f'<li class="{tone}"><strong>{escape(label.capitalize())}</strong>'
                            f'<time>{escape(date_label)}</time><small>Motif · {escape(reason)} | '
                            f'Version · {escape(version)}</small></li>')
            rows.append({'Horodatage': date_label, 'Événement': label, 'Motif': reason, 'Version': version})
        st.markdown(f'<ol class="tr-monitor-timeline">{"".join(timeline)}</ol>', unsafe_allow_html=True)
        with st.expander('Voir le tableau détaillé des événements'):
            history = pd.DataFrame(rows)
            table(history)
            download('Exporter les incidents (CSV)', history.to_csv(index=False, lineterminator='\r\n'),
                     file_name='incidents_mlops.csv', mime='text/csv', icon=':material/download:')


def monitoring_page(health):
    title(
        'Surveillance MLOps',
        'Contrôlez les seuils de dérive, la version active et la date du dernier chargement.'
    )

    prefect_online, node_red = orchestration_status()
    cloud = os.getenv('TELCO_CLOUD') == '1'

    if cloud:
        if health and prefect_online and node_red is not None:
            st.success(
                'Infrastructure MLOps Cloud opérationnelle : '
                'API, Prefect et Node-RED disponibles.'
            )
        else:
            st.warning(
                'Infrastructure MLOps Cloud : '
                'un ou plusieurs services sont indisponibles.'
            )

    pills(
        ('API en ligne' if health else 'API indisponible',
         'demo' if health else 'warn'),

        ('Prefect disponible' if prefect_online
         else 'Prefect indisponible',
         'demo' if prefect_online else 'warn'),

        ('Node-RED disponible' if node_red is not None
         else 'Node-RED indisponible',
         'demo' if node_red is not None else 'warn')
    )

    with st.container(border=True, key='monitor-prefect'):
        chart_heading('Orchestration Prefect', 'layers')

        latest = (node_red or {}).get('last_run')

        if latest:
            run_id = latest.get('run_id')

            details = (
                prefect_run_details(run_id)
                if prefect_online and run_id else None
            )

            state = (
                (details or {}).get('state_type')
                or latest.get('state')
                or '—'
            )

            labels = {
                'COMPLETED': 'Exécution réussie',
                'FAILED': 'Exécution échouée',
                'CRASHED': 'Exécution interrompue',
                'RUNNING': 'Exécution en cours',
                'SCHEDULED': 'Exécution planifiée',
                'PENDING': 'En attente',
                'CANCELLED': 'Exécution annulée'
            }

            pills((
                labels.get(state, state),
                'demo' if state == 'COMPLETED' else 'warn'
            ))

            st.caption(f'Statut technique · {state}')

            st.markdown('**Dernier pipeline déclenché via Node-RED**')
            st.write('Démonstration IBM — Campagne de fidélisation')

            if details:
                started = details.get('start_time')
                ended = details.get('end_time')
                duration = details.get('total_run_time')

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    'Exécution',
                    details.get('name') or '—'
                )

                c2.metric('Statut', state)

                c3.metric(
                    'Durée',
                    f'{duration:.2f} s'
                    if isinstance(duration, (int, float))
                    else '—'
                )

                if started:
                    st.caption(
                        f'Début · {monitor_timestamp(started)}'
                    )

                if ended:
                    st.caption(
                        f'Fin · {monitor_timestamp(ended)}'
                    )

                st.caption(
                    'Statut consulté directement auprès de Prefect Server.'
                )

            else:
                st.caption(
                    'Dernier statut enregistré par Node-RED. '
                    'Les détails Prefect ne sont pas disponibles.'
                )

            if st.session_state.get('_role') not in (
                'standard', 'observer'
            ):
                st.code(run_id or '—', language=None)

                run_url = latest.get('url') or ''

                if not cloud and run_url.startswith(
                    'http://127.0.0.1:4200/runs/flow-run/'
                ):
                    st.link_button(
                        'Ouvrir l’exécution dans Prefect',
                        run_url,
                        icon=':material/open_in_new:'
                    )

        else:
            st.caption(
                'Aucune exécution déclenchée via Node-RED '
                'n’est actuellement disponible.'
            )

    if cloud and latest and state == 'COMPLETED':
        summary = (
            prefect_demo_summary(latest.get('run_id'))
            if prefect_online else None
        )

        with st.container(border=True, key='monitor-pipeline-results'):
            chart_heading(
                'Résultats du pipeline de fidélisation',
                'target'
            )

            if summary is None:
                st.info(
                    'Le rapport agrégé de cette exécution '
                    'n’est pas disponible.'
                )

            else:
                st.caption(
                    f"Démonstration IBM · "
                    f"{summary['campaign_month']} · "
                    f"Modèle v{summary['model_version']}"
                )

                kpis(
                    (
                        'Clients analysés',
                        number(summary['total_customers']),
                        'Lot traité par Prefect'
                    ),
                    (
                        'Clients ciblés',
                        number(summary['targeted']),
                        'Campagne de fidélisation'
                    ),
                    (
                        'Coût de la campagne',
                        f"{number(summary['total_offer_cost_mad'], 2)} MAD",
                        'Coût estimé des offres'
                    ),
                    (
                        'Gain net estimé',
                        f"{number(summary['expected_net_gain_mad'], 2)} MAD",
                        'Simulation économique'
                    )
                )

                budget_ratio = (
                    summary['total_offer_cost_mad']
                    / summary['budget_mad']
                )

                st.markdown('**Utilisation du budget**')

                st.progress(
                    max(0.0, min(budget_ratio, 1.0))
                )

                st.caption(
                    f"{percent(budget_ratio)} du budget utilisé · "
                    f"Budget total : "
                    f"{number(summary['budget_mad'], 2)} MAD"
                )

                if budget_ratio > 1:
                    st.warning('Le budget prévu est dépassé.')

                st.markdown('**Surveillance de la dérive**')

                count = summary['drift_alert_count']
                total = summary['drift_features']

                kpis(
                    (
                        'Variables en alerte',
                        f'{count} / {total}',
                        'Seuils PSI et TVD'
                    ),
                    (
                        'Variables normales',
                        number(total - count),
                        'Sous les seuils définis'
                    )
                )

                if summary['drift_alert']:
                    st.warning(
                        'Dérive détectée : revue humaine et '
                        'collecte de labels avant réentraînement.'
                    )
                else:
                    st.success(
                        'Aucune alerte de dérive détectée.'
                    )

                if summary['small_sample_warning']:
                    st.warning(
                        'Échantillon réduit : interprétation prudente.'
                    )

                if summary['simulated_drift']:
                    st.caption('Dérive simulée.')
                else:
                    st.caption(
                        'Dérive calculée sur le lot de démonstration.'
                    )

                st.caption(
                    'Simulation économique non causale. '
                    f"Effet de rétention supposé : "
                    f"{percent(summary['assumed_retention_effect'])}. "
                    'Validation humaine avant contact.'
                )

                st.caption(
                    'Source : Prefect Artifacts — rapport associé '
                    'à cette exécution Node-RED.'
                )

    monitoring_events(node_red)
    latency = report_json('final-hardened-http-latency.json')
    if latency and latency.get('p95_ms') is not None:
        with st.container(key='monitor-latency'):
            chart_heading('Performance HTTP archivée', 'trend')
            success_rate = percent(latency['success'] / latency['requests']) if latency['requests'] else '—'
            kpis(('Latence API p50', f"{number(latency['p50_ms'], 2)} ms", 'Médiane des temps de réponse'),
                 ('Latence API p95', f"{number(latency['p95_ms'], 2)} ms", '95 % des réponses dans ce délai'),
                 ('Requêtes réussies', success_rate, f"{latency['success']} / {latency['requests']} requêtes testées"))
            st.caption('Ces mesures proviennent d’un test HTTP archivé. Elles ne sont pas relevées en temps réel.')
    queried = st.button('Actualiser le rapport', type='primary', icon=':material/refresh:')
    if queried:
        with st.spinner('Lecture du rapport de surveillance…'):
            current = api('GET', '/v1/monitoring', quiet=True)
    elif 'monitor_last' not in st.session_state:
        current = api('GET', '/v1/monitoring', quiet=True)
    else:
        current = None
    if current:
        st.session_state.monitor_last = current
        st.session_state.monitor_loaded_at = datetime.now(MONITOR_ZONE).isoformat()
        st.session_state.monitor_refresh_failed = False
        if queried:
            st.success('Rapport existant rechargé.')
    elif queried:
        st.session_state.monitor_refresh_failed = True
    report = st.session_state.get('monitor_last')
    if st.session_state.get('monitor_refresh_failed'):
        st.warning('Le rapport n’a pas pu être rechargé. Le dernier rapport valide reste affiché.'
                   if report else 'Le rapport n’a pas pu être rechargé. Aucun rapport valide en mémoire.')
    if report is None:
        st.info('Aucun rapport de surveillance disponible. Le tableau s’affichera après le prochain calcul de dérive.')
        return
    features = pd.DataFrame(report['features'])
    count = int(features.alert.sum())
    if not health and not st.session_state.get('monitor_refresh_failed'):
        st.warning('API indisponible. Dernier rapport valide affiché.')
    if report['stale'] or health and str(health['model_version']) != str(report['model_version']):
        st.warning('Ce rapport concerne une autre version du modèle.')
    if report.get('simulated'):
        pills(('Dérive simulée · démonstration', 'demo'))
    if report['small_sample_warning']:
        st.warning('Échantillon réduit. Interprétez les mesures avec prudence.')
    with st.container(key='monitor-model'):
        chart_heading('Surveillance du modèle', 'target')
        pills(('API en ligne' if health else 'API hors ligne', 'demo' if health else 'warn'),
              (f'{count} / {len(features)} variables en alerte', 'warn' if count else 'demo'))
        with st.container(key='monitor-count-alert' if count else 'monitor-count-normal'):
            kpis(('État de l’API', 'En ligne' if health else 'Hors ligne', 'Contrôle du service local'),
                 ('Version active', f"v{health['model_version']}" if health else '—', f"Version du rapport · v{report['model_version']}"),
                 ('Clients analysés', number(report['rows']), 'Dans le lot de surveillance'),
                 ('Variables en alerte', f'{count} / {len(features)}', 'Au-dessus du seuil PSI ou TVD'))
    if report['alert']:
        st.error('Alerte de dérive détectée.')
    else:
        st.success('Aucune alerte selon les seuils définis.')
    st.caption(f"Rapport chargé le {monitor_timestamp(st.session_state.monitor_loaded_at)}.")
    generated = report.get('generated_at') or report.get('timestamp')
    st.caption(f"Génération du rapport · {monitor_timestamp(generated) if generated else 'date non renseignée'}.")
    features['name'] = features.feature.map(FEATURES).fillna(features.feature)
    with st.container(border=True, key='monitor-drift-card'):
        chart_heading('Dérive par variable', 'distribution')
        metric = st.selectbox('Indicateur', list(MONITOR_DEFINITIONS), key='monitor_metric')
        st.caption(MONITOR_DEFINITIONS[metric])
        view = features[features.metric == metric].sort_values('score', ascending=False)
        fig = go.Figure()
        fig.add_bar(x=view.name.to_list(), y=view.score.to_list(), name='Mesure',
                    marker_color=[RED if alert else BLUE for alert in view.alert],
                    text=[number(value, 4) for value in view.score], textposition='outside',
                    hovertemplate='%{x} · %{text}<extra>Mesure</extra>')
        fig.add_scatter(x=view.name.to_list(), y=view.threshold.to_list(), name='Seuil',
                        mode='lines+markers', line=dict(color=BLUE, dash='dash'),
                        text=[number(value, 4) for value in view.threshold],
                        hovertemplate='%{x} · %{text}<extra>Seuil</extra>')
        fig.update_yaxes(title=metric, range=[0, max(view.score.max(), view.threshold.max()) * 1.25])
        display(fig, 'monitor-chart', height=345, font_size=13, background='rgba(0,0,0,0)')
    with st.container(border=True, key='monitor-variables'):
        chart_heading('Variables surveillées', 'segments')
        rows = features[['name', 'metric', 'score', 'threshold', 'alert']].copy()
        rows['alert'] = rows.alert.map({True: 'Alerte', False: 'Normal'})
        rows.columns = ['Variable', 'Indicateur', 'Mesure', 'Seuil', 'Statut']
        styles = {'Normal': f'background-color:{GREEN_LIGHT};color:{GREEN}', 'Alerte': RISK_STYLES['Élevé']}
        styled = rows.style.format({key: lambda value: number(value, 4) for key in ('Mesure', 'Seuil')})
        table(styled.map(styles.get, subset=['Statut']))
        download('Exporter les variables surveillées (CSV)', rows.to_csv(index=False, lineterminator='\r\n'),
                 file_name='variables_mlops.csv', mime='text/csv', icon=':material/download:')
        st.caption('L’absence de dérive détectée ne garantit pas le maintien des performances prédictives.')
        st.caption(report['action'])


def about_cards(entries):
    cards = ''.join(
        f'<article><span class="tr-about-icon">{icon(symbol)}</span>'
        f'<h3>{escape(label)}</h3><p>{escape(detail)}</p></article>'
        for symbol, label, detail in entries
    )
    st.markdown(f'<div class="tr-about-grid">{cards}</div>', unsafe_allow_html=True)


def about_architecture():
    paths = (
        ('Versionnement et registre', ('IBM Telco', 'Git et DVC', 'Python et scikit-learn', 'MLflow et registre'),
         'Git suit le code et les pointeurs. DVC versionne les données et les partitions.'),
        ('Expérimentations', ('Partitions IBM', 'FLAML, H2O et KNIME', 'Expériences MLflow', 'Comparatifs Streamlit'),
         'FLAML v1 est disponible pour le retour arrière. H2O et KNIME restent des comparateurs.'),
        ('Service déployé dans Docker', ('Alias de production MLflow', 'Export du modèle actif', 'FastAPI', 'Streamlit et Plotly'),
         'FastAPI charge l’export actif. Streamlit utilise ses réponses pour la prédiction et le ciblage.'),
        ('Traitements et supervision', ('Node-RED', 'Prefect', 'Traitement mensuel Python', 'Ciblage et rapport de dérive'),
         'Node-RED contrôle aussi la santé de FastAPI et peut lancer le lot IBM de démonstration via Prefect.'),
        ('Explicabilité et suivi', ('Modèle actif et partitions IBM', 'Rapports XAI, équité et dérive', 'Streamlit'),
         'FastAPI fournit aussi des facteurs locaux lors d’une prédiction individuelle.'),
    )
    lanes = []
    for label, nodes, note in paths:
        blocks = ''.join(f'<li>{escape(node)}</li>' for node in nodes)
        lanes.append(f'<article><h3>{escape(label)}</h3><ol>{blocks}</ol><p>{escape(note)}</p></article>')
    st.markdown(f'<div class="tr-about-diagram">{"".join(lanes)}</div>', unsafe_allow_html=True)


def about_page(health):
    with st.container(key='about-hero'):
        title('À propos de TELCO RETENTION AI',
              "Plateforme intelligente de prévention de la résiliation et d’optimisation des stratégies de fidélisation client.",
              hero=True, tagline=SLOGAN, heading_suffix='TELCO RETENTION AI')
    with st.container(border=True, key='about-overview'):
        chart_heading('Une aide à la décision pour les opérateurs télécoms', 'target')
        st.write('TELCO RETENTION AI aide les équipes à identifier les clients prioritaires, à comprendre les facteurs '
                 'de résiliation et à préparer des campagnes sous contrainte budgétaire. La plateforme estime les gains nets '
                 'potentiels et suit la dérive du modèle ainsi que la disponibilité des services.')
    audit = report_json('dataset-audit.json') or {}
    analysis = read_analysis_report() or {}
    validation = analysis.get('validation_models', [])
    mlflow = report_json('about-mlflow.json') or {}
    models = {row['name'] for row in validation if row.get('name')}
    for location, label in [('h2o/result.json', 'H2O AutoML'), ('knime/result.json', 'KNIME Decision Tree')]:
        benchmark = report_json(location) or {}
        if benchmark.get('winner'):
            models.add(label)
    with st.container(key='about-kpis'):
        kpis(('Abonnés dans le dataset', number(audit.get('rows')), 'IBM Telco Customer Churn'),
             ('Variables prédictives', number(len(FEATURES)), 'Entrées du modèle Telco'),
             ('Configurations évaluées', number(len(models)) if models else '—', 'Configurations documentées'),
             ('Expériences MLflow', number(mlflow.get('experiments')),
              f"{number(mlflow['runs'])} exécutions terminées · relevé du registre" if 'runs' in mlflow else 'Relevé indisponible'))
    split = audit.get('split_rows', {})
    if all(name in split for name in ('train', 'val', 'test')):
        with st.container(border=True, key='about-split'):
            chart_heading('Répartition des données', 'pie')
            partitions = [split['train'], split['val'], split['test']]
            fig = go.Figure(go.Bar(
                x=['Entraînement', 'Validation', 'Test indépendant'], y=partitions,
                marker_color=[BLUE, SECONDARY, DEEP], text=[number(count) for count in partitions],
                textposition='outside', hovertemplate='%{x} · %{text} abonnés<extra></extra>',
            ))
            fig.update_yaxes(title='Abonnés', range=[0, max(partitions) * 1.2], tickformat='d')
            display(fig, 'about-split-chart', height=290, font_size=13, background='rgba(0,0,0,0)')
    st.subheader('Fonctionnalités principales')
    about_cards((
        ('activity', 'Prédiction intelligente', 'Estimer le risque de résiliation d’un client et le situer par rapport au seuil actif.'),
        ('segments', 'Analyse et segmentation', 'Explorer les scores d’un lot et identifier les segments prioritaires.'),
        ('wallet', 'Campagnes de fidélisation', 'Préparer un ciblage sous budget et comparer les gains nets estimés.'),
        ('distribution', 'Explicabilité des modèles', 'Consulter les facteurs du score et les analyses globales.'),
        ('trend', 'Surveillance MLOps', 'Suivre la dérive, les seuils et la disponibilité des services.'),
        ('layers', 'Automatisation des traitements', 'Orchestrer les lots mensuels et suivre les exécutions.'),
    ))
    st.subheader('Architecture technique')
    about_architecture()
    st.subheader('Technologies')
    about_cards((
        ('layers', 'Données et versionnement', 'IBM Telco pour les données. Git et DVC pour les versions.'),
        ('activity', 'Machine Learning', 'Python et scikit-learn pour la préparation et les modèles.'),
        ('trend', 'AutoML et comparaison', 'FLAML, H2O et KNIME pour comparer les approches.'),
        ('distribution', 'Gestion des expériences', 'MLflow pour comparer les exécutions, enregistrer et versionner les modèles.'),
        ('people', 'Explicabilité et équité', 'SHAP, LIME, PDP et Fairlearn pour étudier les scores et les écarts entre groupes.'),
        ('target', 'Orchestration', 'Prefect pour les lots et Node-RED pour la supervision.'),
        ('segments', 'Backend et frontend', 'FastAPI sert les scores. Streamlit et Plotly les présentent.'),
        ('alert', 'Déploiement et surveillance', 'Docker Compose pour les services. PSI et TVD pour les alertes de dérive.'),
    ))
    with st.container(border=True, key='about-responsibility'):
        chart_heading('Transparence et utilisation responsable', 'target')
        st.markdown('Le jeu statique [IBM Telco Customer Churn](https://github.com/IBM/telco-customer-churn-on-icp4d) '
                    'sert de démonstration. Ses lots ne constituent pas un historique mensuel réel.')
        st.write('Les gains financiers sont des estimations. L’efficacité des offres reste une hypothèse métier. '
                 'Les prédictions ne prouvent aucun effet causal. Une validation humaine précède toute décision de fidélisation.')
        st.caption('Avant une mise en ligne, restreindre les interfaces administratives et les API, protéger les accès et secrets, '
                   'et exclure les documents privés de l’espace public.')
