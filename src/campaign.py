import argparse
import math
from decimal import Decimal
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from src.common import predict_proba, dump_json
from src.spreadsheet_csv import spreadsheet_csv

def campaign(bundle,df,settings=None, *, scores=None):
    if df.empty: raise ValueError('Lot vide')
    if 'customerID' not in df or df.customerID.isna().any() or df.customerID.duplicated().any(): raise ValueError('customerID unique requis')
    cfg=settings or bundle['campaign_config']; cost=float(cfg['offer_cost_mad']); budget=float(cfg['budget_mad']); margin=float(cfg['margin_per_month_mad']); months=int(cfg['months']); effect=float(cfg['assumed_retention_effect'])
    if not all(math.isfinite(value) for value in (cost, budget, margin, effect)) or cost<=0 or budget<0 or margin<0 or months<1 or not 0<=effect<=1: raise ValueError('Hypothèses campagne invalides')
    p = predict_proba(bundle, df) if scores is None else scores
    expected = p * effect * margin * months - cost
    capacity = int(Decimal(str(budget)) // Decimal(str(cost)))
    all_rows=pd.DataFrame({'customerID':df.customerID.astype(str).to_numpy(),'risk':p,'expected_net_gain_mad':expected})
    selected=all_rows[all_rows.expected_net_gain_mad>0].sort_values(['expected_net_gain_mad','customerID'],ascending=[False,True]).head(capacity).copy()
    selected['offer_cost_mad']=cost; selected['model_version']=str(bundle['version'])
    summary={'model_version':str(bundle['version']),'total_customers':len(df),'targeted':len(selected),'total_offer_cost_mad':float(len(selected) * Decimal(str(cost))),'expected_net_gain_mad':float(selected.expected_net_gain_mad.sum()),'assumptions':cfg,'sensitivity':[{'assumed_retention_effect':e,'expected_net_gain_same_targets_mad':float((selected.risk*e*margin*months-cost).sum())} for e in [0.10,0.25,0.40]],'warning':'Simulation non causale, effet de rétention supposé et non mesuré. Validation humaine avant contact.'}
    return selected,summary

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='data/processed/test.csv'); p.add_argument('--month',required=True); args=p.parse_args()
    import datetime,re
    if not re.fullmatch(r'\d{4}-\d{2}',args.month): raise ValueError('Mois AAAA-MM requis')
    datetime.date.fromisoformat(args.month+'-01'); df=pd.read_csv(args.input,dtype={'customerID':str}); bundle=joblib.load('artifacts/active.joblib'); selected,summary=campaign(bundle,df); summary['campaign_month']=args.month; summary['source_file']=Path(args.input).name
    out=Path('reports')/args.month; out.mkdir(parents=True,exist_ok=True); (out/'targeting.csv').write_text(spreadsheet_csv(selected.to_csv(index=False, lineterminator='\r\n')), encoding='utf-8'); dump_json(out/'campaign_summary.json',summary); print(summary)
if __name__=='__main__':main()
