import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import recall_score, confusion_matrix
from src.common import FEATURES, ART, PROCESSED, config, dump_json, load_json, predict_proba, sha256
from src.train import metrics
from src.explain import local_explanation

def evaluate(bundle,test,output=ART,*,test_sha256=None):
    output.mkdir(parents=True,exist_ok=True)
    x,y=test[FEATURES],test.Churn; p=predict_proba(bundle,x); threshold=bundle['threshold']; pred=p>=threshold
    scores=metrics(y,p,threshold)
    imp=permutation_importance(bundle['model'],x,y,scoring='average_precision',n_repeats=5,random_state=42,n_jobs=1)
    global_imp=sorted([{'feature':c,'mean_ap_decrease':float(m),'std':float(s)} for c,m,s in zip(FEATURES,imp.importances_mean,imp.importances_std)],key=lambda d:d['mean_ap_decrease'],reverse=True)
    fairness={}
    for col in ['gender','SeniorCitizen']:
        groups=[]
        for group in test[col].unique():
            mask=(test[col]==group).to_numpy(); yy=y.to_numpy()[mask]; pp=pred[mask]
            groups.append({'group':str(group),'n':int(mask.sum()),'positives':int(yy.sum()),'recall':float(recall_score(yy,pp,zero_division=0)) if yy.sum() else None,'selection_rate':float(pp.mean())})
        recalls=[g['recall'] for g in groups if g['recall'] is not None]; rates=[g['selection_rate'] for g in groups]
        fairness[col]={'groups':groups,'recall_gap':max(recalls)-min(recalls) if len(recalls)>1 else None,'selection_rate_gap':max(rates)-min(rates)}
    cfg=config()['criterion']; report={'model':bundle['name'],'version':bundle.get('version','candidate'),'threshold':threshold,'test_rows':len(test),'metrics':scores,'confusion_matrix_labels':[0,1],'confusion_matrix':confusion_matrix(y,pred,labels=[0,1]).tolist(),'criterion':cfg,'criterion_met':scores['average_precision']>=cfg['average_precision_min'] and scores['f1']>=cfg['f1_min'],'global_explanation':global_imp,'local_example':{'probability':float(p[0]),'factors':local_explanation(bundle,x.iloc[0].to_dict())},'fairness':fairness}
    report.update({
        'run_id': bundle.get('run_id'),
        'model_sha256': bundle.get('model_sha256'),
        'training_sha256': bundle['training_sha256'],
        'test_sha256': test_sha256,
    })
    if 'export_sha256' in bundle:
        report['export_sha256'] = bundle['export_sha256']
    dump_json(output/'evaluation.json',report)
    lines=['# Fiche modèle — Telco Churn',f"\n- Modèle : {bundle['name']}",f"- Version : {report['version']}",f"- Seuil (validation) : {threshold:.3f}",f"- SHA256 entraînement : {bundle['training_sha256']}",f"- Test indépendant : {len(test)} lignes",f"- Critères atteints : {report['criterion_met']}",'\n## Performances test']+[f'- {k}: {v:.4f}' for k,v in scores.items()]+['\n## Usage et limites','Aide à la fidélisation, pas de refus automatique de service ni de tarification personnalisée. Revue humaine avant contact. Données IBM d’exemple, non représentatives du Maroc; pas de validation temporelle possible sans dates. Un score n’est pas une probabilité calibrée garantie.','Les variations locales sont des perturbations univariées, non causales. Importance globale par permutation. Le genre est exclu des entrées du modèle mais utilisé pour l’audit; seniorité incluse et auditée.','Les écarts observés ne prouvent ni absence ni présence de discrimination; examiner les effectifs, les proxys et les causes.','\n## Équité']+[f"- {k}: écart rappel={v['recall_gap']}, écart sélection={v['selection_rate_gap']}" for k,v in fairness.items()]+['\n## Surveillance','PSI/TVD, revue des alertes, collecte de labels, nouvelle validation avant promotion, rollback par alias. Données pseudonymisées, pas de données personnelles réelles dans Git.']
    if report['run_id']:
        lines[3:3] = [f"- Run MLflow : {report['run_id']}", f"- SHA256 du modèle MLflow : {report['model_sha256']}"]
    if test_sha256:
        lines[4:4] = [f'- SHA256 du jeu de test : {test_sha256}']
    (output/'MODEL_CARD.md').write_text('\n'.join(lines)+'\n',encoding='utf-8'); print(scores,'criterion_met=',report['criterion_met']); return report


def evaluation_bundle(model_path, test, active):
    local = joblib.load(model_path)
    if active:
        run_id = local.get('run_id')
    else:
        candidates = ART / 'candidates.json'
        run_id = load_json(candidates)[0].get('run_id') if candidates.exists() else None
    if run_id is None:
        return local

    from src.registry import client_setup, load_run_bundle

    registered = load_run_bundle(*client_setup(), run_id)
    keys = ('name', 'threshold', 'training_sha256')
    if any(local[key] != registered[key] for key in keys):
        raise ValueError('Le modèle local et les métadonnées du run MLflow sont incohérents.')
    if local.get('model_sha256') and local['model_sha256'] != registered['model_sha256']:
        raise ValueError('Le modèle local est associé à une autre empreinte MLflow.')
    if not np.allclose(predict_proba(local, test), predict_proba(registered, test), rtol=0, atol=1e-12):
        raise ValueError('Les prédictions du modèle local et du run MLflow divergent.')
    registered['version'] = local['version']
    if active:
        registered['export_sha256'] = sha256(model_path)
    return registered


if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('--active', action='store_true')
    p.add_argument('--output', type=Path, help='Dossier des rapports.')
    args = p.parse_args()
    test_path = PROCESSED / 'test.csv'
    test = pd.read_csv(test_path)
    model_path = ART / ('active.joblib' if args.active else 'candidate.joblib')
    output = args.output or (Path('reports/active_evaluation') if args.active else ART)
    evaluate(evaluation_bundle(model_path, test, args.active), test, output, test_sha256=sha256(test_path))
