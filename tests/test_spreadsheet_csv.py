import csv
from io import BytesIO, StringIO

import pandas as pd
import pytest

from scripts.latency import SAMPLE
from src.spreadsheet_csv import spreadsheet_csv
from webapp.data import read_lot


def test_csv_values_formulas_delimiters_controls_and_numeric_precision():
    dangerous = ['=1+1', '+2+3', '-A1', '@SUM(A1)', '\tvalue', '\rvalue', '\nvalue',
                 '   =1+1', '\u00a0＋A1', '\ufeff＠B2', '\u200b－A1', '\u2028text', '\x00bad']
    literal = 'id;="next", "quoted"\rstill in field'
    source = pd.DataFrame({'customerID': [*dangerous, literal], 'risk': [-0.125] * (len(dangerous) + 1),
                           'expected_net_gain_mad': [-1.00234567891234] * (len(dangerous) + 1)})
    result = spreadsheet_csv(source.to_csv(index=False, lineterminator='\r\n'))
    rows = list(csv.DictReader(StringIO(result, newline='')))
    assert [row['customerID'] for row in rows] == ["'" + cell for cell in dangerous] + [literal]
    assert {row['risk'] for row in rows} == {'-0.125'}
    assert {row['expected_net_gain_mad'] for row in rows} == {'-1.00234567891234'}
    assert source.customerID.tolist() == dangerous + [literal]
    assert spreadsheet_csv(result) == result
    assert list(csv.reader(StringIO(spreadsheet_csv('=Header,risk\n-1,-A1\n')))) == [
        ["'=Header", 'risk'], ["'-1", "'-A1"]]


@pytest.mark.parametrize(('contents', 'error'), [
    (b'customerID\n\x00id\n', 'caractère nul'),
    (b'customerID\n\xffid\n', 'UTF-8'),
    (b'customerID\n"unterminated\n', 'guillemets'),
    (b'customerID,risk\na,1,extra\n', 'nombre de cellules'),
    (b'customerID,risk,risk\na,1,2\n', 'uniques'),
    (b'customerID\n' + b'id\n' * 10001, '10 000'),
    (b'x' * (8 * 1024 * 1024 + 1), '8 Mo'),
])
def test_csv_import_rejects_unsafe_structure(contents, error):
    with pytest.raises(ValueError, match=error):
        read_lot(BytesIO(contents))


def test_csv_import_keeps_unicode_and_formula_like_identifier():
    source = pd.DataFrame([{**SAMPLE, 'customerID': '=client, édition'}])
    original = source.to_csv(index=False).encode('utf-8-sig')
    result = read_lot(BytesIO(original))
    assert result.to_dict('records') == source[['customerID', *SAMPLE]].to_dict('records')


def test_customer_examples_match_shared_api_contract():
    from pathlib import Path

    examples = Path('examples/csv')
    assert len(read_lot(examples / 'clients_test_valides.csv')) == 20
    assert read_lot(examples / 'clients_test_securite.csv').customerID.iloc[0] == '=1+1'
    with pytest.raises(ValueError, match='Client nº 1, colonne tenure'):
        read_lot(examples / 'clients_test_invalide.csv')


@pytest.mark.parametrize(('field', 'value'), [('tenure', 2.5), ('Contract', 'invalid'), ('SeniorCitizen', 3)])
def test_import_rejects_invalid_model_values_before_request(field, value):
    data = pd.DataFrame([{**SAMPLE, 'customerID': 'example', field: value}])
    with pytest.raises(ValueError, match=field):
        read_lot(BytesIO(data.to_csv(index=False).encode()))
