"""Traitement mensuel avec des entrées pseudonymisées, sans cible requise."""
import argparse
from datetime import date
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import joblib
import pandas as pd

from api.main import CampaignSettings
from src.campaign import campaign
from src.common import config, dump_json, predict_proba, validate_features
from src.monitor import drift_report


def read_monthly_input(path):
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('Le fichier dépasse 8 Mio.')
    rows = pd.read_csv(path, dtype={'customerID': str}, nrows=10001)
    if not 1 <= len(rows) <= 10000:
        raise ValueError('Le lot doit contenir entre 1 et 10 000 clients.')
    if 'customerID' not in rows:
        raise ValueError('La colonne customerID est requise.')
    identifiers = rows.customerID.str.strip()
    if not identifiers.str.fullmatch(r'[A-Za-z0-9_-]{1,128}').fillna(False).all():
        raise ValueError('Identifiants pseudonymisés requis (lettres, chiffres, tirets ou underscores).')
    if identifiers.duplicated().any():
        raise ValueError('Les identifiants clients doivent être uniques.')
    return validate_features(rows).assign(customerID=identifiers)


def process_month(input_path, month, output, settings, *, demo=False):
    if not re.fullmatch(r'\d{4}-\d{2}', month):
        raise ValueError('Période AAAA-MM requise.')
    date.fromisoformat(month + '-01')
    customers = read_monthly_input(input_path)
    bundle = joblib.load('artifacts/active.joblib')
    assumptions = CampaignSettings.model_validate({**bundle['campaign_config'], **settings}).model_dump()
    scores = predict_proba(bundle, customers)
    selected, summary = campaign(bundle, customers, assumptions, scores=scores)
    summary.update(campaign_month=month, demo=demo,
                   expected_gross_gain_mad=summary['expected_net_gain_mad'] + summary['total_offer_cost_mad'])
    drift = drift_report(bundle, customers, config()['monitoring'])
    drift.update(period=month, demo=demo, simulated=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError('Choisissez un répertoire de sortie inédit.')
    with TemporaryDirectory(dir=output.parent) as directory:
        staging = Path(directory) / 'run'
        staging.mkdir()
        pd.DataFrame({'customerID': customers.customerID, 'risk': scores,
                      'model_version': str(bundle['version'])}).to_csv(staging / 'scores.csv', index=False)
        selected.to_csv(staging / 'targeting.csv', index=False)
        dump_json(staging / 'campaign_summary.json', summary)
        dump_json(staging / 'monitor.json', drift)
        staging.rename(output)
    return summary, drift


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--month', default=date.today().strftime('%Y-%m'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--budget-mad', type=float)
    parser.add_argument('--offer-cost-mad', type=float)
    parser.add_argument('--margin-per-month-mad', type=float)
    parser.add_argument('--months', type=int)
    parser.add_argument('--assumed-retention-effect', type=float)
    args = parser.parse_args()
    settings = {field: getattr(args, field) for field in CampaignSettings.model_fields if getattr(args, field) is not None}
    output = args.output or Path('reports/monthly') / args.month
    try:
        summary, drift = process_month(args.input, args.month, output, settings, demo=args.demo)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Traitement interrompu : {exc}\n')
    print(f"{summary['total_customers']} clients, {summary['targeted']} ciblés, dérive : {drift['alert']}.")
    print(output)


if __name__ == '__main__':
    main()
