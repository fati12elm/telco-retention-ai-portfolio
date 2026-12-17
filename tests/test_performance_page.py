import json

import pytest
from streamlit.testing.v1 import AppTest

from webapp import performance


def performance_app():
    return AppTest.from_string('''
from webapp.performance import performance_page
performance_page({'model_version': '2'})
''', default_timeout=30).run()


def chart(app, key):
    return next(json.loads(item.proto.spec) for item in app.get('plotly_chart') if item.proto.id.endswith(key))


def test_performance_report_charts_and_interactions():
    app = performance_app()
    assert not app.exception
    assert [tab.label for tab in app.tabs] == [
        'Expérimentations', 'Évaluation', 'Explicabilité', 'Importance globale',
        'SHAP global', 'SHAP individuel', 'LIME et stabilité', 'Dépendances partielles (PDP)', 'Équité',
    ]
    assert app.selectbox[0].options == list(performance.METRICS.values())
    for metric, label in performance.METRICS.items():
        app.selectbox[0].select(metric).run()
        assert not app.exception
        spec = chart(app, 'performance-runs')
        assert spec['layout']['xaxis']['title']['text'] == label
        assert spec['data'][0]['x'] == sorted(spec['data'][0]['x'], reverse=True)

    for key, matrix in [('production-confusion', [[829, 206], [110, 264]]),
                        ('knime-confusion', [[822, 213], [107, 267]])]:
        trace = chart(app, key)['data'][0]
        assert trace['customdata'] == matrix
        assert trace['z'] == [[0, 1], [1, 0]]

    assert app.get('download_button')[0].proto.label == 'Télécharger la fiche modèle (.md)'
    assert len(app.get('image') or app.get('imgs')) == 5
    assert chart(app, 'fairness-groups')['data'][0]['x'] == ['Femmes', 'Hommes']
    app.selectbox[2].select('SeniorCitizen').run()
    assert not app.exception
    spec = chart(app, 'fairness-groups')
    assert len(spec['data']) == 4
    senior = performance.read_xai_report()['fairness']['SeniorCitizen']
    assert spec['data'][0]['y'] == pytest.approx([row['selection_rate'] * 100 for row in senior['groups']])
    assert '31,38 pts' in ' '.join(block.value for block in app.markdown)


def test_performance_without_reports(monkeypatch, tmp_path):
    for name in ('read_analysis_report', 'read_xai_report'):
        monkeypatch.setattr(performance, name, lambda: None)
    monkeypatch.setattr(performance, 'report_json', lambda _: None)
    monkeypatch.setattr(performance, 'REPORTS', tmp_path)
    app = performance_app()
    assert not app.exception
    assert not app.get('plotly_chart')
    assert not app.get('download_button')
    assert any('indisponible' in item.value for item in app.info)


def test_equity_distinguishes_group_comparisons_from_senior_analysis():
    app = performance_app()
    assert app.selectbox[2].options == ['Genre', 'Statut senior']
    panel = next(panel for panel in app.expander if 'Analyse complémentaire' in panel.label)
    content = ' '.join(item.value for item in panel.markdown)
    assert '16,27 pts' in content
    assert '24,52 pts à 37,93 pts' in content
    assert panel.get('dataframe') or panel.get('arrow_data_frame')
    for group in ('gender', 'SeniorCitizen'):
        assert not app.selectbox[2].select(group).run().exception


@pytest.mark.parametrize('report', [None, [], {'gender': {}, 'SeniorCitizen': {'groups': 'invalid'}},
                                    {'gender': {'groups': [{'group': 'Femmes', 'selection_rate': 'invalid'}]}}])
def test_equity_handles_unavailable_or_invalid_group_data(report):
    app = AppTest.from_string(f'''
from webapp.performance import equity_audit
equity_audit(None, {{'fairness': {report!r}}})
''').run()
    assert not app.exception
    assert any('indisponibles' in item.value for item in app.info)
