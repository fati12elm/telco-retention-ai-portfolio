import csv
import json
from io import BytesIO, StringIO
from unittest.mock import Mock

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from scripts.latency import SAMPLE
from webapp import pages


def analysis_app():
    return AppTest.from_string('''
from webapp.pages import analysis_page
analysis_page({'model_version': '2'})
''', default_timeout=20)


def test_analysis_import_filter_reset_and_export(monkeypatch):
    data = pd.DataFrame({
        'customerID': ['0001', '0002'], 'Contract': ['Month-to-month', 'Two year'],
        'tenure': [13, 59], 'MonthlyCharges': [25.55, 61.51],
        'InternetService': ['DSL', 'Fiber optic'], 'TechSupport': ['No', 'Yes'],
    })
    response = {
        'model_version': '2', 'threshold': .37,
        'customers': [{'customerID': '0001', 'risk': .748123456789},
                      {'customerID': '0002', 'risk': .052345678901}],
    }
    data = data.assign(**{key: value for key, value in SAMPLE.items() if key not in data})
    upload = BytesIO(data.to_csv(index=False).encode())
    upload.name = 'lot.csv'
    monkeypatch.setattr(st, 'file_uploader', lambda *args, **kwargs: upload)
    monkeypatch.setattr(pages, 'demo_file', lambda: None)
    score = Mock(return_value=response)
    monkeypatch.setattr(pages, 'api', score)
    export = Mock()
    monkeypatch.setattr(st, 'download_button', export)
    app = analysis_app().run()
    app.button[0].click().run()
    assert not app.exception
    assert app.success[0].value == '2 clients traités.'
    assert any('Fichier importé · lot.csv' in item.value for item in app.markdown)
    app.multiselect(key='analysis_segments').set_value(['Élevé'])
    app.multiselect(key='analysis_contracts').set_value(['Month-to-month'])
    app.text_input(key='analysis_query').set_value('0001').run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 1
    original = pages.format_scores(data, response, None)['table']
    assert list(csv.reader(StringIO(export.call_args.args[1]))) == list(
        csv.reader(StringIO(original.iloc[[0]].to_csv(index=False)))
    )
    figures = [json.loads(chart.proto.spec) for chart in app.get('plotly_chart')]
    assert figures[0]['layout']['yaxis']['dtick'] == figures[1]['layout']['yaxis']['dtick'] == 1
    assert figures[1]['layout']['annotations'][0]['text'] == 'Seuil : 37 %'
    assert figures[2]['data'][0]['text'] == ['1']
    assert figures[4]['data'][0]['text'] == ['1']

    app.text_input(key='analysis_query').set_value('impossible').run()
    assert 'Aucun client' in app.info[0].value
    next(button for button in app.button if button.label == 'Réinitialiser les filtres').click().run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 2
    assert app.multiselect(key='analysis_segments').value == list(pages.RISK_COLORS)
    assert app.multiselect(key='analysis_contracts').value == list(pages.CONTRACTS)
    assert app.text_input(key='analysis_query').value == ''
    assert app.session_state['scored_lot']['source_name'] == 'lot.csv'
    score.assert_called_once()


def test_analysis_invalid_csv_stops_before_scoring(monkeypatch):
    monkeypatch.setattr(st, 'file_uploader', lambda *args, **kwargs: BytesIO(b'bad\n1\n'))
    monkeypatch.setattr(pages, 'demo_file', lambda: None)
    score = Mock()
    monkeypatch.setattr(pages, 'api', score)
    app = analysis_app().run()
    assert app.button[0].disabled
    assert not app.exception
    assert 'CSV invalide' in app.error[0].value
    score.assert_not_called()


def test_analysis_risk_progress_uses_original_probabilities(monkeypatch):
    initial_risks = [0., .7992136818916077, 1.]
    source = pd.DataFrame([
        {**SAMPLE, 'customerID': f'000{index}'} for index in range(3)
    ])
    response = {'model_version': '2', 'threshold': .37,
                'customers': [{'customerID': identifier, 'risk': risk}
                              for identifier, risk in zip(source.customerID, initial_risks)]}
    lot = pages.format_scores(source, response, None, demo=True)
    monkeypatch.setattr(pages, 'lot_for_view', lambda health: lot)
    export = Mock()
    monkeypatch.setattr(st, 'download_button', export)
    app = analysis_app().run()
    assert not app.exception
    table = app.dataframe[0]
    risks = table.value['Risque (%)']
    assert risks.tolist() == [1., .7992136818916077, 0.]
    assert risks.between(0, 1).all()
    assert table.value['Segment'].tolist() == ['Élevé', 'Élevé', 'Faible']
    progress = json.loads(table.proto.columns)['Risque (%)']['type_config']
    assert (progress['min_value'], progress['max_value'], progress['format']) == (0, 1, 'percent')
    # The percent renderer applies the factor 100 once to the original numeric cell.
    assert [pages.percent(value, 2) for value in risks] == ['100,00 %', '79,92 %', '0,00 %']
    assert list(csv.reader(StringIO(export.call_args.args[1]))) == list(
        csv.reader(StringIO(lot['table'].sort_values('risk', ascending=False).to_csv(index=False)))
    )
