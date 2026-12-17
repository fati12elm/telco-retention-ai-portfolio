from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd
import yaml

NUM = ['tenure', 'MonthlyCharges', 'TotalCharges']
CAT = {
    'Contract': ['Month-to-month', 'One year', 'Two year'],
    'InternetService': ['DSL', 'Fiber optic', 'No'],
    'PaymentMethod': ['Electronic check', 'Mailed check', 'Bank transfer (automatic)', 'Credit card (automatic)'],
    'TechSupport': ['Yes', 'No', 'No internet service'],
    'OnlineSecurity': ['Yes', 'No', 'No internet service'],
    'PaperlessBilling': ['Yes', 'No'],
    'SeniorCitizen': [0, 1],
}
FEATURES = NUM + list(CAT)
AUDIT = ['gender', 'SeniorCitizen']
TARGET = 'Churn'
RAW = Path('data/raw/telco.csv')
PROCESSED = Path('data/processed')
ART = Path('artifacts')
MODEL_NAME = 'telco-churn'

def config():
    return yaml.safe_load(Path('params.yaml').read_text(encoding='utf-8'))

def dump_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')

def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def tracking_uri():
    # Absolute SQLite path for direct local tracking, same database as UI.
    return 'sqlite:///' + (Path.cwd() / 'mlflow.db').as_posix()

def validate_features(df):
    missing = set(FEATURES) - set(df.columns)
    if missing:
        raise ValueError(f'Colonnes manquantes : {sorted(missing)}')
    out = df[FEATURES].copy()
    for c in NUM:
        out[c] = pd.to_numeric(out[c], errors='raise')
        if not np.isfinite(out[c]).all() or (out[c] < 0).any():
            raise ValueError(f'Valeurs invalides : {c}')
    if (out.tenure > 120).any() or (out.tenure % 1 != 0).any() or (out.MonthlyCharges > 10000).any() or (out.TotalCharges > 1000000).any():
        raise ValueError('Valeurs hors bornes : tenure / charges')
    out['SeniorCitizen'] = pd.to_numeric(out['SeniorCitizen'], errors='raise')
    for c, allowed in CAT.items():
        if not out[c].isin(allowed).all():
            raise ValueError(f'Catégorie invalide : {c}')
    return out

def predict_proba(bundle, df):
    return bundle['model'].predict_proba(validate_features(df))[:, 1]
