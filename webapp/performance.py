"""Présentation des résultats archivés de validation, de test et d’audit."""
from math import isfinite

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from webapp.account_access import download
from webapp.data import FEATURES, REPORTS, read_analysis_report, read_xai_report, report_json
from branding import BLUE, BLUE_LIGHT, DEEP, INK, RED, RED_LIGHT, SECONDARY
from webapp.ui import chart_heading, display, kpis, number, percent, pills, table, title

METRICS = {
    'average_precision': 'Average Precision', 'f1': 'F1-score',
    'precision': 'Précision', 'recall': 'Rappel', 'roc_auc': 'ROC AUC',
}
RATES = {
    'selection_rate': 'Taux de sélection', 'error_rate': 'Taux d’erreur',
    'false_positive_rate': 'Taux de faux positifs', 'false_negative_rate': 'Taux de faux négatifs',
}


def metric_table(frame, *, rates=(), integers=(), decimals=(), highlight=()):
    formats = {col: lambda value: number(value, 4) for col in frame.select_dtypes('number')}
    formats.update({col: lambda value: number(value, 2) for col in decimals})
    formats.update({col: number for col in integers})
    formats.update({col: lambda value: percent(value, 2) for col in rates})
    styled = frame.style.format(formats, na_rep='—')
    for col in highlight:
        styled = styled.highlight_max(subset=[col], props=f'background-color:{BLUE_LIGHT};color:{DEEP}')
    table(styled)


def metric_chart(frame, metric, key, active=None, comparators=()):
    valid = frame.dropna(subset=[metric]).sort_values(metric, ascending=False)
    if valid.empty:
        st.info('Aucune valeur disponible pour cette métrique.')
        return
    colors = [
        RED if name == active else DEEP if name in comparators else BLUE
        for name in valid['name']
    ]
    fig = go.Figure(go.Bar(
        y=valid['name'].tolist(), x=valid[metric].tolist(), orientation='h', marker_color=colors,
        text=[number(value, 4) for value in valid[metric]], textposition='outside', cliponaxis=False,
        hovertemplate='%{y} · %{text}<extra></extra>',
    ))
    fig.update_yaxes(autorange='reversed')
    fig.update_xaxes(range=[0, 1], title=METRICS[metric], tickformat='.1f')
    display(fig, key, height=max(280, 48 + 33 * len(valid)))
    legend = ['Bleu · benchmark historique']
    if active in valid['name'].values:
        legend.append('Rouge · modèle actif')
    if set(comparators).intersection(valid['name']):
        legend.append('Bleu marine · comparateurs complémentaires')
    st.caption('  |  '.join(legend))


def confusion(matrix, key):
    classes = ['Client resté', 'Client résilié']
    labels = [['Vrais négatifs', 'Faux positifs'], ['Faux négatifs', 'Vrais positifs']]
    fig = go.Figure(go.Heatmap(
        z=[[0, 1], [1, 0]], x=classes, y=classes, customdata=matrix,
        colorscale=[[0, BLUE_LIGHT], [1, RED_LIGHT]], showscale=False,
        xgap=5, ygap=5,
        hovertemplate='Réalité : %{y}<br>Prédiction : %{x}<br>Clients : %{customdata}<extra></extra>',
    ))
    for row, actual in enumerate(classes):
        for col, predicted in enumerate(classes):
            fig.add_annotation(x=predicted, y=actual, showarrow=False,
                               text=f'<b>{number(matrix[row][col])}</b>',
                               font=dict(size=24, color=INK), yshift=9)
            fig.add_annotation(x=predicted, y=actual, showarrow=False,
                               text=labels[row][col], font=dict(size=12, color=INK), yshift=-15)
    fig.update_xaxes(title='Prédiction', fixedrange=True)
    fig.update_yaxes(title='Réalité', autorange='reversed', fixedrange=True)
    display(fig, key, 310)
    pills(('Prédictions correctes', 'demo'), ('Erreurs de prédiction', 'warn'))


