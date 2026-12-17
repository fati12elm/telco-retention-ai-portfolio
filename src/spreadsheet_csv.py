"""Serialize tableur-facing CSV without changing the source records."""
import csv
from io import StringIO
import re
from unicodedata import category, normalize

# CSV has no type metadata. Preserve strictly numeric literals in these known fields.
NUMERIC_COLUMNS = frozenset({
    'risk', 'tenure', 'MonthlyCharges', 'TotalCharges', 'SeniorCitizen',
    'expected_net_gain_mad', 'offer_cost_mad', 'Mesure', 'Seuil',
})
NUMERIC_LITERAL = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def safe_cell(value, *, numeric=False):
    if numeric and NUMERIC_LITERAL.fullmatch(value):
        return value
    # Normalize for detection only. The exported text otherwise retains its Unicode.
    for char in normalize('NFKC', value):
        if category(char) in ('Cc', 'Cf', 'Zl', 'Zp') or char in '=+-@−':
            return "'" + value
        if not char.isspace():
            break
    return value


def spreadsheet_csv(content):
    """Accept UTF-8 comma-separated CSV and serialize every field with quotes."""
    if isinstance(content, (bytes, bytearray)):
        content = content.decode('utf-8-sig')
    rows = csv.reader(StringIO(content, newline=''), strict=True)
    output = StringIO(newline='')
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    headers = next(rows, None)
    if not headers:
        raise ValueError('En-tête CSV manquant.')
    writer.writerow(safe_cell(name) for name in headers)
    numeric_columns = [name in NUMERIC_COLUMNS for name in headers]
    for row in rows:
        if len(row) != len(headers):
            raise ValueError('Nombre de cellules CSV incohérent.')
        writer.writerow(safe_cell(value, numeric=numeric) for value, numeric in zip(row, numeric_columns))
    return output.getvalue()
