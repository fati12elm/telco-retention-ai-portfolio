import pandas as pd
from src.common import FEATURES, predict_proba

def baseline(df):
    return {c: (float(df[c].median()) if c in ['tenure','MonthlyCharges','TotalCharges'] else df[c].mode().iloc[0].item() if hasattr(df[c].mode().iloc[0],'item') else df[c].mode().iloc[0]) for c in FEATURES}

def local_explanation(bundle, row, top=3):
    """One-feature replacement with training median/mode, not a causal or additive SHAP explanation."""
    original=pd.DataFrame([row]); probability=float(predict_proba(bundle,original)[0]); changes=[]
    for c in FEATURES:
        changed=original.copy(); changed[c]=bundle['baseline'][c]
        delta=probability-float(predict_proba(bundle,changed)[0]); changes.append({'feature':c,'delta_probability':delta,'reference':bundle['baseline'][c]})
    return sorted(changes,key=lambda x:abs(x['delta_probability']),reverse=True)[:top]