def flaml_budgets(rows):
    with st.container(border=True):
        chart_heading('Budgets FLAML', 'activity')
        frame = pd.DataFrame(rows).sort_values('seconds')
        labels = {'seconds': 'Budget (s)', 'benchmark_estimator': 'Estimateur',
                  'flaml_validation_ap': 'AP FLAML', 'best_classic_validation_ap': 'AP classique',
                  'flaml_validation_f1': 'F1 FLAML', 'best_classic_validation_f1': 'F1 classique',
                  'measured_fit_seconds': 'Entraînement (s)', 'single_p95_ms': 'Inférence p95 (ms)',
                  'benchmark_model_bytes': 'Modèle (octets)'}
        fig = go.Figure()
        for metric, label in [('flaml_validation_ap', 'Average Precision'), ('flaml_validation_f1', 'F1-score')]:
            if metric in frame:
                fig.add_scatter(x=frame['seconds'].tolist(), y=frame[metric].tolist(), name=label,
                                mode='lines+markers', connectgaps=False,
                                hovertemplate='%{x} s · %{y:.4f}<extra>%{fullData.name}</extra>')
        fig.update_xaxes(title='Budget (secondes)', tickvals=frame['seconds'].tolist())
        fig.update_yaxes(range=[0, 1])
        if fig.data:
            display(fig, 'performance-budgets', 260)
        metric_table(frame.rename(columns=labels), integers=('Budget (s)', 'Modèle (octets)'))


def compare_engines(models, active_run, h2o, knime):
    families = {
        'Dummy': 'baseline_dummy', 'Logistic Regression': 'logistic_',
        'Random Forest': 'rf_', 'Extra Trees': 'extra_', 'Gradient Boosting': 'gb_',
        'FLAML AutoML': 'FLAML_AutoML',
    }
    rows = []
    for label, prefix in families.items():
        family = models[models['name'].str.startswith(prefix)].dropna(subset=['average_precision'])
        if not family.empty:
            best = family.loc[family['average_precision'].idxmax()]
            rows.append({**best.to_dict(), 'name': label})
    for label, result in [('H2O AutoML', h2o), ('KNIME Decision Tree', knime)]:
        if result.get('winner'):
            rows.append({**result['winner'], 'name': label})
        else:
            st.caption(f'{label} · rapport de validation indisponible.')
    if not rows:
        return
    frame = pd.DataFrame(rows).reindex(columns=['name', 'run_id', *METRICS])
    active_names = frame.loc[frame['run_id'].eq(active_run), 'name'] if active_run else []
    active = next(iter(active_names), None)
    with st.container(border=True):
        chart_heading('Comparaison des moteurs sur la validation', 'layers')
        st.caption('Pour chaque moteur historique, la configuration avec la meilleure Average Precision est retenue.')
        metric = st.selectbox('Métrique par moteur', list(METRICS), format_func=METRICS.get)
        metric_chart(frame, metric, 'performance-engines', active, ('H2O AutoML', 'KNIME Decision Tree'))
        metric_table(frame.drop(columns='run_id').rename(columns={'name': 'Configuration', **METRICS}),
                     highlight=METRICS.values())


def knime_results(knime):
    if not knime.get('winner'):
        return
    winner = knime['winner']
    with st.container(border=True):
        chart_heading('KNIME Decision Tree · validation commune', 'distribution')
        version = knime.get('workflow', {}).get('version', '—').split('.v')[0]
        kpis(('Version KNIME', version, 'Workflow archivé'),
             ('Clients', number(knime.get('validation_rows')), 'Validation'),
             ('Seuil F1 optimisé', percent(winner.get('threshold'), 0), 'Classe résiliation'),
             ('Exactitude native', percent(knime.get('native', {}).get('accuracy_scorer'), 2), 'Scorer KNIME'),
             ('Exactitude au seuil optimisé', percent(winner.get('accuracy'), 2), 'Seuil F1'))
        if knime.get('confusion_matrix'):
            confusion(knime['confusion_matrix'], 'knime-confusion')
        else:
            st.info('Matrice de confusion KNIME indisponible.')


