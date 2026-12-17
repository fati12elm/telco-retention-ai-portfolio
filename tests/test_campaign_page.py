import csv
from io import StringIO
import json
import math
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from scripts.latency import SAMPLE
from src.campaign import campaign
from webapp import pages


def campaign_app(monkeypatch):
    customers = pd.DataFrame([{**SAMPLE, 'customerID': f'{i:04d}'} for i in range(205)])
    scores = np.linspace(.5, .8, len(customers))
    monkeypatch.setattr(pages, 'demo_file', lambda: Path('reports/2026-12/demo_batch.csv'))
    monkeypatch.setattr(pages, 'demo_campaign', lambda: None)
    monkeypatch.setattr(pages, 'read_lot', lambda source: customers)

    def calculate(method, path, *, json):
        targets, summary = campaign({'version': '2'}, customers, json['settings'], scores=scores)
        return {'model_version': '2', 'threshold': .37, 'summary': summary,
                'targeting': targets.to_dict('records'),
                'customers': [{'customerID': ident, 'risk': score}
                              for ident, score in zip(customers.customerID, scores)]}

    scoring = Mock(side_effect=calculate)
    download = Mock()
    monkeypatch.setattr(pages, 'api', scoring)
    monkeypatch.setattr(st, 'download_button', download)
    app = AppTest.from_string('''
from webapp.pages import campaign_page
campaign_page({'model_version': '2'})
''', default_timeout=20).run()
    return app, scoring, download


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_campaign_exports_and_reset_keeps_applied_assumptions(monkeypatch):
    app, api, download = campaign_app(monkeypatch)
    assert next(button for button in app.button if button.label == 'Générer le ciblage').proto.disabled
    click(app, 'Tester avec le lot IBM')
    files = {call.args[0]: call.args[1] for call in download.call_args_list}
    selected = list(csv.DictReader(StringIO(files['Télécharger le ciblage (CSV)'])))
    report = json.loads(files['Télécharger le rapport de campagne (JSON)'])
    assert len(selected) == report['targeted'] == 200
    assert sum(float(row['offer_cost_mad']) for row in selected) == report['total_offer_cost_mad']
    assert math.isclose(sum(float(row['expected_net_gain_mad']) for row in selected), report['expected_net_gain_mad'])
    assert float(selected[0]['risk']) == app.dataframe[-1].value['Risque (%)'].iloc[0] == .8
    progress = json.loads(app.dataframe[-1].proto.columns)['Risque (%)']['type_config']
    assert (progress['min_value'], progress['max_value'], progress['format']) == (0, 1, 'percent')

    app.number_input(key='campaign_budget_mad').set_value(5025.).run()
    assert 'hypothèses saisies ont changé' in app.warning[0].value
    click(app, 'Tester avec le lot IBM')
    click(app, 'Réinitialiser les hypothèses')
    assert api.call_count == 2
    assert [field.value for field in app.number_input] == [10000., 50., 100., 6, 25.]
    assert app.session_state['campaign_result']['summary']['assumptions']['budget_mad'] == 5025
    assert 'hypothèses saisies ont changé' in app.warning[0].value


def test_campaign_empty_state_distinguishes_the_reason(monkeypatch):
    app, _, download = campaign_app(monkeypatch)
    app.number_input(key='campaign_offer_cost_mad').set_value(100.)
    app.number_input(key='campaign_assumed_retention_effect').set_value(10.)
    click(app, 'Tester avec le lot IBM')
    assert any('gain net estimé positif' in message.value for message in app.info)
    assert not app.get('plotly_chart')
    assert list(csv.DictReader(StringIO(download.call_args.args[1]))) == []

    app.number_input(key='campaign_budget_mad').set_value(25.)
    app.number_input(key='campaign_assumed_retention_effect').set_value(25.)
    click(app, 'Tester avec le lot IBM')
    assert any('budget ne permet de financer' in message.value for message in app.info)
