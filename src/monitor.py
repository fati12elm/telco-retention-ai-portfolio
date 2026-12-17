import argparse
import joblib
import numpy as np
import pandas as pd
from src.common import NUM, CAT, validate_features, dump_json, config

def reference(df):
    df = validate_features(df); ref = {}
    for c in NUM:
        edges = np.unique(np.quantile(df[c], np.linspace(0,1,11)))[1:-1].tolist()
        counts = np.histogram(df[c], bins=[-np.inf,*edges,np.inf])[0]
        ref[c] = {'type':'numeric','edges':edges,'proportions':(counts/counts.sum()).tolist()}
    for c, cats in CAT.items():
        ref[c] = {'type':'categorical','categories':cats,'proportions':[float((df[c]==v).mean()) for v in cats]}
    return ref

def drift_report(bundle, df, limits):
    df = validate_features(df)
    if len(df) == 0: raise ValueError('Lot vide')
    features = []
    for c, ref in bundle['reference'].items():
        expected = np.array(ref['proportions'], dtype=float)
        if ref['type']=='numeric':
            counts = np.histogram(df[c], bins=[-np.inf,*ref['edges'],np.inf])[0]
            actual = counts/counts.sum(); a = np.clip(actual,1e-6,None); e = np.clip(expected,1e-6,None)
            score = float(np.sum((a-e)*np.log(a/e))); threshold=limits['numeric_psi_threshold']; metric='PSI'
        else:
            actual=np.array([(df[c]==v).mean() for v in ref['categories']]); score=float(.5*np.abs(actual-expected).sum()); threshold=limits['categorical_tvd_threshold']; metric='TVD'
        features.append({'feature':c,'metric':metric,'score':score,'threshold':threshold,'alert':bool(score>=threshold)})
    return {'model_version':str(bundle.get('version','candidate')),'rows':len(df),'alert':any(x['alert'] for x in features),'features':features,'action':'Revue humaine et collecte de labels avant réentraînement' if any(x['alert'] for x in features) else 'Continuer la surveillance','min_recommended_rows':100,'small_sample_warning':len(df)<100}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='data/processed/test.csv'); p.add_argument('--simulate',action='store_true'); p.add_argument('--output',default='artifacts/monitor.json'); args=p.parse_args()
    df=pd.read_csv(args.input)
    if args.simulate:
        df=df.copy(); df['MonthlyCharges']=df.MonthlyCharges*1.7; df['Contract']='Month-to-month'
    bundle=joblib.load('artifacts/active.joblib'); report=drift_report(bundle,df,config()['monitoring']); report['simulated']=args.simulate
    dump_json(args.output,report); print('ALERTE' if report['alert'] else 'OK', args.output)
if __name__=='__main__':main()