def experiments(data, active_run, h2o, knime):
    models = pd.DataFrame(data.get('validation_models', []))
    if not models.empty:
        with st.container(border=True):
            chart_heading('Comparaison des meilleurs runs', 'distribution')
            metric = st.selectbox('Métrique de validation', list(METRICS), format_func=METRICS.get)
            top = models.nlargest(8, metric)
            active = models.loc[models['run_id'].eq(active_run), 'name'] if active_run else []
            metric_chart(top, metric, 'performance-runs', next(iter(active), None))
            total = (report_json('about-mlflow.json') or {}).get('runs')
            st.caption(f'{len(models)} runs archivés du benchmark historique sur la validation. '
                       'H2O et KNIME sont présentés séparément.'
                       + (f' Total MLflow au dernier relevé : {number(total)} exécutions terminées.' if total is not None else ''))
        with st.container(border=True):
            chart_heading('Tableau des expérimentations', 'segments')
            labels = {'name': 'Configuration', **METRICS, 'single_p95_ms': 'Inférence p95 (ms)',
                      'fit_benchmark_seconds': 'Entraînement (s)', 'pickle_bytes': 'Modèle (octets)'}
            metric_table(models.reindex(columns=labels).rename(columns=labels),
                         integers=('Modèle (octets)',), highlight=METRICS.values())
            st.caption('Les cellules bleu clair indiquent les meilleures valeurs par métrique. Le tiret signale une mesure indisponible.')
    else:
        st.info('Aucun rapport du benchmark MLflow disponible.')
        models = pd.DataFrame(columns=['name', *METRICS]).astype({'name': 'string'})
    if data.get('flaml_budgets'):
        flaml_budgets(data['flaml_budgets'])
    if data.get('deployment', {}).get('versions', {}).get('previous') == '1':
        pills(('FLAML v1 · alias previous au relevé du registre', 'blue'))
    compare_engines(models, active_run, h2o, knime)
    knime_results(knime)


def independent_test(test, h2o, models):
    if test and test.get('confusion_matrix'):
        matrix = test['confusion_matrix']
        (tn, fp), (fn, tp) = matrix
        total = tn + fp + fn + tp
        with st.container(border=True):
            chart_heading('Matrice de confusion · test indépendant', 'target')
            kpis(('Exactitude', percent((tn + tp) / total if total else None, 2), 'Prédictions correctes'),
                 ('Précision', percent(test['metrics'].get('precision'), 2), 'Parmi les prédictions positives'),
                 ('Rappel', percent(test['metrics'].get('recall'), 2), 'Parmi les résiliations observées'))
            confusion(matrix, 'production-confusion')
            st.write(f'{number(tn + tp)} clients correctement classés, dont {number(tp)} résiliations détectées. '
                     f'{number(fn)} résiliations non détectées.')
    else:
        st.info('Matrice de confusion du test indépendant indisponible.')
    if not h2o.get('test'):
        st.info('Résultats H2O sur le test indépendant indisponibles.')
        return
    with st.container(border=True):
        chart_heading('H2O AutoML · test indépendant', 'layers')
        same_test = test and test.get('test_sha256') and test['test_sha256'] == h2o.get('partition_sha256', {}).get('test')
        rows = []
        for key, label in METRICS.items():
            row = {'Métrique': label, 'H2O AutoML': h2o['test'].get(key)}
            if same_test:
                row[f"Random Forest v{test['version']}"] = test['metrics'].get(key)
            rows.append(row)
        metric_table(pd.DataFrame(rows))
        if same_test:
            st.caption('Les deux rapports référencent la même partition de test par son empreinte SHA-256.')
        st.caption(f"H2O · {number(h2o.get('test_rows'))} clients · "
                   f"entraînement {number(h2o.get('training_seconds'), 2)} s · "
                   f"inférence du lot p95 {number(h2o.get('batch_p95_ms'), 2)} ms.")
        run = next((row for row in models if test and row.get('run_id') == test.get('run_id')), None)
        if run:
            st.caption(f"Random Forest · ajustement Python {number(run.get('fit_benchmark_seconds'), 2)} s · "
                       f"inférence individuelle p95 {number(run.get('single_p95_ms'), 2)} ms. "
                       'Les protocoles de mesure diffèrent entre les deux moteurs.')


