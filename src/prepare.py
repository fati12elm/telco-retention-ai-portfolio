import pandas as pd
from sklearn.model_selection import train_test_split
from src.common import RAW, PROCESSED, FEATURES, config, validate_features, dump_json, sha256

def prepare(raw=RAW, output=PROCESSED, seed=42):
    df = pd.read_csv(raw)
    df['TotalCharges'] = pd.to_numeric(df.TotalCharges, errors='coerce')
    # New customers with zero tenure have no accumulated charges yet.
    df.loc[(df.tenure == 0) & df.TotalCharges.isna(), 'TotalCharges'] = 0.0
    if df.customerID.isna().any() or df.customerID.duplicated().any():
        raise ValueError('Identifiants non uniques ou manquants')
    if not df.Churn.isin(['Yes','No']).all() or not df.gender.isin(['Female','Male']).all():
        raise ValueError('Cible ou groupe non conforme')
    validate_features(df)
    df = df[['customerID','gender'] + FEATURES + ['Churn']].copy()
    df['Churn'] = df.Churn.map({'Yes':1,'No':0}).astype(int)
    train, rest = train_test_split(df, test_size=.4, random_state=seed, stratify=df.Churn)
    val, test = train_test_split(rest, test_size=.5, random_state=seed, stratify=rest.Churn)
    output.mkdir(parents=True, exist_ok=True)
    for name, part in [('train',train),('val',val),('test',test)]:
        part.to_csv(output / f'{name}.csv', index=False)
    stats = {name:{'rows':len(part),'churn_rate':float(part.Churn.mean())} for name,part in [('train',train),('val',val),('test',test)]}
    dump_json(output/'split_summary.json', {'seed':seed,'raw_sha256':sha256(raw),'splits':stats})
    print(stats)
    return train,val,test
if __name__ == '__main__': prepare(seed=config()['seed'])
