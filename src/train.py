import argparse
import json
from contextlib import nullcontext
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score, precision_score, recall_score, brier_score_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from src.common import NUM, CAT, FEATURES, ART, PROCESSED, config, dump_json, tracking_uri, sha256
from src.monitor import reference
from src.explain import baseline

def preprocessing():
    return ColumnTransformer([('num',StandardScaler(),NUM),('cat',OneHotEncoder(handle_unknown='ignore',sparse_output=False),list(CAT))])

def specifications(seed):
    yield 'baseline_dummy', DummyClassifier(strategy='prior')
    for c in [.01,.1,1,10,100]:
        yield f'logistic_C{c}', LogisticRegression(C=c,max_iter=1000,random_state=seed)
    for depth in [3,6,10,None]:
        yield f'rf_depth_{depth}', RandomForestClassifier(n_estimators=100,max_depth=depth,min_samples_leaf=5,random_state=seed,n_jobs=2)
    for depth in [4,8,12]:
        yield f'extra_depth_{depth}', ExtraTreesClassifier(n_estimators=100,max_depth=depth,min_samples_leaf=5,random_state=seed,n_jobs=2)
    for rate in [.05,.1,.2]:
        yield f'gb_rate_{rate}', GradientBoostingClassifier(n_estimators=100,learning_rate=rate,max_depth=2,random_state=seed)

def choose_threshold(y,p):
    return float(max(np.arange(.05,.96,.01), key=lambda t:(f1_score(y,p>=t,zero_division=0),-abs(t-.5))))

def metrics(y,p,threshold):
    pred=p>=threshold
    return {'average_precision':float(average_precision_score(y,p)), 'roc_auc':float(roc_auc_score(y,p)), 'f1':float(f1_score(y,pred,zero_division=0)), 'precision':float(precision_score(y,pred,zero_division=0)), 'recall':float(recall_score(y,pred,zero_division=0)), 'brier':float(brier_score_loss(y,p))}

def automl_pipeline(x,y,xv,yv,cfg):
    from flaml import AutoML
    prep=preprocessing(); xt=prep.fit_transform(x); vt=prep.transform(xv)
    auto=AutoML()
    auto.fit(X_train=xt,y_train=y.to_numpy(),X_val=vt,y_val=yv.to_numpy(),task='classification',metric='ap',time_budget=cfg['training']['automl_seconds'],eval_method='holdout',estimator_list=['lrl2','rf','extra_tree'],seed=cfg['seed'],n_jobs=2,verbose=0,mlflow_logging=False,retrain_full=False)
    # Preserve the fitted preprocessing together with the fitted selected sklearn estimator.
    return Pipeline([('prep',prep),('classifier',auto.model.estimator)]), {'best_estimator':auto.best_estimator,'best_config':json.dumps(auto.best_config,default=str)}

def train(processed=PROCESSED, output=ART, track=True, use_automl=True):
    cfg=config(); seed=cfg['seed']; train=pd.read_csv(processed/'train.csv'); val=pd.read_csv(processed/'val.csv')
    x,y=train[FEATURES],train.Churn; xv,yv=val[FEATURES],val.Churn
    output.mkdir(parents=True,exist_ok=True)
    if track:
        import mlflow
        import mlflow.sklearn
        mlflow.set_tracking_uri(tracking_uri())
        experiment_name='Telco Churn - validation commune'
        if mlflow.get_experiment_by_name(experiment_name) is None:
            from pathlib import Path
            mlflow.create_experiment(experiment_name, artifact_location=(Path.cwd()/'mlruns'/'telco').as_uri())
        mlflow.set_experiment(experiment_name)
    else: mlflow=None
    ref=reference(x); base=baseline(x); results=[]; models={}
    def record(name,model,params):
        p=model.predict_proba(xv)[:,1]; threshold=choose_threshold(yv,p); scores=metrics(yv,p,threshold)
        bundle={'model':model,'threshold':threshold,'reference':ref,'baseline':base,'version':'candidate','name':name,'validation_metrics':scores,'monitoring_limits':cfg['monitoring'],'campaign_config':cfg['campaign'],'training_sha256':sha256(processed/'train.csv')}
        with (mlflow.start_run(run_name=name) if track else nullcontext()) as run:
            if track:
                mlflow.log_params({'algorithm':name,'seed':seed,'threshold':threshold,'train_sha256':bundle['training_sha256'],'val_sha256':sha256(processed/'val.csv'),**params}); mlflow.log_metrics(scores)
                mlflow.sklearn.log_model(model,artifact_path='model',input_example=x.head(3),pip_requirements=['scikit-learn==1.5.2','pandas==2.2.3','numpy==1.26.4'])
                mlflow.log_dict({k:v for k,v in bundle.items() if k!='model'},'metadata.json')
            run_id=run.info.run_id if track else None
        row={'name':name,'run_id':run_id,'threshold':threshold,**scores}; results.append(row); models[name]=bundle
        print(name, 'AP=',round(scores['average_precision'],4),'F1=',round(scores['f1'],4),flush=True)
    for name,est in specifications(seed):
        model=Pipeline([('prep',preprocessing()),('classifier',est)]).fit(x,y)
        record(name,model,{k:str(v) for k,v in est.get_params().items()})
    if use_automl:
        model,params=automl_pipeline(x,y,xv,yv,cfg); record('FLAML_AutoML',model,params)
    ranked=sorted(results,key=lambda z:(z['average_precision'],z['f1']),reverse=True)
    # Dummy is a baseline, not a deployable model.
    candidates=[r for r in ranked if r['name']!='baseline_dummy'][:2]
    best=candidates[0]; joblib.dump(models[best['name']],output/'candidate.joblib')
    dump_json(output/'candidates.json',candidates); pd.DataFrame(ranked).to_csv(output/'experiments.csv',index=False)
    return models[best['name']],ranked

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--no-track',action='store_true',help='Test technique uniquement'); p.add_argument('--no-automl',action='store_true',help='Test technique uniquement'); args=p.parse_args()
    train(track=not args.no_track,use_automl=not args.no_automl)