def artifact(filename, label):
    path = REPORTS / 'phase5' / filename
    with st.container(border=True):
        chart_heading(label, 'activity')
        if path.is_file():
            st.image(str(path))
        else:
            st.info('Graphique archivé indisponible.')


def explainability(test, xai):
    xai = xai or {}
    shap = xai.get('shap', {})
    card = REPORTS / 'phase5' / 'MODEL_CARD.md'
    if xai and card.is_file():
        download('Télécharger la fiche modèle (.md)', card.read_bytes(), icon=':material/download:',
                           file_name=card.name, mime='text/markdown')
    st.caption('Les contributions décrivent le comportement du modèle. Elles ne démontrent aucun effet causal.')
    importance, global_shap, local_shap, lime, pdp = st.tabs(
        ['Importance globale', 'SHAP global', 'SHAP individuel', 'LIME et stabilité', 'Dépendances partielles (PDP)']
    )
    with importance:
        permutation = (test or {}).get('global_explanation', [])
        left, right = st.columns(2)
        for column, rows, label, field, axis in [
            (left, permutation, 'Importance par permutation', 'mean_ap_decrease', 'Baisse moyenne d’AP'),
            (right, shap.get('global_importance', []), 'Contributions SHAP', 'mean_absolute_shap', 'Contribution absolue moyenne'),
        ]:
            with column, st.container(border=True):
                chart_heading(label, 'distribution')
                if rows:
                    labels = [row.get('label', FEATURES.get(row['feature'], row['feature'])) for row in rows]
                    values = [row[field] for row in rows]
                    fig = go.Figure(go.Bar(y=labels, x=values, orientation='h', marker_color=BLUE,
                                           text=[number(value, 4) for value in values], textposition='outside',
                                           cliponaxis=False, hovertemplate='%{y} · %{text}<extra></extra>'))
                    fig.update_yaxes(autorange='reversed')
                    fig.update_xaxes(title=axis, range=[min(0, min(values) * 1.2), max(values) * 1.35 or 1])
                    display(fig, field, 390)
                else:
                    st.info('Résultats indisponibles pour cette méthode.')
        st.caption('La permutation mesure la perte de performance lorsque les valeurs d’une variable sont mélangées. '
                   'SHAP résume l’amplitude des contributions au score, indépendamment de leur sens.')
    with global_shap:
        if xai:
            artifact('shap_summary.png', 'SHAP · distribution des contributions')
            st.caption('Une contribution positive augmente le score par rapport à la référence. Une contribution négative le réduit.')
        else:
            st.info('Rapport SHAP correspondant à cette version indisponible.')
    with local_shap:
        st.caption('Exemple historique archivé du test indépendant.')
        if xai:
            local = shap.get('local', {})
            if local:
                kpis(('Score de référence', percent(local.get('base_value'), 2), 'Point de départ SHAP'),
                     ('Score final', percent(local.get('score'), 2), 'Score de l’exemple archivé'))
            artifact('shap_waterfall.png', 'SHAP · explication individuelle')
        else:
            st.info('Explication individuelle archivée indisponible.')
    with lime:
        if xai:
            artifact('lime_local.png', 'LIME · poids du modèle local')
            artifact('lime_stabilite.png', 'LIME · stabilité sur dix graines')
            st.caption('Les poids décrivent une approximation autour du profil étudié. La stabilité indique dans quelle mesure les résultats se répètent selon la graine.')
        else:
            st.info('Rapport LIME correspondant à cette version indisponible.')
    with pdp:
        if xai:
            artifact('pdp.png', 'Contrat, ancienneté et charges mensuelles')
            st.caption('Les courbes résument la réponse moyenne du modèle lorsque la variable étudiée varie.')
        else:
            st.info('Courbes PDP correspondant à cette version indisponibles.')


