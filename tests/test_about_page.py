import json

from streamlit.testing.v1 import AppTest

from webapp import pages


def about_app():
    return AppTest.from_string('''
from webapp.pages import about_page
about_page(None)
''', default_timeout=20).run()


def test_about_uses_reports_and_contains_no_academic_details(monkeypatch):
    reports = {
        'dataset-audit.json': {'rows': 80, 'split_rows': {'train': 48, 'val': 16, 'test': 16}},
        'about-mlflow.json': {'experiments': 3, 'runs': 8},
        'h2o/result.json': {'winner': {'name': 'GBM'}},
        'knime/result.json': {'winner': {'name': 'Tree'}},
    }
    monkeypatch.setattr(pages, 'report_json', reports.get)
    monkeypatch.setattr(pages, 'read_analysis_report',
                        lambda: {'validation_models': [{'name': 'RF'}, {'name': 'FLAML'}]})
    app = about_app()
    assert not app.exception
    content = ' '.join(block.value for block in app.markdown)
    assert 'À propos de <span class="tr-hero-brand-name">TELCO RETENTION AI</span>' in content
    assert 'Anticiper. Comprendre. Fidéliser.' in content
    assert 'Abonnés dans le dataset</span><strong>80</strong>' in content
    assert 'Configurations évaluées</span><strong>4</strong>' in content
    assert 'Expériences MLflow</span><strong>3</strong>' in content
    assert '8 exécutions terminées' in content
    assert 'Alias de production MLflow' in content
    assert all(term not in content.casefold() for term in ('emsi', 'sujet 18', 'étudiant', 'professeur', '/users/'))
    chart = json.loads(app.get('plotly_chart')[0].proto.spec)
    assert chart['data'][0]['y'] == [48, 16, 16]


def test_about_without_reports_does_not_invent_figures(monkeypatch):
    monkeypatch.setattr(pages, 'report_json', lambda _: None)
    monkeypatch.setattr(pages, 'read_analysis_report', lambda: None)
    app = about_app()
    assert not app.exception
    assert not app.get('plotly_chart')
    content = ' '.join(block.value for block in app.markdown)
    assert 'Abonnés dans le dataset</span><strong>—</strong>' in content
    assert 'Expériences MLflow</span><strong>—</strong>' in content
