"""Exporte les entrées de validation KNIME du sujet 18, sans identifiants."""
from pathlib import Path

import pandas as pd

from src.common import FEATURES, TARGET


if __name__ == '__main__':
    output = Path('reports/knime')
    output.mkdir(parents=True, exist_ok=True)
    for partition in ('train', 'val'):
        frame = pd.read_csv(Path('data/processed') / f'{partition}.csv', usecols=[*FEATURES, TARGET])
        frame[[*FEATURES, TARGET]].to_csv(output / f'{partition}.csv', index=False)
        print(f'{partition}: {len(frame)} lignes')