EQUITY_LABELS = {'gender': 'Genre', 'SeniorCitizen': 'Statut senior'}
CONTRACT_LABELS = {'Month-to-month': 'Mensuel', 'One year': 'Un an', 'Two year': 'Deux ans'}


def mapping(value):
    return value if isinstance(value, dict) else {}


def audit_number(value, *, minimum=0, maximum=1):
    if type(value) in (int, float) and isfinite(value) and minimum <= value <= maximum:
        return value
    return None


def audit_groups(value):
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)
            and isinstance(row.get('group'), str) and row['group'].strip()]


def signed_points(value):
    score = audit_number(value, minimum=-1)
    return '—' if score is None else f'{number(score * 100, 2)} pts'


def senior_analysis(report):
    with st.expander('Analyse complémentaire du statut senior par contrat'):
        if not report:
            st.info('Analyse complémentaire indisponible ou illisible.')
            return
        st.caption('Écarts signés calculés en soustrayant le taux des non-seniors du taux des seniors.')
        kpis(('Écart de sélection', signed_points(report.get('selection_gap')), 'Écart brut'),
             ('Écart de résiliation observée', signed_points(report.get('prevalence_gap')), 'Écart brut'),
             ('Écart de sélection standardisé', signed_points(report.get('contract_standardized_gap')),
              'Même répartition des contrats pour les deux groupes'))
        interval = report.get('bootstrap_95_selection_gap')
        if isinstance(interval, list) and len(interval) == 2 and all(
            audit_number(bound, minimum=-1) is not None for bound in interval
        ):
            st.write(f'Intervalle bootstrap à 95 % pour l’écart de sélection : '
                     f'{signed_points(interval[0])} à {signed_points(interval[1])}.')
        else:
            st.info('Intervalle bootstrap indisponible.')
        rows = []
        contracts = report.get('by_contract')
        for entry in contracts if isinstance(contracts, list) else []:
            contract = mapping(entry)
            contract_name = contract.get('contract')
            if not isinstance(contract_name, str):
                continue
            for group in audit_groups(contract.get('groups')):
                rows.append({
                    'Contrat': CONTRACT_LABELS.get(contract_name, contract_name), 'Groupe': group['group'],
                    'Effectif': audit_number(group.get('count'), maximum=float('inf')),
                    'Sélection': audit_number(group.get('selection_rate')),
                    'Résiliation observée': audit_number(group.get('prevalence')),
                    'Poids du contrat': audit_number(contract.get('weight')),
                    'Écart de sélection (pts)': (gap * 100 if
                        (gap := audit_number(contract.get('gap'), minimum=-1)) is not None else None),
                })
        if rows:
            metric_table(pd.DataFrame(rows), integers=('Effectif',),
                         rates=('Sélection', 'Résiliation observée', 'Poids du contrat'),
                         decimals=('Écart de sélection (pts)',))
            st.caption('Un tiret signale une donnée indisponible. Les écarts observés sont descriptifs.')
        else:
            st.info('Détail par contrat indisponible.')


