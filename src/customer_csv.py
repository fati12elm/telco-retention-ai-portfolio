"""Shared, bounded CSV parser for customer uploads."""
import csv
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import TypeAdapter, ValidationError

from src.customer_schema import BatchCustomer, Customer

FEATURES = tuple(Customer.model_fields)
LOT_LIMIT = 8 * 1024 * 1024
LOT_ROWS = 10000
LOT_SCHEMA = TypeAdapter(list[BatchCustomer])


def read_lot(source):
    fields = ['customerID', *FEATURES]
    max_size = LOT_LIMIT
    if hasattr(source, 'read'):
        source.seek(0)
        raw = source.read(max_size + 1)
    else:
        with Path(source).open('rb') as stream:
            raw = stream.read(max_size + 1)
    if isinstance(raw, str):
        raw = raw.encode('utf-8')
    if len(raw) > max_size:
        raise ValueError('Le fichier dépasse 8 Mo.')
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise ValueError('Le CSV doit être encodé en UTF-8.') from None
    if '\x00' in text:
        raise ValueError('Le CSV contient un caractère nul.')
    try:
        with StringIO(text, newline='') as stream:
            rows = (row for row in csv.reader(stream, strict=True)
                    if row and not (len(row) == 1 and not row[0].strip()))
            header = next(rows, None)
            if not header or len(set(header)) != len(header):
                raise ValueError('Les en-têtes CSV doivent être présents et uniques.')
            for count, row in enumerate(rows, 1):
                if count > LOT_ROWS:
                    raise ValueError('Le fichier doit contenir entre 1 et 10 000 clients.')
                if len(row) != len(header):
                    raise ValueError('Une ligne CSV contient un nombre de cellules incorrect.')
    except csv.Error:
        raise ValueError('Structure CSV ou guillemets invalides.') from None
    frame = pd.read_csv(StringIO(text), dtype={'customerID': str})
    missing = [name for name in fields if name not in frame]
    if missing:
        raise ValueError('Colonnes manquantes · ' + ', '.join(missing))
    if not 1 <= len(frame) <= LOT_ROWS:
        raise ValueError('Le fichier doit contenir entre 1 et 10 000 clients.')
    frame = frame[fields].copy()
    if frame.isna().any().any():
        raise ValueError('Le fichier contient des valeurs manquantes.')
    frame['customerID'] = frame.customerID.str.strip()
    if frame.customerID.eq('').any() or frame.customerID.duplicated().any():
        raise ValueError('Les identifiants doivent être renseignés et uniques.')
    numeric = ['tenure', 'MonthlyCharges', 'TotalCharges', 'SeniorCitizen']
    try:
        frame[numeric] = frame[numeric].apply(pd.to_numeric, errors='raise')
    except ValueError as exc:
        raise ValueError('Vérifiez le format des champs numériques.') from exc
    if not np.isfinite(frame[numeric].to_numpy(dtype=float)).all():
        raise ValueError('Certaines valeurs numériques sont invalides.')
    try:
        LOT_SCHEMA.validate_python(frame.to_dict('records'))
    except ValidationError as exc:
        issue = exc.errors(include_input=False, include_url=False)[0]
        index, field = issue['loc']
        reason = {
            'literal_error': 'catégorie non reconnue',
            'int_from_float': 'nombre entier attendu',
            'greater_than_equal': 'valeur inférieure au minimum',
            'less_than_equal': 'valeur supérieure au maximum',
            'string_too_long': 'identifiant trop long (128 caractères maximum)',
        }.get(issue['type'], 'valeur non conforme au schéma')
        raise ValueError(f'Client nº {index + 1}, colonne {field} · {reason}.') from None
    return frame
