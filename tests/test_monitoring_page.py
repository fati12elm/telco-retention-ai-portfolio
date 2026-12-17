import json
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from webapp import pages


def report(alert=False, **kwargs):
    return {
        'model_version': '2', 'rows': 1409, 'alert': alert, 'simulated': alert,
        'stale': False, 'small_sample_warning': False, 'action': 'Vérifier le rapport.',
        'features': [
            {'feature': 'tenure', 'metric': 'PSI', 'score': .271234 if alert else .01345, 'threshold': .2, 'alert': alert},
            {'feature': 'Contract', 'metric': 'TVD', 'score': .021234, 'threshold': .15, 'alert': False},
        ],
        **kwargs,
    }


def app_for(online=True):
    return AppTest.from_string(f'''
from webapp.pages import monitoring_page
monitoring_page({{'model_version': '2'}} if {online} else None)
''', default_timeout=20)


def test_monitoring_metrics_and_events(monkeypatch):
    node_red = {
        'health': {'available': True},
        'last_run': {'state': 'COMPLETED', 'run_id': 'recette',
                     'url': 'http://127.0.0.1:4200/runs/flow-run/recette'},
        'events': [{'event': 'retour à la normale', 'time': '2026-12-09T09:03:04Z',
                    'reason': None, 'version': '2'}],
    }
    monkeypatch.setattr(pages, 'orchestration_status', lambda: (False, node_red))
    monkeypatch.setattr(pages, 'report_json', lambda path: {
        'p50_ms': 100.0, 'p95_ms': 150.0, 'success': 20, 'requests': 20,
    } if path == 'final-hardened-http-latency.json' else None)
    monkeypatch.setattr(pages, 'api', lambda *args, **kwargs: report())
    app = app_for().run()
    assert not app.exception
    markdown = ' '.join(block.value for block in app.markdown)
    # Verifier les titres rendus en Markdown ou HTML.
    from html import unescape
    import re

    rendered = [markdown]

    for kind in ('html', 'heading'):
        for element in app.get(kind):
            rendered.append(
                str(getattr(element.proto, 'body', ''))
            )

    headings = ' '.join(rendered)
    headings = unescape(re.sub(r'<[^>]+>', ' ', headings))
    headings = ' '.join(headings.split())

    assert 'Orchestration Prefect' in headings
    assert 'Exécution réussie' in markdown

    # Prefect hors ligne : le dernier statut reste disponible.
    assert 'Prefect indisponible' in markdown

    assert any(
        'Dernier statut enregistré par Node-RED' in item.value
        for item in app.caption
    )
    assert 'Latence API p95' in markdown and 'API en ligne' in markdown
    assert '20 / 20 requêtes testées' in markdown
    assert not any('Accès aux services' in item.value for item in app.subheader)
    assert 'tr-monitor-service' not in markdown
    assert [item.proto.label for item in app.get('link_button')] == ['Ouvrir l’exécution dans Prefect']
    assert 'class="recovered"' in markdown
    assert 'Motif · —' in markdown and 'Casablanca' in markdown
    assert app.code[0].value == 'recette'
    psi = json.loads(app.get('plotly_chart')[0].proto.spec)
    assert psi['data'][0]['text'] == ['0,0135']
    assert psi['data'][1]['y'] == [.2]
    app.selectbox(key='monitor_metric').select('TVD').run()
    tvd = json.loads(app.get('plotly_chart')[0].proto.spec)
    assert tvd['data'][0]['text'] == ['0,0212']
    assert tvd['data'][1]['y'] == [.15]
    assert list(app.dataframe[-1].value.columns) == ['Variable', 'Indicateur', 'Mesure', 'Seuil', 'Statut']



def test_standard_monitoring_exposes_summary_without_operator_link(monkeypatch):
    monkeypatch.setattr(pages, 'api', lambda *args, **kwargs: report())
    monkeypatch.setattr(pages, 'report_json', lambda path: None)
    monkeypatch.setattr(pages, 'orchestration_status', lambda: (True, {
        'health': {'available': True},
        'last_run': {'state': 'COMPLETED', 'run_id': 'operator-run-id',
                     'url': 'http://127.0.0.1:4200/runs/flow-run/operator-run-id'},
    }))
    app = app_for()
    app.session_state['_role'] = 'standard'
    app.run()
    assert not app.exception
    text = ' '.join(block.value for block in app.markdown)
    assert 'Exécution réussie' in text and 'Node-RED disponible' in text
    assert app.get('plotly_chart') and not app.get('link_button') and not app.code

def test_monitoring_refresh_failure_preserves_last_report(monkeypatch):
    monkeypatch.setattr(pages, 'orchestration_status', lambda: (False, {
        'health': {'available': False, 'reason': 'transport'},
        'events': [{'event': 'alerte', 'reason': 'transport', 'version': None}],
    }))
    monkeypatch.setattr(pages, 'report_json', lambda path: None)
    active = report(alert=True, generated_at='2026-12-09T08:00:00Z', model_version='1', stale=True)
    load = Mock(side_effect=[active, None, active])
    monkeypatch.setattr(pages, 'api', load)
    app = app_for(online=False).run()
    assert not app.exception
    stamp = app.session_state['monitor_loaded_at']
    assert any('Alerte de dérive' in item.value for item in app.error)
    assert any('Incident actuellement signalé' in item.value for item in app.warning)
    assert any('Génération du rapport' in item.value and '09/12/2026' in item.value for item in app.caption)
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state['monitor_loaded_at'] == stamp
    assert app.session_state['monitor_last'] == active
    assert any('dernier rapport valide' in item.value for item in app.warning)
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state['monitor_loaded_at'] != stamp
    assert any('Rapport existant rechargé' in item.value for item in app.success)
    assert not any('dernier rapport valide' in item.value for item in app.warning)
