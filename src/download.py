"""Download the public IBM sample, or import the same Kaggle CSV manually."""
import argparse, datetime, shutil, urllib.request
from pathlib import Path
import pandas as pd
from src.common import RAW, FEATURES, dump_json, sha256
URL = 'https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv'
KAGGLE = 'https://www.kaggle.com/datasets/blastchar/telco-customer-churn'

def main():
    p = argparse.ArgumentParser(); p.add_argument('--file', type=Path); p.add_argument('--source', help='Provenance pour un CSV local autre que le jeu IBM'); p.add_argument('--license', help='Conditions de réutilisation du CSV local'); args = p.parse_args()
    if args.source and (not args.file or not args.license): p.error('--source exige --file et --license')
    RAW.parent.mkdir(parents=True, exist_ok=True)
    tmp = RAW.with_suffix('.tmp')
    try:
        if args.file:
            shutil.copyfile(args.file, tmp)
        else:
            with urllib.request.urlopen(URL, timeout=60) as r, tmp.open('wb') as f:
                shutil.copyfileobj(r, f)
        df = pd.read_csv(tmp)
        required = set(FEATURES + ['customerID', 'gender', 'Churn'])
        if not required <= set(df.columns) or len(df) < 1000 or set(df.Churn.unique()) != {'Yes','No'}:
            raise ValueError('CSV non conforme au jeu Telco attendu.')
        if df.customerID.isna().any() or df.customerID.duplicated().any():
            raise ValueError('Identifiants manquants ou dupliqués.')
        # The sample ID is not needed in raw training; replace with a pseudonymous ID.
        import hashlib
        df['customerID'] = df.customerID.astype(str).map(lambda x: hashlib.sha256(('telco-sample-v1:'+x).encode()).hexdigest()[:20])
        df.to_csv(RAW, index=False)
        dump_json('data/raw/provenance.json', {'source': args.source or (KAGGLE if args.file else URL), 'publisher':'External source (see provenance)' if args.source else 'IBM sample data', 'downloaded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'original_sha256':sha256(tmp), 'stored_sha256':sha256(RAW), 'rows':len(df), 'license':args.license or 'IBM repository Apache-2.0 for code pattern; dataset-specific terms not independently established. Verify before redistribution.', 'collection_date':'Not specified in CSV', 'transformation':'customerID pseudonymized'})
        print(f'{len(df)} lignes, SHA256 local {sha256(RAW)}')
    finally:
        tmp.unlink(missing_ok=True)
if __name__ == '__main__': main()