def equity_audit(test, xai):
    fairness = mapping(mapping(xai).get('fairness'))
    if fairness:
        senior_analysis(mapping(fairness.get('senior_gap_analysis')))
    available = {
        key: audit_groups(mapping(fairness.get(key)).get('groups'))
        for key in EQUITY_LABELS
    }
    for key, rows in available.items():
        if not rows:
            st.info(f'{EQUITY_LABELS[key]} · résultats Fairlearn par groupe indisponibles.')
    if not any(available.values()):
        fallback = mapping(mapping(test).get('fairness'))
        if fallback:
            table(pd.DataFrame([
                {'Groupe analysé': label,
                 'Écart de sélection (points)': signed_points(mapping(fallback.get(key)).get('selection_rate_gap'))}
                for key, label in EQUITY_LABELS.items() if key in fallback
            ]))
        st.info('Rapport Fairlearn détaillé indisponible pour cette version.')
        return
    with st.container(border=True):
        chart_heading('Écarts entre groupes', 'people')
        selected = st.selectbox('Groupe de comparaison', [key for key, rows in available.items() if rows],
                                format_func=EQUITY_LABELS.get)
        gaps = mapping(fairness[selected].get('absolute_gap'))
        kpis(*[(f'Écart · {label.lower()}', signed_points(gaps.get(key)), 'Écart absolu entre groupes')
               for key, label in RATES.items()])
        records = pd.DataFrame([
            {'group': row['group'], 'count': audit_number(row.get('count'), maximum=float('inf')),
             **{key: audit_number(row.get(key)) for key in RATES}}
            for row in available[selected]
        ])
        if records.isna().any().any() or any(audit_number(gaps.get(key)) is None for key in RATES):
            st.info('Résultats partiels. Un tiret indique une mesure indisponible ou invalide.')
        fig = go.Figure()
        for (key, label), color in zip(RATES.items(), [BLUE, SECONDARY, RED, DEEP]):
            if key in records:
                values = [None if pd.isna(value) else value * 100 for value in records[key]]
                fig.add_bar(x=records['group'].tolist(), y=values, name=label, marker_color=color,
                            text=[percent(value, 1) if pd.notna(value) else '' for value in records[key]],
                            textposition='outside', hovertemplate='%{x} · %{text}<extra>%{fullData.name}</extra>')
        fig.update_yaxes(ticksuffix=' %', range=[0, 108], tickvals=[0, 20, 40, 60, 80, 100])
        fig.update_layout(barmode='group')
        display(fig, 'fairness-groups', 330)
        columns = {'group': 'Groupe', 'count': 'Effectif', **RATES}
        metric_table(records.reindex(columns=columns).rename(columns=columns),
                     rates=RATES.values(), integers=('Effectif',))
        st.caption('Sélection : proportion de prédictions positives au seuil du modèle, indépendamment du ciblage commercial. '
                   'Erreur : toute prédiction incorrecte. Faux positifs : clients restés classés à risque. '
                   'Faux négatifs : résiliations non détectées parmi les clients ayant résilié.')
        st.caption('Le genre intervient uniquement dans l’audit d’équité. Les écarts observés ne suffisent pas à établir '
                   'l’équité du modèle ou une relation causale.')


def performance_page(health):
    with st.container(key='performance'):
        title('Performance et explicabilité', 'Comparez les expérimentations et examinez les résultats du test indépendant.')
        data = mapping(read_analysis_report())
        test = data.get('production_test')
        active_run = None
        if test:
            version = test['version']
            badges = [(f'Évaluation v{version}', 'blue'), ('Test indépendant IBM', 'demo')]
            if health and str(health.get('model_version')) == str(version):
                model_label = 'Random Forest' if test.get('model', '').startswith('rf_') else 'Modèle'
                badges.insert(0, (f'{model_label} v{version} · modèle actif', 'demo'))
                active_run = test.get('run_id')
            elif health:
                badges.append(('Rapport d’une autre version', 'warn'))
            pills(*badges)
            scores = test['metrics']
            kpis(('Average Precision', number(scores.get('average_precision'), 4), 'Résumé de la courbe précision-rappel'),
                 ('F1-score', number(scores.get('f1'), 4), 'Équilibre entre précision et rappel'),
                 ('ROC AUC', number(scores.get('roc_auc'), 4), 'Capacité à distinguer les deux classes'),
                 ('Clients dans le test', number(test.get('test_rows')), f"Seuil {percent(test.get('threshold'), 0)}"))
        else:
            st.info('Rapport de test indépendant indisponible.')
        h2o = report_json('h2o/result.json') or {}
        knime = report_json('knime/result.json') or {}
        xai = mapping(read_xai_report())
        if xai and (not test or not test.get('run_id') or xai.get('run_id') != test['run_id']
                    or str(xai.get('model_version')) != str(test['version'])):
            xai = None
        runs, evaluation, explain, equity = st.tabs(['Expérimentations', 'Évaluation', 'Explicabilité', 'Équité'])
        with runs:
            experiments(data, active_run, h2o, knime)
        with evaluation:
            independent_test(test, h2o, data.get('validation_models', []))
        with explain:
            explainability(test, xai)
        with equity:
            equity_audit(test, xai)
