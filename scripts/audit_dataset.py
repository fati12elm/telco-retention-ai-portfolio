"""Contrôle local du dataset et des partitions, sans exporter d'identifiants."""
import hashlib
import json
from itertools import combinations
from pathlib import Path

import pandas as pd


def audit(root=Path('data')):
    raw_path = root / 'raw/telco.csv'
    manifest = json.loads((raw_path.parent / 'provenance.json').read_text())
    with raw_path.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    if digest != manifest['stored_sha256']:
        raise ValueError('Empreinte du fichier IBM différente du manifeste.')
    raw = pd.read_csv(raw_path)
    if len(raw) != manifest['rows'] or not raw.customerID.str.fullmatch(r'[0-9a-f]{20}').all():
        raise ValueError('Effectif ou format des pseudonymes différent du manifeste.')
    split = {name: pd.read_csv(root / f'processed/{name}.csv') for name in ('train', 'val', 'test')}
    identities = {name: set(frame.customerID) for name, frame in split.items()}
    for left, right in combinations(identities.values(), 2):
        if left & right:
            raise ValueError('Identifiants partagés entre partitions.')
    if set.union(*identities.values()) != set(raw.customerID) or raw.customerID.duplicated().any():
        raise ValueError('Partitions incomplètes ou identifiants dupliqués.')
    return {
        'source': manifest['source'],
        'stored_sha256': digest,
        'rows': len(raw),
        'columns': list(raw.columns),
        'target_counts': raw.Churn.value_counts().to_dict(),
        'duplicate_rows': int(raw.duplicated().sum()),
        'missing': raw.replace(r'^\s*$', None, regex=True).isna().sum().loc[lambda count: count > 0].to_dict(),
        'split_rows': {name: len(frame) for name, frame in split.items()},
        'customer_overlap': 0,
    }


if __name__ == '__main__':
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
